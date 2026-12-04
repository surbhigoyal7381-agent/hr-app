"""Wave 2 — hide the modules a tenant did not buy.

Runs ON a tenant site, not on the control plane:

    bench --site acme.alvoraa.co execute alvoraa_portal.module_access.sync_site

It builds one Module Profile from that site's own selection and points every user
at it. Frappe copies the profile's blocked modules into `User.block_modules` in
`validate_allowed_modules()` — but only when the user is SAVED, so a plan change
means re-saving the affected users. `apply_to_users()` does that.

WHAT THIS DOES NOT DO, and it matters:

    This HIDES modules from the desk. It does not DENY anything. A hidden
    Payroll module still answers /api/resource/Salary Slip if the user's role
    permits it. Roles are the boundary — that is wave 4.

Shipping this alone would make the product look correctly gated while it is not.
"""

import frappe

from alvoraa_portal.subscription import (
    blocked_doctypes,
    blocked_module_defs,
    blocked_module_defs_for_hr,
    enabled_features,
    sold_and_unsold_workspaces,
)

PROFILE_NAME = "Alvoraa Plan"          # employees: the product, nothing else
HR_PROFILE_NAME = "Alvoraa Plan (HR)"  # HR staff: the same, plus the desk shell

# Anyone expected to WORK in the desk. They keep Core and Desk so /app/hr is
# usable, but still lose everything the plan does not include.
HR_ROLES = {"HR Manager", "HR User"}

# The tenant's own Administrator is left alone. If a profile is ever built wrong,
# support still needs a way in — locking every account out of the desk at once is
# not a failure mode worth risking for a cosmetic gate.
NEVER_TOUCH = {"Administrator", "Guest"}

# Tenant administrators keep the full module list. They are the people who set up
# integrations, email accounts and print formats, and those live in the very
# framework modules this profile hides from everyone else.
#
# Note what this means: a tenant admin still sees Payroll in the desk even on a
# plan without it. Hiding was never the boundary - roles are (wave 4) - so the
# trade is deliberate: usability for admins, and the real gate elsewhere.
ADMIN_ROLES = {"System Manager"}


def _roles_of(user, roles=None):
    """The user's roles, taken from the caller when it already knows them.

    frappe.get_roles() is cached. Inside a save that just changed the role table
    the cache can still hold the OLD set, which would decide the profile from
    roles the user no longer has. Callers that hold the document pass its rows in
    and skip the cache entirely.
    """
    if roles is not None:
        return set(roles)
    return set(frappe.get_roles(user))


def _is_tenant_admin(user, roles=None):
    return bool(ADMIN_ROLES & _roles_of(user, roles))


def _is_hr(user, roles=None):
    return bool(HR_ROLES & _roles_of(user, roles))


def _profile_for(user, roles=None):
    """Which profile a user should carry, or None if they are exempt."""
    if user in NEVER_TOUCH or _is_tenant_admin(user, roles):
        return None
    return HR_PROFILE_NAME if _is_hr(user, roles) else PROFILE_NAME


def sync_module_profile(features=None, name=PROFILE_NAME, blocked=None):
    """Create or update one Module Profile. Returns its name."""
    features = features if features is not None else enabled_features()
    if blocked is None:
        blocked = blocked_module_defs(features)

    # Only block modules that actually exist here. A site without alvoraa_goals
    # installed has no such Module Def, and Frappe rejects the link.
    existing = {m.name for m in frappe.get_all("Module Def", fields=["name"])}
    blocked = [m for m in blocked if m in existing]

    if frappe.db.exists("Module Profile", name):
        doc = frappe.get_doc("Module Profile", name)
        doc.set("block_modules", [])
    else:
        doc = frappe.get_doc({
            "doctype": "Module Profile",
            "module_profile_name": name,
        })

    for m in blocked:
        doc.append("block_modules", {"module": m})

    doc.flags.ignore_permissions = True
    doc.save(ignore_permissions=True) if not doc.is_new() else doc.insert(ignore_permissions=True)
    frappe.db.commit()
    return doc.name


def _save_profile(name, want):
    """Point one user at `want` and save, retrying once if they moved under us.

    Saving is the point: Frappe only copies `block_modules` during validate.

    THE RETRY IS NOT DEFENSIVE PADDING. This sweep saves every enabled user, and
    some of them are written while it runs - a tenant's biometric sync account
    is active all day, so its User row moves between `get_doc` and `save` and
    Frappe refuses with TimestampMismatchError. On DTC that turned every attempt
    to change the plan into an error on screen (26 Oct 2026), and each retry
    saved again, dropping more features each time. A fresh read and one more go
    is enough; a second clash is a real problem and is left to the caller.

    `clear_last_message` goes with the retry because Frappe raises the mismatch
    through `msgprint`, which queues the sentence for the browser before the
    exception is ever caught. Without this the first attempt still shows.
    """
    user = frappe.get_doc("User", name)
    for attempt in (1, 2):
        try:
            user.module_profile = want
            if want is None:
                user.set("block_modules", [])
            user.flags.ignore_permissions = True
            user.save(ignore_permissions=True)
            return
        except frappe.TimestampMismatchError:
            if attempt == 2:
                raise
            frappe.clear_last_message()
            user = frappe.get_doc("User", name)


def apply_to_users(users=None):
    """Point users at the profile and save, so Frappe copies the blocks across.

    Saving is the point: Frappe only copies `block_modules` during validate, so a
    profile that changed after a user was last saved has no effect on them until
    they are saved again.
    """
    if users is None:
        users = [
            u.name
            for u in frappe.get_all("User", filters={"enabled": 1}, fields=["name"])
            if u.name not in NEVER_TOUCH
        ]

    changed = skipped = 0
    for name in users:
        if name in NEVER_TOUCH:
            continue
        want = _profile_for(name)
        if want is None:
            # Tenant admin: keep the full module list, and clear any profile
            # applied before they became one, or an old block list lingers.
            if frappe.db.get_value("User", name, "module_profile"):
                _save_profile(name, None)
            skipped += 1
            continue
        try:
            _save_profile(name, want)
            changed += 1
        except Exception:
            # The message Frappe queued on the way out goes too. A failure this
            # function has handled must not reach the screen of whoever changed
            # the plan: it reads as "the save did not work", and they try again.
            frappe.clear_last_message()
            frappe.log_error(
                title="module_access: could not apply profile",
                message=frappe.get_traceback(),
            )
    frappe.db.commit()
    return {"applied": changed, "admins_exempt": skipped}


def sync_site(features=None):
    """Build the profile from this site's config and apply it to every user.

    Refuses to run on the control plane. That site is not a tenant - it is where
    tenants are provisioned from, and its administrators need the full module
    list to do that. Applying a tenant plan there would hide the tooling they
    work with.
    """
    if frappe.conf.get("alvoraa_control_plane"):
        msg = "Refusing to run on the control plane - it is not a tenant."
        print(msg)
        return {"skipped": True, "reason": msg}

    feats = features if features is not None else enabled_features()

    # Two profiles: employees lose the desk shell, HR staff keep it so /app/hr
    # is usable. Both lose everything the plan does not include.
    sync_module_profile(feats, PROFILE_NAME)
    sync_module_profile(feats, HR_PROFILE_NAME, blocked_module_defs_for_hr(feats))

    # Workspaces, which module blocking cannot reach. Frappe HR keeps Leaves,
    # Expenses, Recruitment, Tenure and the rest inside one `HR` module, so a
    # tenant on Starter was still shown Recruitment and Payroll in the desk
    # sidebar even with module blocking applied.
    try:
        sync_workspaces(feats)
    except Exception:
        frappe.log_error(title="module_access: workspace sync failed",
                         message=frappe.get_traceback())

    # Form fields a feature adds to another app's form (ALV-577).
    try:
        sync_feature_fields(feats)
    except Exception:
        frappe.log_error(title="module_access: feature field sync failed",
                         message=frappe.get_traceback())

    # And the desk sidebar, which neither of the above reaches.
    try:
        sync_module_sidebars(feats)
    except Exception:
        frappe.log_error(title="module_access: module sidebar sync failed",
                         message=frappe.get_traceback())

    # Wave 4. The only one of these that actually DENIES anything; everything
    # above it just stops drawing menus.
    #
    # This one is NOT swallowed, and the three around it are, and the difference
    # matters. A failed workspace or sidebar sync draws too many menus; a failed
    # permission sync can leave a customer's modules denied. Swallowing it is how
    # a half-done denial used to reach apply_to_users(), which COMMITS - so the
    # rows landed, the run reported success, and nobody knew anything was wrong.
    #
    # Both production callers already handle this: tenant_api runs sync_site as
    # `bench execute` and reads the return code, logging a warning without
    # failing the plan change or the provisioning. No scheduler job, hook or
    # patch calls it at all.
    try:
        perms = sync_permissions(feats)
    except Exception:
        frappe.log_error(title="module_access: permission sync failed - site NOT synced",
                         message=frappe.get_traceback())
        print("Permission sync failed. Module access was NOT applied to this site. "
              "See the Error Log entry 'module_access: permission sync failed'.")
        raise

    # The desk's own menu gets a way back to the portal.
    try:
        sync_navbar_item()
    except Exception:
        frappe.log_error(title="module_access: navbar item failed",
                         message=frappe.get_traceback())

    res = apply_to_users()
    counts = {
        n: frappe.db.count("Block Module", {"parent": n, "parenttype": "Module Profile"})
        for n in (PROFILE_NAME, HR_PROFILE_NAME)
    }
    ws = get_hidden_workspaces()
    msg = (f"denied: {perms.get('total_recorded', '?')} doctypes | "
           f"employees: {counts[PROFILE_NAME]} hidden | HR: {counts[HR_PROFILE_NAME]} hidden "
           f"| workspaces hidden: {len(ws['hidden'])} visible: {len(ws['visible'])} "
           f"| applied to {res['applied']} users, {res['admins_exempt']} admins exempt")
    print(msg)          # bench execute prints this back to the operator
    return {"blocked": counts, "workspaces": get_hidden_workspaces(), **res}


# Frappe stamps the sidebars it ships with `standard = 1`. Ours are placeholders,
# so they carry 0 - which is also how sync_module_sidebars knows what it may
# remove again when a plan is upgraded.
SIDEBAR_PLACEHOLDER_ICON = "lock"


# ── Wave 4: denial, not hiding ───────────────────────────────────────────────
#
# Three levers were built before this one - block_modules, Workspace.is_hidden,
# and empty Workspace Sidebars - and a tenant still showed Payroll, Recruitment
# and CRM. Every sidebar item type except `workspace` is decided by PERMISSIONS
# (frappe/desk/desk_views.py), so hiding can never finish the job, and each new
# menu Frappe adds is another hole.
#
# Withholding roles does not work either: the unwanted access rides on roles the
# tenant must keep. HR Manager has read on Payroll and CRM by ERPNext default,
# and every user alive holds `All`.
#
# So we override the PERMISSIONS. From frappe/permissions.py:
#
#     doctypes_with_custom_perms = get_doctypes_with_custom_docperms()
#     for p in perms:
#         if p.parent not in doctypes_with_custom_perms:
#             custom_perms.append(p)
#
# Once ANY Custom DocPerm row exists for a doctype, its standard permissions are
# ignored entirely. That is the lever and the danger in one sentence.

# Roles that keep access to everything. Read from ADMIN_ROLES so there is one
# definition of "exempt" in this module, not two that can drift.
# Administrator is not listed because Frappe bypasses permission checks for it
# outright - adding it here would imply a guarantee we do not control.
def _exempt_roles():
    return set(ADMIN_ROLES)


# Where the record of our own work lives.
#
# A Single doctype, not site config: this is DATA - up to a few hundred
# permission rows - and it must survive in a database backup, because it is the
# only record of how to put a tenant's permissions back.
STATE_DOCTYPE = "Alvoraa Access State"


def _state():
    return frappe.get_single(STATE_DOCTYPE)


def _load(field):
    import json as _json

    raw = (_state().get(field) or "").strip()
    try:
        return _json.loads(raw) if raw else ({} if field == "permission_snapshot" else [])
    except Exception:
        frappe.log_error(title=f"module_access: unreadable {field}", message=raw[:2000])
        return {} if field == "permission_snapshot" else []


def _save(restricted=None, snapshot=None):
    """Write the state record, re-reading it with a LOCK immediately first.

    The lock is the whole point, and it took a measurement to find out why.

    Frappe refuses a save whose copy is older than the row:

        TimestampMismatchError: ... has been modified after you have opened it

    That guard is worth keeping. `restricted_doctypes` is the only record of
    which doctypes we took permissions from, and losing an update to it means
    forgetting we restricted something and never being able to give it back. So
    the fix is not to switch the check off, and it is not a retry loop either -
    both of those lose the update they are hiding.

    A plain re-read is not enough, which is not obvious. MariaDB runs at
    REPEATABLE READ, so once this transaction has read anything it holds a
    snapshot, and the two reads Frappe makes disagree by construction:

        reload()          -> plain SELECT      -> the SNAPSHOT. A change another
                                                  connection committed since is
                                                  invisible.
        check_if_latest() -> SELECT FOR UPDATE -> the LATEST COMMITTED row.
                             (frappe/model/document.py:1432, for_update=True)

    So with a plain reload the mismatch is guaranteed, not unlucky, whenever a
    second connection writes this record while we are working - another sync, a
    worker, another test run on a shared site. Measured on test_site: a plain
    reload returned a 35-second-old timestamp and the save raised every time.

    `flags.for_update` makes reload() a locking read too
    (frappe/model/document.py:260), so we read exactly the row the guard will
    compare against, and we hold it until commit. Under concurrent calls that
    turns a lost update into a queue: the second sync waits, then reads the
    first one's result and adds to it.

    One extra locking read of one small row, on an operation an administrator
    performs by hand.
    """
    import json as _json

    doc = _state()
    doc.flags.for_update = True
    doc.reload()
    if restricted is not None:
        doc.restricted_doctypes = _json.dumps(sorted(restricted))
    if snapshot is not None:
        doc.permission_snapshot = _json.dumps(snapshot)
    doc.last_synced = frappe.utils.now()
    doc.flags.ignore_permissions = True
    doc.save(ignore_permissions=True)


def _recorded_restrictions():
    return set(_load("restricted_doctypes"))


# Permission rows that already existed before we touched a doctype.
#
# Frappe's reset_perms() restores the STANDARD permissions, which is exactly
# right for a doctype nobody had customised. But 40 of the 450 doctypes a Starter
# tenant blocks already carry Custom DocPerm rows - hrms/setup.py writes them at
# install - and for those, reset_perms would restore something DIFFERENT from
# what was there. So we keep the originals and put them back verbatim.
#
# 172 rows on a real site. Small enough to store exactly, which is the only
# honest way to promise a reversal.
_SNAPSHOT_FIELDS = ("role", "permlevel", "read", "write", "create", "delete",
                    "submit", "cancel", "amend", "report", "export", "import",
                    "share", "print", "email", "select", "if_owner")


def _snapshot_existing(doctype):
    rows = frappe.get_all("Custom DocPerm", filters={"parent": doctype},
                          fields=list(_SNAPSHOT_FIELDS))
    return [dict(r) for r in rows]


def _snapshot_many(doctypes):
    """The same thing for a list, in two queries instead of nine hundred.

    A Starter tenant blocks about 450 doctypes, and asking "does this one have
    rows?" then "which rows?" one at a time is 900 round trips to build one
    dictionary. Batched, it is one query per 500 names.

    Only doctypes that actually have rows come back, so the caller gets the
    "already customised" test for free.
    """
    out = {}
    names = sorted(doctypes)
    for i in range(0, len(names), 500):
        for r in frappe.get_all("Custom DocPerm",
                                filters={"parent": ["in", names[i:i + 500]]},
                                fields=["parent", *_SNAPSHOT_FIELDS],
                                limit_page_length=0):
            row = dict(r)
            out.setdefault(row.pop("parent"), []).append(row)
    return out


def _keep_exempt_row(doctype, exempt):
    """Leave at least one Custom DocPerm row on a restricted doctype.

    THIS IS LOAD-BEARING. Frappe decides whether to use custom permissions like
    this:

        doctypes_with_custom_perms = get_doctypes_with_custom_docperms()   # rows exist?
        for p in perms:
            if p.parent not in doctypes_with_custom_perms:
                custom_perms.append(p)                                    # else STANDARD

    So a doctype with ZERO custom rows silently falls back to its standard
    permissions - and "delete every role we do not exempt" produces exactly that
    whenever none of the exempt roles was in the original list. Measured: after
    restricting Salary Slip that way, an HR Manager could still read it.

    Keeping one row for an exempt role holds the doctype in custom-permission
    mode, which is what denies everybody else.
    """
    if frappe.db.exists("Custom DocPerm", {"parent": doctype}):
        return

    for role in sorted(exempt):
        std = frappe.get_all("DocPerm", filters={"parent": doctype, "role": role},
                             fields=list(_SNAPSHOT_FIELDS), limit=1)
        row = dict(std[0]) if std else {
            "role": role, "permlevel": 0,
            "read": 1, "write": 1, "create": 1, "delete": 1,
            "report": 1, "export": 1, "share": 1, "print": 1, "email": 1,
        }
        row["role"] = role
        doc = frappe.get_doc({"doctype": "Custom DocPerm", "parent": doctype,
                              "parenttype": "DocType", "parentfield": "permissions",
                              **row})
        # db_insert, for the same reason as _restore_snapshot: doc.insert()
        # queues a background job per row, and 450 doctypes overload the queue.
        doc.name = frappe.generate_hash(length=10)
        doc.db_insert()


def _restore_snapshot(doctype, rows):
    """Put back exactly what was there, without going through the document layer.

    doc.insert() on a permission row fires validation and hooks, and Frappe
    queues a background job for each one. Across a few hundred doctypes that
    reaches the queue limit and the whole release dies half-done:

        QueueOverloaded: Too many queued background jobs (550)

    Measured, on the first attempt at this. These rows are a restore of values we
    read from this same table minutes earlier, so there is nothing to validate.
    """
    for row in rows:
        doc = frappe.get_doc({"doctype": "Custom DocPerm", "parent": doctype,
                              "parenttype": "DocType", "parentfield": "permissions",
                              **row})
        doc.name = frappe.generate_hash(length=10)
        doc.db_insert()


def release_permissions(doctypes=None):
    """Give back access to doctypes we previously restricted.

    Built and tested BEFORE the restriction it undoes. A change that can stop a
    customer working should not ship until putting it back is proven.

    Deleting every Custom DocPerm row for a doctype puts Frappe back on the
    standard ones, so a doctype nobody had customised is restored exactly by
    doing nothing more. The 40 that WERE customised get their original rows
    written back from the snapshot.

    Only doctypes WE recorded are released. A Custom DocPerm somebody else made
    is not ours to delete.
    """
    ours = _recorded_restrictions()
    snapshot = _load("permission_snapshot")
    targets = ours if doctypes is None else (set(doctypes) & ours)

    released = []
    for dt in sorted(targets):
        if not frappe.db.exists("DocType", dt):
            continue
        try:
            # NOT frappe.permissions.reset_perms: it deletes each row as a
            # document, which queues a background job apiece and overloads the
            # queue long before 450 doctypes are done. A direct delete of the
            # same rows has the same effect on permissions - Frappe reads this
            # table, not a cache - without the per-row machinery.
            frappe.db.delete("Custom DocPerm", {"parent": dt})
            if dt in snapshot:
                # It had custom permissions before us. Standard rows are NOT what
                # was there, so put back exactly what we found.
                _restore_snapshot(dt, snapshot.pop(dt))
            released.append(dt)
        except Exception:
            frappe.log_error(title=f"module_access: could not release {dt}",
                             message=frappe.get_traceback())

    if released:
        _save(restricted=ours - set(released), snapshot=snapshot)
        frappe.db.commit()
        # Once, at the end. Clearing per doctype would be hundreds of round trips
        # for the same result.
        frappe.clear_cache()
    return {"released": released, "still_restricted": sorted(ours - set(released))}


def sync_permissions(features=None, limit=None, only=None):
    """Deny access to the doctypes this site did not buy. Wave 4.

    For every doctype in a blocked module, copy its standard permissions into
    Custom DocPerm and keep only the exempt roles. Frappe then ignores the
    standard rows entirely, so the doctype disappears from the API, the list
    view, the sidebar and the search bar at the same time - which is the point.
    Hiding only ever reached one of those at a time.

    Runs BOTH ways on every call. A doctype that is no longer blocked - because
    the plan was upgraded - is released before anything new is restricted, so a
    plan change is never one-way.

    Nothing here is hardcoded. The doctype list is derived from the modules the
    registry blocks, which are derived from the features the site bought. A
    doctype added by a future ERPNext release is covered the day it appears.
    """
    feats = features if features is not None else enabled_features()
    should_block = set(blocked_doctypes(feats))
    # `only` narrows the run to named doctypes. Useful for repairing one doctype
    # on a live tenant without re-walking 450, and it keeps the test suite from
    # taking eight minutes to prove things about six of them.
    if only is not None:
        should_block &= set(only)
    exempt = _exempt_roles()
    already = _recorded_restrictions()

    # Upgrades first: release before restricting, so a doctype that moved from
    # blocked to sold is never left denied by the same run that should free it.
    released = release_permissions(already - should_block)["released"]

    # Re-read AFTER the release, not the `already` from before it: the release
    # took doctypes back out of the record, and adding `already` back in would
    # quietly re-restrict everything the upgrade just freed.
    still_recorded = _recorded_restrictions()

    to_restrict = sorted(should_block - still_recorded)
    if limit:
        to_restrict = to_restrict[:limit]

    snapshot = _load("permission_snapshot")
    restricted, failed = [], []

    # Snapshot FIRST, for every doctype we are about to take.
    #
    # setup_custom_perms returns True when it copied the standard rows, and
    # False when custom rows were already there. The False case is the one that
    # matters: 40 of the 450 doctypes a Starter tenant blocks already carry
    # customisations from hrms/setup.py - Salary Slip among them - and skipping
    # those would leave exactly the doctypes the plan is meant to deny wide
    # open. So we take them too, having first recorded what was there. The
    # snapshot is what makes the reversal a promise rather than a hope.
    # Batched: one query per 500 doctypes, not two per doctype. Anything already
    # in the snapshot stays as it is - that is the ORIGINAL, from before we
    # first took this doctype, and re-reading it now would capture our own
    # denial row and call it the tenant's.
    for dt, rows in _snapshot_many(set(to_restrict) - set(snapshot)).items():
        snapshot[dt] = rows

    # THE RECORD GOES IN BEFORE THE ROWS. This is load-bearing.
    #
    # It used to be the other way round, and that is how a tenant ended up with
    # modules blocked and NO WAY TO UNBLOCK THEM. The rows were written, then
    # _save raised, then sync_site swallowed the error and apply_to_users()
    # committed anyway - so the denial rows were committed and unrecorded, and
    # release_permissions() can never touch them, because by design it releases
    # only what we recorded.
    #
    # Written first, a failure here leaves NOTHING denied, because not one row
    # has been touched yet. And if the loop below dies part-way, the record
    # names doctypes we never actually wrote - which is the SAFE direction:
    # releasing such a doctype deletes rows that are not there (a no-op) and
    # puts the snapshot back verbatim, leaving it exactly where it started.
    #
    # AND IT IS COMMITTED IMMEDIATELY, on purpose.
    #
    # The safety comes from the ORDER, not from atomicity, so there is nothing
    # to gain by holding it open - and two real things to lose. _save takes a
    # locking read on the state record (see its docstring) and would then hold
    # that lock across all 450 row writes, which is seconds to minutes. Two
    # syncs overlapping on one site would deadlock: each holding permission
    # rows the other wants while waiting for the record. Measured - a
    # QueryDeadlockError on `tabCustom DocPerm` when this ran alongside another
    # test suite. Committing here shrinks the lock to the moment of the write.
    #
    # It also makes the record durable against the process simply dying, which
    # an open transaction is not.
    if to_restrict:
        _save(restricted=still_recorded | set(to_restrict), snapshot=snapshot)
        frappe.db.commit()

    for dt in to_restrict:
        try:
            # Deliberately NOT frappe.permissions.setup_custom_perms: it copies
            # the standard rows through the document layer, queueing a job per
            # row. We only ever KEEP the exempt roles, so copying everything and
            # deleting most of it was wasted work as well as a queue flood.
            frappe.db.delete("Custom DocPerm", {"parent": dt})
            # Without this the doctype can end up with no custom rows at all,
            # which puts its STANDARD permissions back and undoes the denial.
            _keep_exempt_row(dt, exempt)
            restricted.append(dt)
        except Exception:
            frappe.log_error(title=f"module_access: could not restrict {dt}",
                             message=frappe.get_traceback())
            failed.append(dt)

    # Bring the record back down to what actually landed. Only when something
    # failed - the common path wrote the right answer already.
    if failed:
        _save(restricted=still_recorded | set(restricted), snapshot=snapshot)

    frappe.db.commit()
    frappe.clear_cache()
    return {"restricted": len(restricted), "released": len(released),
            "failed": len(failed), "snapshotted": len(snapshot),
            "total_recorded": len(_recorded_restrictions())}


# ── The repair, for tenants stranded before the fix above ────────────────────
#
# Between wave 4 shipping and this fix, a failed _save could leave denial rows
# COMMITTED and UNRECORDED. release_permissions() cannot touch those - by design
# it releases only what we recorded - so the modules stayed dark with no
# supported way back.
#
# This is a one-off clean-up an operator runs on a named site and watches:
#
#     bench --site acme.alvoraa.co execute \
#         alvoraa_portal.module_access.find_unrecorded_restrictions
#     bench --site acme.alvoraa.co execute \
#         alvoraa_portal.module_access.repair_unrecorded_restrictions \
#         --kwargs "{'apply': 1}"
#
# NOT a patch that runs on migrate. Three reasons: a patch edits tenant
# permissions unattended on every site including production, and the cost of
# getting that wrong is a customer locked out or a customer given access they
# did not buy; the cause is fixed above, so this is history, not an ongoing
# need; and a patch would run forever for a job that needs doing once.


def _rows_by_doctype(doctypes):
    """{doctype: [role, ...]} for the ones that have Custom DocPerm rows.

    One query per 500 names, not one per doctype. A Starter tenant blocks about
    450, and an N+1 here would be 450 round trips to answer one question.
    """
    out = {}
    names = sorted(doctypes)
    for i in range(0, len(names), 500):
        for r in frappe.get_all("Custom DocPerm",
                                filters={"parent": ["in", names[i:i + 500]]},
                                fields=["parent", "role"], limit_page_length=0):
            out.setdefault(r.parent, []).append(r.role)
    return out


def find_unrecorded_restrictions(features=None, doctypes=None):
    """READ-ONLY. Are there denial rows on this tenant that nothing records?

    Reads. Writes nothing, commits nothing, clears no cache. Safe to run on any
    tenant, including production, at any time:

        bench --site acme.alvoraa.co execute \\
            alvoraa_portal.module_access.find_unrecorded_restrictions

    This is the first question support should ask about a tenant whose plan has
    ever been changed, so it is deliberately separate from the repair. Seeing
    the answer must never require holding a tool that can also delete.

    ── How it tells a stranded row from a legitimate one ────────────────────

    NEVER "every Custom DocPerm row". A tenant's honest baseline is not zero:
    `hrms/setup.py` writes rows at install through `add_default_hr_permissions`,
    the Employee Self Service `User Type` generates rows for about 22 more, and
    ppj.localhost carries 625 legitimate rows across 351 doctypes. A blanket
    reading would call all of that a fault.

    A doctype is `stranded` only when both hold:

      1. it is NOT in `restricted_doctypes` - we do not admit to restricting it,
         and
      2. EVERY one of its Custom DocPerm rows names an **exempt** role
         (System Manager).

    (2) is the exact fingerprint `_keep_exempt_row()` leaves: one row, one
    exempt role, nothing else, because sync_permissions deletes all the others
    first. Every legitimate source names some other role - HR Manager, HR User,
    Employee, Employee Self Service, Accounts User - so one such role anywhere
    in the doctype's rows is enough to class it `legitimate` and walk past.

    Measured on test_site while proving this: 365 doctypes carried rows, 319
    matched the fingerprint, and the remaining 46 - every one of them an
    Employee Self Service or HR grant - were correctly left alone.

    ── What it CANNOT tell ──────────────────────────────────────────────────

    * A tenant administrator who hand-made a single System Manager row on a
      doctype has built the same shape by hand, and this report will call it
      stranded. `first_seen` is there to help: a genuine strand is dated when a
      plan was changed, an install-time row is dated when the site was made.
      Nothing in the data settles it, so the repair is a separate, deliberate
      act and not something that runs on migrate.
    * It cannot say WHAT was there before a stranded doctype was denied. If the
      snapshot was lost with the record, that information is gone; `restores`
      says which doctypes are in that position.
    * It reports; it does not judge whether the denial was correct. A doctype
      the plan really should deny is still stranded if nothing recorded it,
      because nothing can give it back.

    `doctypes` narrows the scan. The default is **every doctype on the site that
    has any Custom DocPerm row**, deliberately wider than the current plan's
    blocked list, because a strand left by a plan the tenant has since moved off
    would sit outside it and is exactly what support is looking for.
    """
    recorded = _recorded_restrictions()
    snapshot = _load("permission_snapshot")
    exempt = _exempt_roles()
    feats = features if features is not None else enabled_features()
    in_plan = set(blocked_doctypes(feats))

    if doctypes is not None:
        search = set(doctypes)
    else:
        search = set(frappe.get_all("Custom DocPerm", pluck="parent",
                                    distinct=True, limit_page_length=0))

    found = _rows_by_doctype(search - recorded)
    stranded, legitimate = [], []
    for dt, roles in sorted(found.items()):
        if all(r in exempt for r in roles):
            stranded.append({
                "doctype": dt,
                "rows": len(roles),
                # Whether the original rows can go back verbatim, or only
                # Frappe's standard permissions. See the docstring on repair.
                "restores": "snapshot" if dt in snapshot else "standard permissions",
                # A hint, not a verdict: rows dated long after the site was
                # created are much more likely to be ours than install-time.
                "first_seen": frappe.db.get_value(
                    "Custom DocPerm", {"parent": dt}, "creation", order_by="creation asc"),
                # Outside the current plan's blocked list usually means a plan
                # the tenant has since moved off.
                "in_current_plan": dt in in_plan,
            })
        else:
            legitimate.append({"doctype": dt, "rows": len(roles),
                               "roles": sorted(set(roles))})

    out = {"stranded": stranded, "legitimate": legitimate,
           # kept under the old key too: the repair and its tests read it
           "suspect": legitimate,
           "recorded": len(recorded), "checked": len(search)}
    print(f"checked {len(search)} doctype(s) with permission rows | "
          f"recorded by us: {len(recorded)} | "
          f"STRANDED (denied, nothing records it): {len(stranded)} | "
          f"legitimate, left alone: {len(legitimate)}")
    for s in stranded:
        plan = "" if s["in_current_plan"] else "  [not in the current plan]"
        print(f"  stranded  {s['doctype']}  ({s['rows']} row(s), first seen "
              f"{s['first_seen']}) -> {s['restores']}{plan}")
    if not stranded:
        print("  nothing stranded. Every permission row on this site is either "
              "recorded by us or somebody else's.")
    return out


def repair_unrecorded_restrictions(features=None, doctypes=None, apply=False):
    """Release exactly the stranded doctypes find_unrecorded_restrictions names.

    Dry run unless `apply` is truthy. Nothing else is touched: a suspect doctype
    keeps every row it has, and a doctype we DID record is left to
    release_permissions(), which is the supported route for those.

    Where we still hold the snapshot, the original rows go back verbatim. Where
    we do not - because the snapshot was lost in the same failed save that lost
    the record - deleting the leftover exempt row returns the doctype to
    Frappe's STANDARD permissions.

    Say that out loud, because it is the honest limit of this repair: for a
    doctype that carried the tenant's own customisation before the failed sync,
    standard permissions are NOT what was there. The report names every doctype
    in that position so an operator can decide whether a restore from backup is
    warranted. Being on standard permissions still beats being locked out.
    """
    apply = str(apply).strip().lower() in ("1", "true", "yes", "y", "on")
    # The report scans the whole site on purpose; the REPAIR does not. Unless an
    # operator names the doctypes, this stays inside the set this plan blocks -
    # the only doctypes sync_permissions could have written. Read wide, write
    # narrow. The report prints the names to pass for anything outside it.
    feats = features if features is not None else enabled_features()
    scope = set(doctypes) if doctypes is not None else set(blocked_doctypes(feats))
    report = find_unrecorded_restrictions(features, doctypes=scope)
    if not apply:
        print("DRY RUN - nothing changed. Re-run with --kwargs \"{'apply': 1}\" to do it.")
        return {**report, "applied": False, "released": []}

    snapshot = _load("permission_snapshot")
    released, from_snapshot = [], []
    for item in report["stranded"]:
        dt = item["doctype"]
        if not frappe.db.exists("DocType", dt):
            continue
        try:
            frappe.db.delete("Custom DocPerm", {"parent": dt})
            if dt in snapshot:
                _restore_snapshot(dt, snapshot.pop(dt))
                from_snapshot.append(dt)
            released.append(dt)
        except Exception:
            frappe.log_error(title=f"module_access: repair could not release {dt}",
                             message=frappe.get_traceback())

    if released:
        # Only the snapshot moves. These doctypes were never in
        # restricted_doctypes, which is the whole problem, so there is nothing
        # to take out of it.
        _save(snapshot=snapshot)
        frappe.db.commit()
        frappe.clear_cache()
        # A deliberate change to a tenant's permissions needs a durable record.
        # Doctype names only - there is no personal data anywhere near this.
        frappe.log_error(
            title="module_access: unrecorded restrictions repaired",
            message=(f"released {len(released)} doctype(s); "
                     f"{len(from_snapshot)} restored from snapshot, "
                     f"{len(released) - len(from_snapshot)} returned to standard "
                     f"permissions.\nreleased: {sorted(released)}\n"
                     f"from snapshot: {sorted(from_snapshot)}"),
        )
    print(f"released {len(released)} | from snapshot {len(from_snapshot)} | "
          f"to standard permissions {len(released) - len(from_snapshot)}")
    return {**report, "applied": True, "released": sorted(released),
            "restored_from_snapshot": sorted(from_snapshot)}


@frappe.whitelist()
def get_restricted_doctypes():
    """What this site currently denies. For the console and for support."""
    return {"count": len(_recorded_restrictions()),
            "doctypes": sorted(_recorded_restrictions()),
            "snapshotted": sorted(_load("permission_snapshot"))}


def sync_module_sidebars(features=None):
    """Silence the desk sidebars for modules this site did not buy.

    Blocking a module hides it from the module LIST, and Frappe honours that. It
    does not reach the sidebar, because frappe.boot builds that from
    `auto_generate_sidebar_from_module()`, which does this:

        for module in frappe.get_all("Module Def", pluck="name"):

    Every module on the site, with no reference to the user's blocked modules.
    That is why a tenant with 31 modules blocked was still handed sidebars for
    Accounts, CRM, Quality and Maintenance.

    The generator has one guard we can use - it only auto-generates when no
    stored sidebar exists for that module:

        if not frappe.db.exists("Workspace Sidebar", {"name": module, "for_user": None}):

    So an EMPTY stored sidebar suppresses it. Frappe then drops the whole thing,
    because boot only shows a sidebar in which at least one real item survived.

    Reversible by design: an upgrade deletes the placeholder and Frappe generates
    the real sidebar again on the next boot.
    """
    if not frappe.db.exists("DocType", "Workspace Sidebar"):
        return {"skipped": "no Workspace Sidebar doctype on this Frappe"}

    feats = features if features is not None else enabled_features()
    blocked = set(blocked_module_defs(feats))
    existing_modules = {m.name for m in frappe.get_all("Module Def", fields=["name"])}
    blocked &= existing_modules

    silenced, restored = [], []

    for module in sorted(blocked):
        if frappe.db.exists("Workspace Sidebar", {"name": module, "for_user": None}):
            continue
        doc = frappe.get_doc({
            "doctype": "Workspace Sidebar",
            "title": module,
            "module": module,
            "standard": 0,
            "header_icon": SIDEBAR_PLACEHOLDER_ICON,
            "items": [],
        })
        doc.flags.ignore_permissions = True
        doc.insert(ignore_permissions=True)
        silenced.append(module)

    # An upgrade must undo it, or a plan change is one-way. Only OUR placeholders
    # are removed: a sidebar Frappe ships, or one a customer built, is not ours.
    for row in frappe.get_all("Workspace Sidebar",
                              filters={"standard": 0, "for_user": ["is", "not set"]},
                              fields=["name", "module"]):
        if row.module and row.module not in blocked:
            doc = frappe.get_doc("Workspace Sidebar", row.name)
            if doc.header_icon == SIDEBAR_PLACEHOLDER_ICON and not doc.items:
                frappe.delete_doc("Workspace Sidebar", row.name,
                                  force=True, ignore_permissions=True)
                restored.append(row.module)

    frappe.db.commit()
    frappe.clear_cache()
    return {"silenced": silenced, "restored": restored}


def sync_workspaces(features=None):
    """Hide the desk workspaces this site did not buy, and reveal the ones it did.

    `is_hidden` is Frappe's own flag: a public workspace with it set disappears
    for everyone except a Workspace Manager. That keeps the tenant's own
    administrator able to see everything, which matches how module blocking
    already exempts them.

    Both directions matter. Hiding alone would make every plan change one-way,
    so an upgrade could never restore what a downgrade took away.

    Only touches workspaces the registry names. Anything else on the site -
    ERPNext's, or one the customer built - is left exactly as it is.
    """
    feats = features if features is not None else enabled_features()
    show, hide = sold_and_unsold_workspaces(feats)

    changed = {"hidden": [], "shown": []}
    for names, hidden in ((hide, 1), (show, 0)):
        for name in names:
            if not frappe.db.exists("Workspace", name):
                continue        # not every feature ships a workspace on every site
            if frappe.db.get_value("Workspace", name, "is_hidden") == hidden:
                continue
            # db_set, not save: Workspace.on_update rebuilds sidebar caches and
            # can reject a doc whose content predates a Frappe upgrade. The flag
            # is a single column and nothing else about the workspace changes.
            frappe.db.set_value("Workspace", name, "is_hidden", hidden,
                                update_modified=False)
            changed["hidden" if hidden else "shown"].append(name)

    frappe.db.commit()
    frappe.clear_cache()        # the sidebar is cached per user
    return changed


# ALV-577. Some features put a tab or section on a form that belongs to another
# app - the Employee form is ERPNext's. When the feature is off, wave 4 denies
# the doctypes behind it, but the tab still shows, and HR gets "Insufficient
# Permission" the moment they pick a value. So hide those fields with Frappe's
# own `hidden` property, and show them again when the feature comes back. Data
# is never touched: hidden is only hidden.
FEATURE_FIELDS = {
    "employee_documents": [
        ("Employee", "documents_tab"),
        ("Employee Onboarding", "documents_section"),
    ],
}


def _set_hidden(doctype, fieldname, hidden):
    """Write the `hidden` Property Setter. Returns True when it changed anything.

    make_property_setter only inserts, so an existing setter is updated here.
    """
    if not frappe.get_meta(doctype).has_field(fieldname):
        return False                 # the custom field is not on this site
    value = "1" if hidden else "0"
    name = frappe.db.get_value("Property Setter", {"doc_type": doctype,
                               "field_name": fieldname, "property": "hidden"})
    if name:
        if frappe.db.get_value("Property Setter", name, "value") == value:
            return False
        frappe.db.set_value("Property Setter", name, "value", value)
        return True
    if not hidden:
        return False                 # no setter, nothing hidden: already shown
    from frappe.custom.doctype.property_setter.property_setter import make_property_setter
    make_property_setter(doctype, fieldname, "hidden", value, "Check",
                         validate_fields_for_doctype=False)
    return True


def sync_feature_fields(features=None):
    """Hide FEATURE_FIELDS for features this site did not buy; show the rest."""
    feats = set(features if features is not None else enabled_features())
    changed = {"hidden": [], "shown": []}
    for feature, fields in FEATURE_FIELDS.items():
        hidden = feature not in feats
        for doctype, fieldname in fields:
            if _set_hidden(doctype, fieldname, hidden):
                changed["hidden" if hidden else "shown"].append(f"{doctype}.{fieldname}")
    # Only when something changed: a clear makes every Desk user reload layouts.
    for doctype in {name.split(".")[0] for name in changed["hidden"] + changed["shown"]}:
        frappe.clear_cache(doctype=doctype)
    return changed


@frappe.whitelist()
def get_hidden_workspaces():
    """What this site currently hides in the desk sidebar. For support."""
    rows = frappe.get_all("Workspace", filters={"public": 1},
                          fields=["name", "module", "is_hidden"], order_by="name")
    return {"hidden": [r.name for r in rows if r.is_hidden],
            "visible": [r.name for r in rows if not r.is_hidden]}


@frappe.whitelist()
def get_hidden_modules():
    """What this site currently hides. For the admin console and for support."""
    out = {}
    for name in (PROFILE_NAME, HR_PROFILE_NAME):
        if frappe.db.exists("Module Profile", name):
            doc = frappe.get_doc("Module Profile", name)
            out[name] = sorted(d.module for d in doc.block_modules)
        else:
            out[name] = None
    return {"profiles": out, "blocked": out.get(PROFILE_NAME) or []}


def _write_profile(user, want, doc=None):
    """Put `want` on the user, or clear the profile when `want` is None.

    Written straight to the database on purpose. Both callers run INSIDE the
    user's own save, so calling user.save() here would re-enter the same hook
    and recurse. Frappe copies `block_modules` out of the profile during
    validate, which we are past, so this writes those rows itself.

    The two writes belong together: a `module_profile` with no matching rows
    blocks nothing, and rows with no profile survive the next promotion. Any
    caller that changes one must change the other.

    `doc.db_set` rather than `frappe.db.set_value` when we hold the document:
    set_value updates the row and leaves the object in memory still holding the
    OLD value, so whoever saves that same object next writes the stale value
    straight back and silently undoes this.
    """
    if doc is not None:
        doc.db_set("module_profile", want, update_modified=False)
    else:
        frappe.db.set_value("User", user, "module_profile", want, update_modified=False)

    # Always clear first. On a change of profile the old rows are wrong, and on a
    # promotion to admin every row is wrong.
    frappe.db.delete("Block Module", {"parent": user, "parenttype": "User"})

    if want:
        for m in frappe.get_all("Block Module",
                                filters={"parent": want, "parenttype": "Module Profile"},
                                fields=["module"]):
            frappe.get_doc({
                "doctype": "Block Module", "parent": user, "parenttype": "User",
                "parentfield": "block_modules", "module": m.module,
            }).db_insert()

    # The desk reads blocked modules from the cached user, so without this the
    # change shows up only after the next cache expiry.
    frappe.clear_cache(user=user)


def apply_on_user_insert(doc, method=None):
    """Give a NEW user the site's Module Profile.

    Without this, module hiding would apply only to whoever existed when the
    plan was last synced. Every employee added afterwards - which is most of
    them, over a tenant's life - would see the full module list. The gate would
    quietly decay from the day it was switched on.

    Tenant admins are left alone, as everywhere else.
    """
    if doc.name in NEVER_TOUCH:
        return
    want = _profile_for(doc.name, [r.role for r in (doc.get("roles") or [])])
    if not want or not frappe.db.exists("Module Profile", want):
        return
    _write_profile(doc.name, want, doc=doc)


def apply_on_user_update(doc, method=None):
    """Re-evaluate a user whose roles changed.

    This lives on USER, not on Has Role, and that is the whole point. Editing
    roles in the user form never creates or deletes a Has Role document: Frappe
    deletes the removed rows with one SQL statement and writes the new ones with
    db_update(). No document is loaded, so nothing on the child doctype fires.
    Hooks on Has Role look right and never run.

    Promoting someone to System Manager gives them the full module list back;
    demoting them takes it away again. Without this the exemption is decided once,
    when the account is created, and never revisited - which is exactly how a user
    created as an admin keeps every ERPNext module after being demoted to Employee.
    """
    if doc.name in NEVER_TOUCH:
        return

    before = doc.get_doc_before_save()
    if not before:
        return

    now_roles = {r.role for r in (doc.get("roles") or [])}
    was_roles = {r.role for r in (before.get("roles") or [])}
    if now_roles == was_roles:
        return          # the common save: a phone number, a theme, a password

    try:
        want = _profile_for(doc.name, now_roles)
        if want and not frappe.db.exists("Module Profile", want):
            return      # nothing to apply on a site that was never synced
        _write_profile(doc.name, want, doc=doc)
    except Exception:
        # A failure here must not stop an administrator saving a user.
        frappe.log_error(title="module_access: role change re-apply failed",
                         message=frappe.get_traceback())


# ── Moving between the portal and the desk ───────────────────────────────────

NAVBAR_LABEL = "Switch to Employee Portal"

# ALV-152. An ACTION, not a Route. Frappe 16's desk menu (ui/menu.js) runs a
# row's `action` from an inline onclick, and does nothing at all with a Route
# row from Navbar Settings: it never gets a url or an onClick, so the click
# closed the menu and left the user in the desk. Single quotes only - menu.js
# puts this inside a double-quoted onclick attribute.
NAVBAR_ACTION = "window.location.assign('/hrms-employee')"
NAVBAR_ROW = {
    "item_label": NAVBAR_LABEL,
    "item_type": "Action",
    "action": NAVBAR_ACTION,
    "route": None,
    "is_standard": 0,
}


def sync_navbar_item(add_if_missing=True):
    """Put a working "Switch to Employee Portal" in the desk's user menu.

    Frappe owns that menu, and it is a real doctype - Navbar Settings, with a
    `settings_dropdown` table. Adding a row is supported; injecting markup into
    someone else's navbar with JavaScript is not.

    Idempotent: exactly one row. An old Route row (before ALV-152) is upgraded
    in place, never duplicated. With add_if_missing=False only an existing row
    is touched - the patch uses that, so a site that never had the item (the
    control plane) does not gain one.
    """
    settings = frappe.get_doc("Navbar Settings")
    row = next((r for r in settings.settings_dropdown if r.item_label == NAVBAR_LABEL), None)
    if row is None and not add_if_missing:
        return None
    if row is not None and row.item_type == "Action" and row.action == NAVBAR_ACTION \
            and not row.route:
        return NAVBAR_LABEL              # already right

    if row is None:
        settings.append("settings_dropdown", dict(NAVBAR_ROW))
    else:
        row.update(NAVBAR_ROW)
    settings.flags.ignore_permissions = True
    settings.save(ignore_permissions=True)
    frappe.db.commit()
    return NAVBAR_LABEL


@frappe.whitelist()
def get_switch_target():
    """Where the portal's switch control should send THIS user, and what to call it.

    Returns None when the user has no business in the desk, so the portal can
    hide the control entirely rather than offering a door that leads nowhere.
    """
    user = frappe.session.user
    if user in NEVER_TOUCH:
        return None
    roles = set(frappe.get_roles(user))

    if ADMIN_ROLES & roles:
        return {"label": "Switch to Admin", "url": "/app"}
    if HR_ROLES & roles:
        # /app/hr-setup is Frappe HR's own HR Setup workspace.
        return {"label": "Switch to HR Core", "url": "/app/hr-setup"}
    return None

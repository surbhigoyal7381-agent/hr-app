"""
Kinexus HRMS – Tenant Provisioning API
Manages Frappe sites (one per tenant) on this bench.

All endpoints require System Manager role.
Provisioning runs as a Frappe background job (queue=long) so the API
returns immediately with a job_id; the client polls get_provision_status().
"""

import frappe

from frappe.utils import nowdate

from alvoraa_portal.subscription import OPT_IN, PLANS, REQUIRED, requirement_error
import os
import shutil
import json
import re
import uuid
import subprocess
import secrets
import string

from frappe.utils import now_datetime

# ── Paths ──────────────────────────────────────────────────────────────────
def _bench_path():
    """Where this bench actually lives.

    This used to be hardcoded to "/home/frappe/frappe-bench", which is true in
    our container and false everywhere else - CI runs at /home/runner. The jobs
    file was then written to a path that did not exist, and because _write_jobs
    swallowed the error, provisioning appeared to work while recording nothing.
    """
    try:
        from frappe.utils import get_bench_path

        return get_bench_path()
    except Exception:
        return "/home/frappe/frappe-bench"


BENCH_PATH  = _bench_path()
SITES_DIR   = f"{BENCH_PATH}/sites"
JOBS_FILE   = f"{SITES_DIR}/kinexus_provision_jobs.json"

# Names a tenant can never take, because the address already means something
# else: deploy/nginx.conf sends admin. and champions. to another site, dev. to
# the dev stack, and www. belongs to the public website. A site created under
# one of these would exist and never receive a single request.
RESERVED_SUBDOMAINS = {"admin", "champions", "dev", "www"}


def base_domain_for_tenants():
    """The address every tenant's subdomain hangs off, e.g. ``alvoraa.co``.

    One place, read by the code that creates a tenant AND by the Tenant Admin page
    that previews the address. The page used to build its preview from the address
    in the browser, so once the console moved to admin.alvoraa.co it promised
    ``name.admin.alvoraa.co`` while the server created ``name.alvoraa.co``.
    """
    return os.environ.get("BASE_DOMAIN", "localhost")


def _reserved_subdomain_error(subdomain):
    """The refusal to show for a reserved name, or None when the name is free."""
    if (subdomain or "").strip().lower() in RESERVED_SUBDOMAINS:
        return (f"'{subdomain}' cannot be used as a tenant's subdomain: that address "
                "is already used by Alvora itself. Choose another name.")
    return None


# Directories inside sites/ that are NOT Frappe sites
_NOT_SITES = {"apps", "assets", "common_site_config.json", "currentsite.txt"}

# ── Guards against a half-deployed bench ───────────────────────────────────
#
# On 2026-08-23 a deploy replaced the web container but left the long-queue
# worker on the previous image. create_tenant sent an argument the old
# _run_provision did not accept, so the job died with a TypeError before it ran
# a single line - and because only the job itself ever writes status, the
# console showed "Queued" with an empty log for an hour.
#
# The guards below need nothing set per environment. They ship in the image and
# behave identically on dev, test and production.

# Bump ONLY when _run_provision's arguments change. The number travels with the
# job, so a worker on an older image can say exactly what is wrong instead of
# raising TypeError. This is deliberately NOT the app version: an unrelated
# release must not invalidate jobs that are already queued.
PROVISION_CONTRACT = 2

# A job that has not moved in this long is not queued, it is abandoned. Without
# this, one dead job blocks its subdomain for ever and the only cure is editing
# JSON on the server by hand.
#
# 30 minutes is chosen to sit ABOVE the RQ timeout on the job itself (1200s =
# 20 minutes), so a run that is genuinely still working can never be declared
# stale. Raise the job timeout and this must move with it.
STALE_AFTER_MINUTES = 30

# Anything matching these is stripped before a traceback reaches the jobs file.
# Provisioning passes generated passwords as job arguments, and RQ puts the
# arguments into the traceback.
_SECRET_HINT = ("password", "passwd", "secret", "token", "api_key", "api_secret")


def _redact(text):
    """Blank out anything password-shaped in a traceback before storing it."""
    if not text:
        return ""
    out = []
    for line in str(text).splitlines():
        low = line.lower()
        out.append("    <redacted - contained a secret>"
                   if any(h in low for h in _SECRET_HINT) else line)
    return "\n".join(out)


def _long_worker_alive():
    """Is anything actually listening on the long queue right now?

    Asks Redis what is running rather than trusting configuration, so it is
    correct in every environment without being told about any of them.
    """
    try:
        from frappe.utils.background_jobs import get_queue, get_workers

        return bool(get_workers(get_queue("long")))
    except Exception:
        # Never block provisioning because the check itself broke.
        frappe.log_error(title="tenant_api: long-worker check failed",
                         message=frappe.get_traceback())
        return True


def _is_stale(job):
    """True when a job claims to be running but has not moved for a long time."""
    if job.get("status") not in ("Queued", "Provisioning"):
        return False
    started = job.get("started_at")
    if not started:
        return False
    try:
        from frappe.utils import time_diff_in_seconds

        return time_diff_in_seconds(now_datetime(), started) > STALE_AFTER_MINUTES * 60
    except Exception:
        return False


def _effective_status(job):
    """The status to SHOW: a stalled job must not keep claiming to be queued."""
    return "Stalled" if _is_stale(job) else job.get("status")


def _update_job(pjob_id, **fields):
    """Merge fields into one job record.

    Re-reads immediately before writing. Both the web process and the worker
    write this file, so building the new contents from a copy read earlier would
    drop whatever the other one wrote in between.
    """
    jobs = _read_jobs()
    if pjob_id not in jobs:
        return
    jobs[pjob_id].update(fields)
    _write_jobs(jobs)


def _provision_failed(job, connection, type, value, traceback):
    """RQ failure callback - the only thing that reports a job that never ran.

    Registered with frappe.enqueue(on_failure=...). It fires even when the
    ARGUMENTS are rejected, which is the case an in-function try/except can
    never catch: _run_provision had not started, so it could not report on
    itself. Without this the console shows "Queued" for ever.
    """
    try:
        outer = job.kwargs or {}
        pjob_id = (outer.get("kwargs") or {}).get("pjob_id") or outer.get("pjob_id")
        if not pjob_id:
            return
        prev = (_read_jobs().get(pjob_id) or {}).get("log") or ""
        _forget_credentials(pjob_id)   # never keep a secret for a failed job
        _update_job(
            pjob_id,
            status="Failed",
            finished_at=str(now_datetime()),
            log=prev + "\n[" + str(now_datetime()) + "] The job failed before it "
                "could report on itself:\n" + _redact(value) + "\n",
        )
    except Exception:
        frappe.log_error(title="tenant_api: failure callback broke",
                         message=frappe.get_traceback())
    finally:
        # frappe.enqueue defaults on_failure to truncate_failed_registry, and
        # passing our own REPLACES it. Call it so the registry keeps being trimmed.
        try:
            from frappe.utils.background_jobs import truncate_failed_registry

            truncate_failed_registry(job, connection, type, value, traceback)
        except Exception:
            pass

# Plans → enabled module list
# PLAN_MODULES used to live here - a FOURTH copy of the plan definition, with a
# module list matching neither the admin page nor subscription.py. The single
# definition is alvoraa_portal/subscription.py.


# ══════════════════════════════════════════════════════════════════════════
# Public API – all require System Manager
# ══════════════════════════════════════════════════════════════════════════

@frappe.whitelist()
def list_tenants():
    """Return all Frappe sites on this bench with their tenant config."""
    _require_admin()
    jobs = _read_jobs()

    # Build a map of site_name → provisioning job (latest)
    provisioning_sites = {}
    for job in jobs.values():
        sn = job.get("site_name", "")
        # _effective_status, not the stored one: a job that died on arrival is
        # still recorded as "Queued" and would otherwise claim the row for ever.
        if _effective_status(job) in ("Queued", "Provisioning"):
            provisioning_sites[sn] = job

    tenants = []
    for site_name in _all_site_names():
        cfg = _read_site_config(site_name)

        if site_name in provisioning_sites:
            status = provisioning_sites[site_name]["status"]
        elif cfg.get("maintenance_mode"):
            status = "Suspended"
        elif cfg.get("tenant_name") or cfg.get("subscription_plan"):
            status = "Active"
        else:
            status = "Active"   # non-tenant Frappe site (e.g. hrms.localhost)

        raw_modules = _as_list(cfg.get("modules_enabled", [])) or []

        tenants.append({
            "site_name":     site_name,
            "tenant_name":   cfg.get("tenant_name", site_name),
            "plan":          cfg.get("subscription_plan", "—"),
            "status":        status,
            "primary_color": cfg.get("primary_color", "#1a7f5a"),
            "accent_color":  cfg.get("accent_color", "#f59e0b"),
            "logo_url":      cfg.get("tenant_logo_url", ""),
            "host_name":     cfg.get("host_name", f"http://{site_name}"),
            "modules":       raw_modules,
            # The authoritative selection, as `update_tenant` stored it. The
            # console used to rebuild its tick boxes from `modules` above, which
            # holds display LABELS, through a hand-written table of six names -
            # so every feature not in that table opened unticked and the next
            # save wrote it away. DTC lost Performance, Onboarding & Exit, Tax &
            # Benefits, Org Structure and Staff List that way on 26 Oct 2026.
            # Sent raw: None means a site with no list recorded, which is not
            # the same as a site with none selected.
            "features":      _as_list(cfg.get("features")),
            "support_email": cfg.get("support_email", ""),
        })

    # Sort: provisioning first, then alphabetical
    tenants.sort(key=lambda t: (0 if t["status"] in ("Queued","Provisioning") else 1,
                                t["tenant_name"].lower()))
    return tenants


@frappe.whitelist()
def create_tenant(subdomain, tenant_name, plan="starter",
                  hr_email="", admin_email="",
                  company_name="", company_abbr="", country="India",
                  currency="INR", timezone="Asia/Kolkata", fy_start_date="",
                  primary_color="#1a7f5a", accent_color="#f59e0b",
                  logo_url="", support_email="", modules=None,
                  alvoraa_plan=None, customer=None, packs=None,
                  implementation_fee=0, billing_frequency="Monthly"):
    """Validate inputs, enqueue provisioning, and record what was sold.

    Returns {job_id, site_name, started_at, ...} and NO credentials: they do not
    exist yet. The worker generates them, and get_provision_status returns them
    once the job reports Done.

    `alvoraa_plan` is the PRICED plan from the price list - a headcount band with
    a fee. It is not the same thing as `plan`, which is the old feature-bundle
    label derived from the ticked modules further down. Two different ideas wore
    the same word for a while, and a tenant provisioned on the "enterprise"
    bundle with twenty staff belongs on the "Starter" price band. The legacy
    label is still written so nothing that reads it breaks; nothing new reads it.

    Given `alvoraa_plan`, a subscription is created alongside the tenant. Without
    it, provisioning behaves exactly as it did - which is what keeps this safe to
    deploy on a live control plane.
    """
    _require_admin()

    subdomain = subdomain.strip().lower()
    base_domain = base_domain_for_tenants()
    site_name = f"{subdomain}.{base_domain}"

    # Normalise modules — accept list or JSON string from JS
    if modules is None:
        modules = ["hrms"]
    elif isinstance(modules, str):
        try:
            modules = json.loads(modules)
        except Exception:
            modules = [m.strip() for m in modules.split(",") if m.strip()]
    if "hrms" not in modules:
        modules = ["hrms"] + [m for m in modules if m != "hrms"]
    # Required features are not optional, so they are not the UI's to omit. The
    # admin console dropped them when editing an existing tenant, and the tenant
    # was then STORED without Leaves, Attendance, Expenses, HR Setup or the
    # portal. enabled_features() re-adds them on read, so the site still worked -
    # which is exactly what made it hard to see. Store what is true.
    modules = list(modules) + [f for f in REQUIRED if f not in modules]

    # Some features cannot stand on their own. Refused here rather than silently
    # adding what is missing: auto-enabling three unsold ERPNext modules because
    # a fourth box was ticked would be the subscription system performing a
    # subscription bypass. Checked BEFORE the site is created, so a bad selection
    # costs a message rather than a half-provisioned tenant.
    _unmet = requirement_error(modules)
    if _unmet:
        frappe.throw(_unmet)

    # Derive the plan label from the modules. This intentionally OVERWRITES the
    # `plan` argument: modules are the source of truth, so a caller cannot send a
    # label that contradicts what was actually provisioned.
    # Plan is derived from the feature set, using the ONE definition in
    # subscription.py. It used to be redefined here and again in update_tenant,
    # with a third copy in the admin page's JavaScript.
    plan = _plan_label(modules)

    # ── Validation ────────────────────────────────────────────────────────
    if not re.match(r'^[a-z0-9][a-z0-9\-]{1,30}[a-z0-9]$', subdomain):
        frappe.throw("Subdomain must be 3–32 chars: lowercase letters, numbers, hyphens only. "
                     "Must start and end with a letter or number.")

    _reserved = _reserved_subdomain_error(subdomain)
    if _reserved:
        frappe.throw(_reserved)

    if os.path.isdir(f"{SITES_DIR}/{site_name}"):
        frappe.throw(f"A tenant with subdomain '{subdomain}' already exists.")

    # Check not already being provisioned
    jobs = _read_jobs()
    for job in jobs.values():
        if job.get("site_name") != site_name:
            continue
        # A job that died on arrival used to block its subdomain for ever: the
        # status is only ever written by the job itself, so one that never ran
        # stayed "Queued" and the only cure was editing JSON on the server.
        if job.get("status") in ("Queued", "Provisioning") and not _is_stale(job):
            frappe.throw(f"'{site_name}' is already being provisioned (job {job['job_id']}).")

    # ── Pre-flight: can this possibly work? ───────────────────────────────
    # Checked here so the operator is told immediately, rather than several
    # minutes later inside `bench new-site`. The VALUE is deliberately not sent
    # to the worker: it reads the same variable from its own environment, which
    # keeps the database root password out of Redis.
    _require_db_root_password()


    # Queueing into a queue nobody reads looks exactly like success. The job sits
    # in Redis, the console says "Queued", and no error appears anywhere.
    if not _long_worker_alive():
        frappe.throw(
            "No background worker is running for the 'long' queue, so provisioning "
            "cannot start. Start the long worker on this bench and try again."
        )

    # `plan` is DERIVED from the ticked modules a few lines above, so it can only
    # be one of the registry's names. The old check rejected "custom" outright,
    # which made any selection that did not exactly match a preset impossible -
    # exactly what the Custom plan is for.
    if plan not in PLANS:
        frappe.throw(f"Invalid plan '{plan}'. Known plans: {', '.join(PLANS)}.")

    # ── Create job record ──────────────────────────────────────────────────
    #
    # No password is generated here, and none is passed to the worker. RQ stores
    # a job's arguments in Redis, so anything secret handed to enqueue() is
    # readable by anyone who can reach Redis - for every tenant, indefinitely.
    # The worker generates its own and puts them straight into Frappe's
    # encrypted store; see _store_credentials.
    #
    # Two real logins per tenant. Left blank, they are derived from the
    # subdomain so provisioning never depends on the operator remembering.
    hr_email = (hr_email or f"hr@{subdomain}.{base_domain}").strip().lower()
    admin_email = (admin_email or f"admin@{subdomain}.{base_domain}").strip().lower()
    job_id = uuid.uuid4().hex[:12]

    jobs[job_id] = {
        "job_id":          job_id,
        "site_name":       site_name,
        "tenant_name":     tenant_name,
        "plan":            plan,
        "status":          "Queued",
        "started_at":      str(now_datetime()),
        "finished_at":     None,
        # Not secret, and needed to label the credentials when the job finishes.
        "hr_email":        hr_email,
        "admin_email":     admin_email,
        "log":             "",
        "host_name":       f"http://{site_name}",
    }
    _write_jobs(jobs)

    # ── Enqueue background job ─────────────────────────────────────────────
    #
    # The job record above exists ONLY so the worker has somewhere to report.
    # It is not a tenant: a tenant is a real site directory with a config, and
    # list_tenants reads those, so nothing appears as a tenant until the site is
    # genuinely built.
    #
    # If the enqueue is refused, that record would otherwise sit at "Queued"
    # for ever, blocking its own subdomain. So a refusal marks it Failed
    # immediately and re-raises: nothing is left claiming to be in progress.
    try:
        frappe.enqueue(
            "alvoraa_portal.tenant_api._run_provision",
            queue="long",
            timeout=1200,
            job_name=f"provision_{job_id}",
            # Fires even when the ARGUMENTS are rejected - the one failure an
            # in-function try/except cannot catch, because the function never ran.
            on_failure=_provision_failed,
            # Travels with the job so a worker on an older image can say so.
            contract=PROVISION_CONTRACT,
            # kwargs forwarded to the function:
            pjob_id=job_id,
            site_name=site_name,
            tenant_name=tenant_name,
            plan=plan,
            modules=",".join(modules),
            primary_color=primary_color,
            accent_color=accent_color,
            logo_url=logo_url,
            support_email=support_email,
            base_domain=base_domain,
            hr_email=hr_email,
            admin_email=admin_email,
            company_name=company_name or tenant_name,
            company_abbr=company_abbr,
            country=country,
            currency=currency,
            timezone=timezone,
            fy_start_date=fy_start_date,
        )
    except Exception:
        _update_job(
            job_id,
            status="Failed",
            finished_at=str(now_datetime()),
            log="Could not queue the provisioning job:\n"
                + _redact(frappe.get_traceback()),
        )
        raise

    subscription = _create_subscription(
        site_name, alvoraa_plan, customer, modules, packs,
        implementation_fee, billing_frequency)

    return {
        "job_id":         job_id,
        "site_name":      site_name,
        "subscription":   subscription,
        # Provisioning takes minutes and runs in a background worker. The console
        # shows this so the operator can close the dialog and come back, rather
        # than watching a spinner.
        "started_at":     str(now_datetime()),
        "estimated_minutes": 8,
        "host_name":      f"http://{site_name}",
        # No credentials here: they do not exist yet. The worker generates them
        # and get_provision_status hands them back once the job reports Done.
        "hr_email":       hr_email,
        "admin_email":    admin_email,
    }


@frappe.whitelist()
def get_provision_status(job_id):
    """Poll a single provisioning job."""
    _require_admin()
    jobs = _read_jobs()
    job = jobs.get(job_id)
    if not job:
        frappe.throw(f"Job '{job_id}' not found.")
    job = dict(job)

    # Credentials live in Frappe's encrypted store, not in the jobs file. They
    # are handed back only for a job that actually produced a tenant.
    if job.get("status") == "Done":
        creds = _read_credentials(job_id)
        job["admin_password"] = creds.get("admin_password", "")
        job["users"] = [
            {"role": "HR Manager", "email": job.get("hr_email", ""),
             "password": creds.get("hr_password", "")},
            {"role": "System Manager", "email": job.get("admin_email", ""),
             "password": creds.get("user_admin_password", "")},
        ]
    else:
        job["admin_password"] = ""
        job["users"] = []

    if _is_stale(job):
        job["status"] = "Stalled"
        job["log"] = (job.get("log") or "") + (
            f"[{now_datetime()}] No progress for over {STALE_AFTER_MINUTES} minutes. "
            f"The worker that should run this is probably not running. "
            f"This subdomain is free to try again.\n"
        )
    return job


@frappe.whitelist()
def list_provision_jobs():
    """Return all provisioning jobs, newest first, with secrets redacted.

    The initial admin password is returned exactly twice: by create_tenant, and
    by get_provision_status for the job the caller is actively polling. A bulk
    listing has no reason to hand back every tenant's credentials, so strip it.
    """
    _require_admin()
    jobs = _read_jobs()
    redacted = []
    for job in jobs.values():
        job = dict(job)
        job["status"] = _effective_status(job)
        job["admin_password"] = ""
        job["admin_password_redacted"] = True
        redacted.append(job)
    return sorted(redacted, key=lambda j: j.get("started_at", ""), reverse=True)


@frappe.whitelist()
def suspend_tenant(site_name, suspend=1):
    """Put a site in maintenance mode (suspend=1) or bring it back (suspend=0)."""
    _require_admin()
    _validate_site_name(site_name)
    if not os.path.isdir(f"{SITES_DIR}/{site_name}"):
        frappe.throw(f"Site '{site_name}' not found.")

    flag = "on" if frappe.parse_json(suspend) else "off"
    result = _bench_run(f"--site {site_name} set-maintenance-mode {flag}")
    if result.returncode != 0:
        frappe.throw("Failed to change maintenance mode: " + result.stderr)

    new_status = "Suspended" if flag == "on" else "Active"
    return {"status": new_status, "site_name": site_name}


@frappe.whitelist()
def update_tenant(site_name, tenant_name="", plan="", modules=None,
                  primary_color="", accent_color="", support_email="",
                  logo_url="", remove_logo=0):
    """Update an existing tenant's config; queues a background app-install if new modules need it.

    Three logo cases, and only three:

    - neither `logo_url` nor `remove_logo` - the logo is not touched at all.
      This is what every edit that is not about the logo does, and a test pins
      it.
    - `logo_url` - the new file goes through the same copy step as provisioning
      (see `_stage_tenant_logo`), so the tenant holds the file before the path
      is stored. A source that is missing or is not a picture is reported in
      the returned message and nothing is written.
    - `remove_logo` - `tenant_logo_url` is set to an EMPTY value. Not a path to
      a file that is not there: empty, so the login page falls back to the
      Alvoraa mark.

    Sending both is a mistake, and it is refused rather than guessed at.
    """
    _require_admin()
    _validate_site_name(site_name)

    if not os.path.isdir(f"{SITES_DIR}/{site_name}"):
        frappe.throw(f"Site '{site_name}' not found.")

    # Normalize modules list
    if modules is not None:
        if isinstance(modules, str):
            try:
                modules = json.loads(modules)
            except Exception:
                modules = [m.strip() for m in modules.split(",") if m.strip()]
        if "hrms" not in modules:
            modules = ["hrms"] + [m for m in modules if m != "hrms"]
        # Required features are not optional, so they are not the UI's to omit. The
        # admin console dropped them when editing an existing tenant, and the tenant
        # was then STORED without Leaves, Attendance, Expenses, HR Setup or the
        # portal. enabled_features() re-adds them on read, so the site still worked -
        # which is exactly what made it hard to see. Store what is true.
        modules = list(modules) + [f for f in REQUIRED if f not in modules]

        # Same gate as create_tenant. An existing tenant can be edited into an
        # impossible selection just as easily as a new one, and here it is worse:
        # the app would install onto a live site and every screen would then be
        # refused by our own access control.
        _unmet = requirement_error(modules)
        if _unmet:
            frappe.throw(_unmet)

    # Derive plan label from module set - the SAME function create_tenant uses.
    # It used to be a second copy of the comparison here, which is how the two
    # drifted: this one never stripped the `hrms` marker either.
    #
    # No local import. There used to be one here, and because Python makes a name
    # local to the whole function the moment it is imported anywhere inside it,
    # `REQUIRED` was unbound at the line forty rows ABOVE that adds the required
    # features - so update_tenant raised UnboundLocalError for any caller that
    # passed a module list. Both names come from the module-level import instead.
    if modules is not None:
        plan = _plan_label(modules)

    # Update scalar site_config values
    for key, val in [
        ("tenant_name",      tenant_name),
        ("subscription_plan", plan),
        ("primary_color",    primary_color),
        ("accent_color",     accent_color),
        ("support_email",    support_email),
    ]:
        if val:
            r = _bench_run(f'--site {site_name} set-config {key} "{val}"')
            if r.returncode != 0:
                frappe.throw(f"Failed to update {key}: {r.stderr}")

    # Same rule as provisioning: a relative /files/ path is copied to the
    # tenant before it is stored, and a missing source is reported rather
    # than stored as a broken image.
    notes = ""
    drop_logo = _as_flag(remove_logo)
    if drop_logo and logo_url:
        frappe.throw("Choose one: upload a new logo, or remove the one that is there.")
    if drop_logo:
        # An EMPTY value, never a path to a file that is not there. auth.py then
        # hands the login page logo_url: "" and the page falls back to the
        # Alvoraa mark. The old file is left on disk on purpose - see the slice
        # notes; one control-plane upload can be referenced elsewhere.
        r = _bench_run(f'--site {site_name} set-config tenant_logo_url ""')
        if r.returncode != 0:
            frappe.throw(f"Failed to remove the logo: {r.stderr}")
    elif logo_url:
        stored_logo, logo_warn = _stage_tenant_logo(site_name, logo_url)
        if stored_logo:
            r = _bench_run(f'--site {site_name} set-config tenant_logo_url "{stored_logo}"')
            if r.returncode != 0:
                frappe.throw(f"Failed to update tenant_logo_url: {r.stderr}")
        if logo_warn:
            notes = " " + logo_warn

    # Update modules_enabled list
    if modules is not None:
        _MOD_MAP = {
            "hrms":        "hrms",
            "payroll":     "Payroll",
            "recruitment": "Recruitment",
            "vendor":      "Vendor Portal",
            "goals":       "Goals",
            "analytics":   "Analytics",
        }
        modules_enabled = [_MOD_MAP.get(m, m) for m in modules]

        # `features` is the authoritative value: the raw selection ids the
        # registry understands (portal, payroll, erp_accounts...).
        # `modules_enabled` keeps human labels for display and older callers.
        # Writing only labels meant subscription.enabled_features() could not
        # read the selection back.
        r = _bench_run(f"--site {site_name} set-config -p features '{json.dumps(list(modules))}'")
        if r.returncode != 0:
            frappe.throw(f"Failed to update features: {r.stderr}")
        # -p makes bench evaluate the value as a Python object. Without it the
        # JSON is stored as a STRING, so site_config holds
        #   "modules_enabled": "[\"hrms\", \"Payroll\", ...]"
        # instead of a list. Anything doing len() or iterating over it then reads
        # characters, not module names.
        r = _bench_run(f"--site {site_name} set-config -p modules_enabled '{json.dumps(modules_enabled)}'")
        if r.returncode != 0:
            frappe.throw(f"Failed to update modules: {r.stderr}")

    _bench_run(f"--site {site_name} clear-cache")

    # The Module Profile is rebuilt in the BACKGROUND, never inside this request
    # (ALV-344). It re-saves every user, which took 153 s on a 407-user tenant;
    # run here under a 30 s limit it timed out, the request failed with a 500,
    # and the app install below was never queued - the plan said CRM, the site
    # had no CRM. When apps are being installed the install job runs the sync
    # itself, AFTER the installs, so the new apps' menus are gated too.

    # Queue background install for any newly-added apps not yet on the site
    if modules is not None:
        installed = _get_installed_apps(site_name)
        needs_vendor = "vendor" in modules and "alvoraa_portal" not in installed
        needs_goals  = "goals"  in modules and "alvoraa_goals"          not in installed
        needs_india  = ("india_compliance" in modules
                        and "india_compliance" not in installed)
        needs_crm    = "crm" in modules and "crm" not in installed
        needs_whatsapp = "whatsapp" in modules and "frappe_whatsapp" not in installed
        needs_lms    = "lms" in modules and "lms" not in installed
        needs_helpdesk = "helpdesk" in modules and "helpdesk" not in installed

        if (needs_vendor or needs_goals or needs_india or needs_crm or needs_whatsapp
                or needs_lms or needs_helpdesk):
            job_id = uuid.uuid4().hex[:12]
            cfg = _read_site_config(site_name)
            jobs = _read_jobs()
            jobs[job_id] = {
                "job_id":         job_id,
                "site_name":      site_name,
                "tenant_name":    cfg.get("tenant_name", site_name),
                "plan":           plan or cfg.get("subscription_plan", "custom"),
                "status":         "Provisioning",
                "started_at":     str(now_datetime()),
                "finished_at":    None,
                "admin_password": "",
                "log":            f"[{now_datetime()}] Installing additional module apps…\n",
                "host_name":      cfg.get("host_name", f"http://{site_name}"),
            }
            _write_jobs(jobs)
            frappe.enqueue(
                "alvoraa_portal.tenant_api._run_install_modules",
                queue="long",
                # india_compliance adds 25 doctypes and custom fields to
                # ERPNext's invoices on a site that already holds data; 600s
                # was sized for alvoraa_goals alone.
                timeout=1800,
                job_name=f"install_modules_{job_id}",
                pjob_id=job_id,
                site_name=site_name,
                install_vendor=needs_vendor,
                install_goals=needs_goals,
                install_india_compliance=needs_india,
                install_crm=needs_crm,
                install_whatsapp=needs_whatsapp,
                install_lms=needs_lms,
                install_helpdesk=needs_helpdesk,
                sync_access=True,
            )
            return {
                "status": "installing",
                "job_id": job_id,
                "message": "Configuration saved. Installing new module apps in the background." + notes,
            }

        frappe.enqueue(
            "alvoraa_portal.tenant_api._sync_access",
            queue="long",
            timeout=1200,
            job_name=f"sync_access_{site_name}",
            site_name=site_name,
        )
        return {"status": "ok",
                "message": "Tenant configuration updated. Menus update in the background "
                           "within a few minutes." + notes}

    return {"status": "ok", "message": "Tenant configuration updated." + notes}


def _sync_access(site_name):
    """Background job: rebuild a tenant's Module Profile and re-save its users.

    Never fatal: the plan is already recorded, the desk just shows too much
    until this succeeds. Returns a line for a job log."""
    try:
        r = _bench_run(f"--site {site_name} execute alvoraa_portal.module_access.sync_site",
                       timeout=900)
    except subprocess.TimeoutExpired:
        r = None
    if r is None or r.returncode != 0:
        frappe.log_error(title=f"module_access sync failed for {site_name}",
                         message="timed out after 900 s" if r is None else (r.stderr or ""))
        return f"[{now_datetime()}] [WARN] Menus NOT updated - see Error Log.\n"
    return f"[{now_datetime()}] Menus updated.\n"


@frappe.whitelist()
def get_tenant_stats(site_name):
    """Return live stats from a tenant site (user count, last backup, etc.)."""
    _require_admin()
    _validate_site_name(site_name)

    stats = {"site_name": site_name, "users": 0, "last_backup": None}
    try:
        r = _bench_run(
            f"--site {site_name} execute frappe.db.count "
            "--args '[\"User\"]' --kwargs '{\"filters\": {\"enabled\": 1}}'",
            timeout=10
        )
        if r.returncode == 0:
            lines = r.stdout.strip().splitlines()
            stats["users"] = int(lines[-1]) if lines else 0
    except Exception:
        pass

    return stats


# ══════════════════════════════════════════════════════════════════════════
# Background job (called by Frappe worker, not directly by API)
# ══════════════════════════════════════════════════════════════════════════

def _run_provision(pjob_id, site_name, tenant_name, plan, modules,
                   primary_color, logo_url, support_email,
                   base_domain,
                   accent_color="#f59e0b",
                   hr_email=None, admin_email=None,
                   company_name=None, company_abbr=None, country="India",
                   currency="INR", timezone="Asia/Kolkata", fy_start_date=None,
                   contract=None, **extra):
    """
    Runs in a Frappe long-queue worker.
    Calls provision_tenant.sh and writes status back to JOBS_FILE.

    `**extra` is deliberate. A deploy can leave this worker on an older image
    than the web process that queued the job, and an unknown keyword used to
    raise TypeError before the first line ran - which no handler here could
    report. Unknown arguments are now absorbed, and the mismatch is reported
    below in words instead.
    """
    def _update(status, log_append="", finished=False):
        jobs = _read_jobs()
        if pjob_id in jobs:
            jobs[pjob_id]["status"] = status
            if log_append:
                # provision_tenant.sh prints the new tenant's password in its
                # summary box, and everything it prints is captured here and
                # stored in the jobs file - which the console serves back over
                # HTTP. Moving secrets out of Redis and out of the job record
                # counts for nothing if they walk back in through the log.
                jobs[pjob_id]["log"] = (jobs[pjob_id].get("log") or "") + _redact(log_append)
            if finished:
                jobs[pjob_id]["finished_at"] = str(now_datetime())
                if status != "Done":
                    # A failed run leaves no usable tenant, so its passwords are
                    # of value to nobody except an attacker.
                    _forget_credentials(pjob_id)
        _write_jobs(jobs)

    # The web process stamps the contract it was built against. A lower number
    # here means this worker is running older code than the site that queued the
    # job, and provisioning would silently skip whatever the new arguments carry.
    if contract is not None and int(contract) > PROVISION_CONTRACT:
        _update(
            "Failed",
            f"[{now_datetime()}] This job was created by a newer build "
            f"(contract {contract}) than the worker running it "
            f"(contract {PROVISION_CONTRACT}).\n"
            f"The worker is on an older image than the web process. Redeploy the "
            f"whole stack - including the long-queue worker - and create the "
            f"tenant again. No site was created.\n",
            finished=True,
        )
        return

    if extra:
        _update("Queued", f"[{now_datetime()}] Ignoring unknown arguments from a "
                          f"newer build: {', '.join(sorted(extra))}\n")

    _update("Provisioning", f"[{now_datetime()}] Starting provisioning for {site_name}…\n")

    # Secrets are generated HERE, in the worker, and never travel through the
    # queue. They go straight into Frappe's encrypted store, and reach the
    # operator through get_provision_status once the job is Done.
    admin_password      = _generate_password()
    hr_password         = _generate_password()
    user_admin_password = _generate_password()
    _store_credentials(pjob_id,
                       admin_password=admin_password,
                       hr_password=hr_password,
                       user_admin_password=user_admin_password)

    # Read from this worker's own environment rather than accepting it as a job
    # argument, which would put the database root password into Redis.
    db_root_password = _require_db_root_password()

    subdomain = site_name.split(".")[0]
    env = {
        **os.environ,
        "BASE_DOMAIN":     base_domain,
        "ADMIN_PASSWORD":  admin_password,
        "DB_ROOT_PASSWORD": db_root_password,
        "PRIMARY_COLOR":   primary_color,
        "ACCENT_COLOR":    accent_color or "#f59e0b",
        "SUPPORT_EMAIL":   support_email or "support@kinexus.in",
    }

    try:
        result = subprocess.run(
            ["bash", "/workspace/provision_tenant.sh", subdomain, tenant_name, plan, modules],
            capture_output=True,
            text=True,
            cwd=BENCH_PATH,
            env=env,
            timeout=900,
        )

        log = result.stdout
        if result.stderr:
            log += f"\n--- stderr ---\n{result.stderr}"

        if result.returncode == 0:
            # Write extra config that provision_tenant.sh doesn't cover
            # Finish ERPNext's setup wizard here, or the tenant's first
            # Administrator login is met with "Setup your organization". We
            # already know the company name; the rest has sane defaults.
            import json as _sj
            _setup = {
                "company_name": company_name or tenant_name,
                "company_abbr": company_abbr or "",
                "country": country, "currency": currency, "timezone": timezone,
                "fy_start_date": fy_start_date or "",
                "email": admin_email,
            }
            rs = _bench_run(
                f"--site {site_name} execute alvoraa_portal.tenant_setup.complete_company_setup "
                f"--kwargs '{_sj.dumps(_setup)}'",
                timeout=600,
            )
            if rs.returncode != 0:
                # BOTH streams. `bench execute` wraps a failing call in its own
                # fallback and reports that instead, on stdout - so stderr came
                # back empty and the real error was thrown away. That cost hours.
                log += ("\n[WARN] company setup did not complete."
                        "\n--- stderr ---\n" + (rs.stderr or "(empty)") +
                        "\n--- stdout ---\n" + (rs.stdout or "(empty)") + "\n")

            # Frappe CRM, when sold - HERE, after the wizard, and nowhere earlier.
            # provision_tenant.sh deliberately skips it: the CRM's
            # setup_wizard_complete hook seeds fake users and leads on a site
            # where it is installed before the wizard finishes. The helper
            # re-checks the wizard state on the site itself rather than trusting
            # the return code above. (Slice 040.)
            if "crm" in [m.strip() for m in (modules or "").split(",")]:
                _installed, crm_msg = _install_crm_after_wizard(site_name)
                log += "\n" + crm_msg + "\n"

            # Every tenant starts with two real logins. A fresh Frappe site has
            # only `Administrator`, which is shared and unattributable - not
            # something to hand a customer.
            import json as _json
            # Emails and the tenant name are not secret, so they can go on the
            # command line. The two passwords MUST NOT: `ps` shows a process's
            # arguments to every user on the box, and shells record them in
            # history. They travel in the environment instead, which the kernel
            # exposes only to the process owner.
            _users = {
                "hr_email": hr_email, "admin_email": admin_email,
                "tenant_name": tenant_name,
            }
            ru = _bench_run(
                f"--site {site_name} execute alvoraa_portal.tenant_setup.create_default_users "
                f"--kwargs '{_json.dumps(_users)}'",
                env={**env,
                     "TENANT_HR_PASSWORD": hr_password,
                     "TENANT_ADMIN_PASSWORD": user_admin_password},
            )
            if ru.returncode != 0:
                log += ("\n[WARN] default users not created."
                        "\n--- stderr ---\n" + (ru.stderr or "(empty)") +
                        "\n--- stdout ---\n" + (ru.stdout or "(empty)") + "\n")

            import shlex as _shlex
            import json as _json2

            # Record WHICH features were bought, before applying them.
            #
            # Provisioning wrote `modules_enabled` (legacy labels for the tenant list)
            # and `subscription_plan`, but never `features`. enabled_features() reads
            # `features` first and falls back to the PLAN NAME - and the plan name is
            # derived from the selection, so any tenant that ticked one non-preset
            # feature became `custom`, which grants everything. The result: a tenant
            # that bought Goals and the Vendor Portal was gated as if it had bought the
            # entire product. Its Module Profile was built correctly - from the wrong
            # feature list.
            #
            # `set-config -p` parses the value as JSON, so the list stays a list.
            feature_ids = [m.strip() for m in (modules or '').split(',') if m.strip()]
            rf = _bench_run(
                f"--site {site_name} set-config -p features "
                + _shlex.quote(_json2.dumps(feature_ids)))
            if rf.returncode != 0:
                log += ("\n[WARN] feature list not recorded; the plan name decides "
                        "entitlement, which grants too much.\n"
                        + (rf.stderr or "(empty)") + "\n")

            # Apply the plan to the desk. This lived ONLY in update_tenant, so a
            # brand-new tenant was gated by nothing at all: measured on a live
            # tenant, its Module Profile blocked 0 modules and the desk showed
            # Payroll, Recruitment and every ERPNext module regardless of what was
            # ticked. Editing the tenant afterwards was the only thing that ever
            # applied it.
            rs = _bench_run(
                f"--site {site_name} execute alvoraa_portal.module_access.sync_site",
                timeout=300)
            if rs.returncode != 0:
                # Not fatal: the tenant works, the desk just shows too much.
                log += ("\n[WARN] module access not applied."
                        "\n--- stderr ---\n" + (rs.stderr or "(empty)") +
                        "\n--- stdout ---\n" + (rs.stdout or "(empty)") + "\n")
            else:
                log += "\n" + (rs.stdout or "").strip() + "\n"

            # Seed the settings a new tenant starts with. PROVISIONING ONLY -
            # deliberately not in update_tenant, because every tenant that
            # already exists has never been seeded, and seeding them on their
            # next plan change would retro-fit configuration onto a live
            # customer. Existing tenants keep what they have.
            #
            # baseline.apply() is guarded by a marker on the site, so even here
            # it can only ever run once.
            rb = _bench_run(
                f"--site {site_name} execute alvoraa_portal.baseline.apply",
                timeout=300)
            if rb.returncode != 0:
                # Not fatal. A tenant missing a default is a worse day than a
                # tenant that does not exist.
                log += ("\n[WARN] baseline defaults not applied."
                        "\n--- stderr ---\n" + (rb.stderr or "(empty)") + "\n")
            else:
                log += "\n" + (rb.stdout or "").strip() + "\n"

            # The console uploads the logo to the CONTROL PLANE's public files
            # and hands over a relative /files/<name> path. Frappe keeps public
            # files per site, so the tenant never had the file: every tenant
            # page showed a broken image, while the console's own tenant list
            # rendered the same path against the control plane and looked
            # fine - which is why nobody noticed. Copy the file across first.
            stored_logo, logo_warn = _stage_tenant_logo(site_name, logo_url)
            if logo_warn:
                log += "\n" + logo_warn + "\n"
            if stored_logo:
                _bench_run(f"--site {site_name} set-config tenant_logo_url \"{stored_logo}\"")

            # Update host_name in jobs file
            jobs = _read_jobs()
            if pjob_id in jobs:
                jobs[pjob_id]["host_name"] = f"http://{site_name}"
            _write_jobs(jobs)

            # A failed company setup used to end with the same green tick as a
            # clean run (ALV-345: tft.alvoraa.co had no company and no CRM).
            end = ("✅ Provisioning complete." if "[WARN]" not in log else
                   "⚠️ Provisioning finished WITH WARNINGS - read every [WARN] above "
                   "before handing this tenant over.")
            _update("Done", log + f"\n[{now_datetime()}] {end}\n", finished=True)
        else:
            _update("Failed", log + f"\n[{now_datetime()}] ❌ Script exited with code {result.returncode}.\n", finished=True)

    except subprocess.TimeoutExpired:
        _update("Failed", f"\n[{now_datetime()}] ❌ Timed out after 15 minutes.\n", finished=True)
    except Exception as exc:
        _update("Failed", f"\n[{now_datetime()}] ❌ Exception: {exc}\n", finished=True)


# A public file name as upload_file produces it: no directory part, no leading
# dot. Anything else is refused before a path is built, so a crafted value can
# never make the copy read outside the control plane's public/files folder.
_PUBLIC_FILE_URL = re.compile(r"^/files/([A-Za-z0-9][A-Za-z0-9._ ()-]*)$")

# The picture formats we accept for a logo, and the same list both upload
# controls in the console offer. A logo is only ever drawn in an <img>, so
# anything else is a mistake or an attempt - refuse it rather than store a path
# that will never show anything. (Slice 031.)
#
# SVG and GIF were dropped on the user's decision, 2026-09-19. An SVG opened
# directly at /files/<name>.svg runs its own script on the tenant's own origin,
# and an animated logo is a behaviour nobody asked for. THIS list is the guard,
# not the browser's `accept` attribute - `accept` only filters a file picker and
# anyone calling the endpoint directly walks straight past it.
_LOGO_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")

# An absolute logo URL is stored by handing it to `bench set-config`, and
# `_bench_run` builds its command as a STRING and runs it with shell=True. Only
# a control-plane System Manager can reach this, and that account can already
# run bench commands, so this is not an escalation - but slice 031 makes the
# value reachable from a form, so the shape is pinned here: a plain http(s) URL
# with no quote, space, backtick, dollar, semicolon, ampersand, pipe, newline or
# angle bracket. Anything fancier is refused, not escaped.
_SAFE_ABSOLUTE_LOGO_URL = re.compile(r"^https?://[A-Za-z0-9._~:/?#\[\]@!*+,=%()-]+$",
                                     re.IGNORECASE)

_BAD_LOGO_TYPE = ("[WARN] Logo not applied: we accept PNG, JPG or WEBP. "
                  "Save your logo as a PNG and upload it again.")


def _stage_tenant_logo(site_name, logo_url, control_site=None):
    """Make an uploaded logo reachable from the tenant's own site.

    Returns (url_to_store, warning). `url_to_store` is empty when nothing
    should be written to site_config; `warning` is a "[WARN] ..." line for the
    job log or the API message when the logo could not be applied.

    - absolute http(s) URL: stored as-is, nothing copied
    - /files/<name>: copied from sites/<control site>/public/files to
      sites/<tenant>/public/files and stored as the same relative path, so the
      tenant stays self-contained
    - source missing, or a name with a directory part: not stored, warned
    - a file that is not a picture we can draw, or a web address with shell
      characters in it: not stored, warned (slice 031)
    """
    logo_url = (logo_url or "").strip()
    if not logo_url:
        return "", ""
    if re.match(r"^https?://", logo_url, re.IGNORECASE):
        if not _SAFE_ABSOLUTE_LOGO_URL.match(logo_url):
            return "", ("[WARN] Logo not applied: that web address has characters we "
                        "cannot store. Use a plain https:// link to the image file.")
        if not logo_url.lower().rsplit("?", 1)[0].endswith(_LOGO_EXTENSIONS):
            return "", _BAD_LOGO_TYPE
        return logo_url, ""

    m = _PUBLIC_FILE_URL.match(logo_url)
    name = m.group(1) if m else ""
    if not name or ".." in name or os.path.basename(name) != name:
        return "", ("[WARN] Logo not applied: the logo address must be a /files/<name> "
                    "path from the console upload or an http(s) URL.")
    if not name.lower().endswith(_LOGO_EXTENSIONS):
        return "", _BAD_LOGO_TYPE

    control_site = control_site or getattr(frappe.local, "site", None)
    if not control_site:
        return "", "[WARN] Logo not applied: could not tell which site holds the upload."

    src = os.path.join(SITES_DIR, control_site, "public", "files", name)
    if not os.path.isfile(src):
        return "", (f"[WARN] Logo not applied: {name} was not found on the control plane. "
                    "Upload it again from the console.")

    dst_dir = os.path.join(SITES_DIR, site_name, "public", "files")
    os.makedirs(dst_dir, exist_ok=True)
    shutil.copy2(src, os.path.join(dst_dir, name))
    return f"/files/{name}", ""


def _get_installed_apps(site_name):
    """Return list of Frappe app names installed on a site."""
    r = _bench_run(f"--site {site_name} list-apps", timeout=15)
    if r.returncode != 0:
        return []
    # `bench list-apps` prints "name version branch", e.g.
    #     alvoraa_portal 0.0.1      UNVERSIONED
    # Keeping the whole line meant `"alvoraa_portal" not in installed` was always
    # True, so every tenant update queued a background install for apps that were
    # already there. Take the first column only.
    apps = []
    for line in r.stdout.strip().splitlines():
        line = line.strip()
        if line:
            apps.append(line.split()[0])
    return apps


def _setup_wizard_complete(site_name):
    """Whether the site's setup wizard has finished, asked of the site itself.

    Frappe's own answer (frappe.is_setup_complete: frappe AND erpnext marked
    complete in Installed Applications), not a guess from a return code.
    `bench execute` prints the return value as JSON, so the last line is `true`
    or `false` - checked on the bench (Frappe 16.33.1), not assumed; the Python
    spelling `True` is accepted too in case that ever changes. Anything else -
    a failed command, an empty answer - counts as NOT complete, because the cost
    of a wrong "yes" is fake users with logins on a customer's site, and the
    cost of a wrong "no" is one install to run by hand.
    """
    r = _bench_run(f"--site {site_name} execute frappe.is_setup_complete", timeout=60)
    if r.returncode != 0:
        return False
    lines = [ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip()]
    return bool(lines) and lines[-1] in ("true", "True")


def _install_crm_after_wizard(site_name):
    """Install Frappe CRM on a site, but only once its setup wizard is done.

    Returns (installed, message). Both install paths - a new tenant and a plan
    change on an existing one - go through here, so the guard cannot be
    forgotten on one of them. The CRM's setup_wizard_complete hook
    (crm.demo.api.create_demo_data) seeds three fake @example.com System Users
    with Sales roles and fake leads on any site where the app is present when
    the wizard finishes. Installing after the wizard is the only reliable way to
    keep that off a customer's tenant. (Slice 040.)
    """
    if not _setup_wizard_complete(site_name):
        return False, ("[WARN] crm NOT installed: the setup wizard has not completed on "
                       "this site, and the CRM seeds demo users if installed before it. "
                       "Finish the wizard, then run: bench --site "
                       f"{site_name} install-app crm")
    # Long: 44 doctypes, 32 patches, default records and custom fields on
    # Contact, Email Account and Web Form.
    r = _bench_run(f"--site {site_name} install-app crm", timeout=900)
    if r.returncode != 0:
        return False, ("[WARN] crm install failed."
                       "\n--- stderr ---\n" + (r.stderr or "(empty)") +
                       "\n--- stdout ---\n" + (r.stdout or "(empty)"))
    return True, (r.stdout or "").strip()


def _run_install_modules(pjob_id, site_name, install_vendor=False, install_goals=False,
                         install_india_compliance=False, install_crm=False,
                         install_whatsapp=False, install_lms=False,
                         install_helpdesk=False, sync_access=False):
    """Background job: install additional Frappe apps on an existing site.

    `sync_access` rebuilds the Module Profile after the installs, whether they
    worked or not, because the plan has already changed (ALV-344)."""
    def _update(status, log_append="", finished=False):
        jobs = _read_jobs()
        if pjob_id in jobs:
            jobs[pjob_id]["status"] = status
            if log_append:
                # provision_tenant.sh prints the new tenant's password in its
                # summary box, and everything it prints is captured here and
                # stored in the jobs file - which the console serves back over
                # HTTP. Moving secrets out of Redis and out of the job record
                # counts for nothing if they walk back in through the log.
                jobs[pjob_id]["log"] = (jobs[pjob_id].get("log") or "") + _redact(log_append)
            if finished:
                jobs[pjob_id]["finished_at"] = str(now_datetime())
        _write_jobs(jobs)

    try:
        if install_vendor:
            _update("Provisioning", f"[{now_datetime()}] Installing alvoraa_portal…\n")
            r = _bench_run(f"--site {site_name} install-app alvoraa_portal", timeout=300)
            if r.returncode != 0:
                raise RuntimeError(f"alvoraa_portal install failed:\n{r.stderr}")
            _update("Provisioning", r.stdout + "\n")

        if install_goals:
            _update("Provisioning", f"[{now_datetime()}] Installing alvoraa_goals…\n")
            r = _bench_run(f"--site {site_name} install-app alvoraa_goals", timeout=300)
            if r.returncode != 0:
                raise RuntimeError(f"alvoraa_goals install failed:\n{r.stderr}")
            _update("Provisioning", r.stdout + "\n")

        if install_india_compliance:
            # Longer than the others on purpose: 25 doctypes plus custom fields
            # on ERPNext's invoice doctypes, on a site that already has data.
            _update("Provisioning", f"[{now_datetime()}] Installing india_compliance…\n")
            r = _bench_run(f"--site {site_name} install-app india_compliance", timeout=900)
            if r.returncode != 0:
                raise RuntimeError(f"india_compliance install failed:\n{r.stderr}")
            _update("Provisioning", r.stdout + "\n")

            # Audit Trail ships with the app and is switched on rather than sold.
            # It protects accounting documents, so anyone who has those documents
            # should have them protected - charging separately would price a
            # legal obligation. Not fatal if it fails: the tenant has the app.
            ra = _bench_run(
                f"--site {site_name} execute "
                "frappe.client.set_value --args "
                "\"['Accounts Settings','Accounts Settings','enable_audit_trail',1]\"",
                timeout=120)
            _update("Provisioning",
                    f"[{now_datetime()}] Audit trail "
                    + ("enabled.\n" if ra.returncode == 0
                       else "could NOT be enabled - switch it on in Accounts Settings.\n"))

        if install_crm:
            _update("Provisioning", f"[{now_datetime()}] Installing crm…\n")
            ok, crm_msg = _install_crm_after_wizard(site_name)
            if not ok:
                # Not fatal for the other apps in this job, but the operator
                # must see it: the feature is ticked and the app is not there.
                raise RuntimeError(crm_msg)
            _update("Provisioning", crm_msg + "\n")

        if install_whatsapp:
            # No wizard guard needed: the app seeds nothing on install.
            _update("Provisioning", f"[{now_datetime()}] Installing frappe_whatsapp…\n")
            r = _bench_run(f"--site {site_name} install-app frappe_whatsapp", timeout=600)
            if r.returncode != 0:
                raise RuntimeError(f"frappe_whatsapp install failed:\n{r.stderr}")
            _update("Provisioning", r.stdout + "\n")

        if install_lms:
            # No wizard guard needed. Payments is its required_apps dependency,
            # not a separate purchase, so it goes in first, unconditionally.
            _update("Provisioning", f"[{now_datetime()}] Installing payments…\n")
            r = _bench_run(f"--site {site_name} install-app payments", timeout=300)
            if r.returncode != 0:
                raise RuntimeError(f"payments install failed:\n{r.stderr}")
            _update("Provisioning", f"[{now_datetime()}] Installing lms…\n")
            r = _bench_run(f"--site {site_name} install-app lms", timeout=600)
            if r.returncode != 0:
                raise RuntimeError(f"lms install failed:\n{r.stderr}")
            _update("Provisioning", r.stdout + "\n")
            r = _bench_run(
                f"--site {site_name} execute alvoraa_portal.lms_defaults.apply_safe_defaults",
                timeout=120)
            _update("Provisioning",
                    f"[{now_datetime()}] LMS privacy defaults "
                    + ("applied.\n" if r.returncode == 0
                       else "could NOT be applied - check LMS Settings by hand.\n"))

        if install_helpdesk:
            # No wizard guard needed. Telephony is its required_apps dependency,
            # not a separate purchase, so it goes in first, unconditionally.
            _update("Provisioning", f"[{now_datetime()}] Installing telephony…\n")
            r = _bench_run(f"--site {site_name} install-app telephony", timeout=300)
            if r.returncode != 0:
                raise RuntimeError(f"telephony install failed:\n{r.stderr}")
            _update("Provisioning", f"[{now_datetime()}] Installing helpdesk…\n")
            r = _bench_run(f"--site {site_name} install-app helpdesk", timeout=600)
            if r.returncode != 0:
                raise RuntimeError(f"helpdesk install failed:\n{r.stderr}")
            _update("Provisioning", r.stdout + "\n")
            r = _bench_run(
                f"--site {site_name} execute alvoraa_portal.helpdesk_defaults.apply_safe_defaults",
                timeout=120)
            _update("Provisioning",
                    f"[{now_datetime()}] Helpdesk privacy defaults "
                    + ("applied.\n" if r.returncode == 0
                       else "could NOT be applied - check Helpdesk Settings by hand.\n"))

        if sync_access:
            _update("Provisioning", _sync_access(site_name))
        _bench_run(f"--site {site_name} clear-cache")
        _update("Done", f"[{now_datetime()}] ✅ Module installation complete.\n", finished=True)

    except Exception as exc:
        if sync_access:
            _update("Provisioning", _sync_access(site_name))
        _update("Failed", f"[{now_datetime()}] ❌ {exc}\n", finished=True)


# ══════════════════════════════════════════════════════════════════════════
# Private helpers
# ══════════════════════════════════════════════════════════════════════════

def _require_admin():
    """Guard every tenant-management endpoint.

    Two independent checks — BOTH must pass:

    1. The request must be served by the control-plane site. Tenant sites are
       ordinary Frappe sites whose own admins legitimately hold System Manager,
       so a role check alone would let any tenant's admin enumerate, suspend,
       reconfigure or read provisioning secrets for EVERY other tenant on the
       bench. The control plane is opted in explicitly via site_config.json:
           "alvoraa_control_plane": 1
       A tenant site never carries that flag, so this API does not exist there.
    2. The caller must hold System Manager on the control-plane site.
    """
    if not frappe.conf.get("alvoraa_control_plane"):
        frappe.throw(
            "Tenant management is not available on this site.",
            frappe.PermissionError,
        )
    if frappe.session.user == "Guest":
        frappe.throw("Not permitted.", frappe.PermissionError)
    if "System Manager" not in frappe.get_roles(frappe.session.user):
        frappe.throw("Tenant management requires System Manager role.", frappe.PermissionError)


@frappe.whitelist()
def is_control_plane():
    """Side-effect-free probe so the admin UI can hide itself on tenant sites."""
    return bool(frappe.conf.get("alvoraa_control_plane"))


def _require_db_root_password():
    """The MariaDB root password, or a clear error.

    Provisioning creates a new site, which means creating a database and a
    database user, which needs root. The value comes from the environment - set
    in deploy/envs/*.env and passed through by docker-compose.app.yml.

    It was previously `os.environ.get("DB_ROOT_PASSWORD", "123")`. The container
    did not have the variable, so every provisioning attempt tried to log in as
    root with the password "123" and failed deep inside `bench new-site`, with a
    MySQL traceback that said nothing about configuration.
    """
    pw = os.environ.get("DB_ROOT_PASSWORD")
    if not pw:
        frappe.throw(
            "DB_ROOT_PASSWORD is not set in this container, so a new site cannot "
            "be created. Add it to deploy/envs/&lt;env&gt;.env and recreate the backend."
        )
    return pw


def _as_list(value):
    """A site_config list, whether it was stored as a list or as JSON text.

    `set-config` without `-p` stores the JSON as a STRING, and older tenants
    still carry one. Returns None when nothing is recorded, which the console
    needs to tell apart from an empty selection.
    """
    if value is None:
        return None
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except Exception:
            return None
    return list(value) if isinstance(value, (list, tuple)) else None


def _as_flag(value):
    """Read a yes/no argument that may arrive as a bool, a number or a string.

    A JSON body gives a real `True`; a form post gives the string "1", "true"
    or "on". `cint("true")` is 0, which would silently turn a "remove the logo"
    click into "do nothing", so the strings are named here instead of guessed
    at. Anything unrecognised is NO - the safe answer for a destructive action.
    """
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def _validate_site_name(site_name):
    """Prevent path traversal."""
    if ".." in site_name or "/" in site_name or "\\" in site_name:
        frappe.throw("Invalid site name.")


def _all_site_names():
    try:
        return sorted([
            d for d in os.listdir(SITES_DIR)
            if os.path.isdir(f"{SITES_DIR}/{d}") and d not in _NOT_SITES
        ])
    except Exception:
        return []


def _read_site_config(site_name):
    path = f"{SITES_DIR}/{site_name}/site_config.json"
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return {}


def _read_jobs():
    try:
        with open(JOBS_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def _write_jobs(jobs):
    """Persist the job records, or fail loudly.

    This used to log and carry on. A write that fails silently is the same bug
    as a job that dies without reporting: provisioning looks fine and records
    nothing, so the console shows a status that was never updated. If this file
    cannot be written, that is worth stopping for.
    """
    try:
        with open(JOBS_FILE, "w") as f:
            json.dump(jobs, f, indent=2, default=str)
    except Exception as e:
        frappe.log_error(str(e), "Alvoraa: could not write jobs file")
        raise


_SITE_ARG = re.compile(r"--site\s+(\S+)")


def _log_tenant_access(cmd, site, ok, ms, detail=""):
    """Record that the control plane reached into a tenant.

    Under the DPDP Act the customer is the Data Fiduciary for their employees'
    data and we are the Processor. A processor has to be able to say who touched
    that data and when - and until this existed, nothing could. An operator
    could read any tenant's payroll and leave no trace.

    Written straight to the table. The doctype grants no create, write or delete
    to anyone, so a row cannot be edited or removed through the desk afterwards;
    a log the operator can quietly change answers nothing.

    Never raises. An audit gap is bad; a failed provision because the audit
    write failed is worse, and the failure is reported to the error log where
    somebody can see it.
    """
    try:
        if frappe.conf.get("alvoraa_control_plane") is None:
            return                     # only the control plane reaches into tenants
        doc = frappe.get_doc({
            "doctype": "Alvoraa Tenant Access Log",
            "accessed_at": now_datetime(),
            # The queuing user, not the worker: a background job runs as
            # Administrator, which would make every row say the same thing.
            "user": frappe.session.user if getattr(frappe, "session", None) else "system",
            "site": site or "(bench)",
            "action": _redact(cmd)[:140],
            "ok": 1 if ok else 0,
            "duration_ms": int(ms),
            "detail": _redact(detail)[:500] if detail else "",
        })
        doc.db_insert()
        frappe.db.commit()
    except Exception:
        try:
            frappe.log_error(title="tenant access log write failed",
                             message=frappe.get_traceback())
        except Exception:
            pass


def _bench_run(cmd, timeout=30, env=None):
    """Run a bench command.

    `env` exists so secrets can be handed to a subprocess WITHOUT putting them
    on the command line. Arguments are world-readable through `ps` and land in
    shell history; an environment block is readable only by the process owner.

    Every call is logged. This is the ONE door between the control plane and a
    tenant's data - all twenty call sites come through here - so logging it here
    means no future caller can reach a tenant without leaving a record.
    """
    import time

    started = time.time()
    result = None
    try:
        result = subprocess.run(
            f"bench {cmd}",
            shell=True,
            capture_output=True,
            text=True,
            cwd=BENCH_PATH,
            timeout=timeout,
            env=env,
        )
        return result
    finally:
        m = _SITE_ARG.search(cmd or "")
        _log_tenant_access(
            cmd,
            m.group(1) if m else None,
            ok=bool(result is not None and result.returncode == 0),
            ms=(time.time() - started) * 1000,
            # A timeout leaves result as None - still logged, still says it failed.
            detail=(result.stderr or "").splitlines()[0] if result and result.returncode != 0 and result.stderr else "",
        )


# ── Credential storage ─────────────────────────────────────────────────────
#
# Provisioning produces three logins the operator must be given once. Where
# those live matters, because until 2026-08-23 they lived in three bad places
# at the same time:
#
#   1. As background-job arguments, which RQ stores in Redis. Anyone who could
#      reach Redis could read every tenant's initial passwords.
#   2. In plain text in the jobs JSON file on disk.
#   3. On a command line - `bench ... --kwargs '{"hr_password": ...}'` - which
#      `ps` shows to every user on the box.
#
# They now live in Frappe's own encrypted store (the `__Auth` table, encrypted
# with the site's encryption_key), keyed on the job. That is the mechanism the
# framework already uses for every other secret it holds, so it inherits the
# same key management and the same backup and restore behaviour.
CRED_DOCTYPE = "Alvoraa Provision Job"

# The three logins a tenant is born with.
CRED_FIELDS = ("admin_password", "hr_password", "user_admin_password")


def _store_credentials(pjob_id, **passwords):
    """Encrypt and store the credentials for one provisioning job."""
    from frappe.utils.password import set_encrypted_password

    for field, pwd in passwords.items():
        if pwd:
            set_encrypted_password(CRED_DOCTYPE, pjob_id, pwd, field)
    frappe.db.commit()


def _read_credentials(pjob_id):
    """Decrypt the credentials for one job. Missing ones come back empty.

    Never raises: a job provisioned before this change, or one whose secrets
    have been cleared, must still be viewable.
    """
    from frappe.utils.password import get_decrypted_password

    out = {}
    for field in CRED_FIELDS:
        try:
            out[field] = get_decrypted_password(
                CRED_DOCTYPE, pjob_id, field, raise_exception=False) or ""
        except Exception:
            out[field] = ""
    return out


def _forget_credentials(pjob_id):
    """Drop every stored secret for a job. Used when provisioning fails.

    A failed run leaves no usable tenant, so its passwords are of no value to
    anyone except an attacker.
    """
    try:
        from frappe.utils.password import delete_all_passwords_for

        delete_all_passwords_for(CRED_DOCTYPE, pjob_id)
        frappe.db.commit()
    except Exception:
        frappe.log_error(title="tenant_api: could not clear job credentials",
                         message=frappe.get_traceback())


def _generate_password(length=18):
    # Alphanumeric only — avoids shell/SQL quoting issues when passed via env vars
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


@frappe.whitelist()
def feature_adoption():
    """Which features exist, and which tenants actually have each one.

    The answer to "we shipped something, now what". A new feature is off
    everywhere by design - see subscription.OPT_IN - so something has to say it
    is there and waiting, or it stays off for ever because nobody remembered.
    """
    _require_admin()
    from alvoraa_portal.subscription import feature_adoption as _adoption

    rows = _adoption(list_tenants())
    return {
        "features": rows,
        "waiting": [r for r in rows if r["waiting"]],
        "tenant_count": len(list_tenants()),
    }


@frappe.whitelist()
def get_tenant_detail(site_name):
    """Everything about one tenant, in one call.

    Health, usage, what they are on, what it costs, what has been invoiced, and
    which features are switched on - gathered here because it currently lives in
    six places and nobody holds all six in their head during a support call.

    Every part is optional and failures are reported rather than raised. A
    control plane that has not been through billing setup yet, or a tenant with
    no subscription, must still open: a page that refuses to load because one
    section is missing tells you nothing about the other five.
    """
    _require_admin()
    _validate_site_name(site_name)

    from alvoraa_portal.subscription import feature_spec, get_plan_catalogue

    tenant = next((t for t in list_tenants() if t["site_name"] == site_name), None)
    if not tenant:
        frappe.throw(f"Site '{site_name}' not found.")

    out = {"tenant": tenant, "problems": []}

    def section(name, fn):
        try:
            out[name] = fn()
        except Exception as exc:
            out[name] = None
            out["problems"].append(f"{name}: {exc}")

    from alvoraa_portal import estimate as est
    from alvoraa_portal import health, invoicing, subscriptions, usage

    section("health", lambda: _latest_health(site_name))
    section("subscription", lambda: subscriptions.get_subscription(site_name))
    section("usage", lambda: usage.get_usage(site_name, _last_period()))
    section("estimate", lambda: est.estimate(site_name, _last_period()))
    section("invoices", lambda: _tenant_invoices(site_name))

    # What they hold, against everything sellable - so a support call can answer
    # "can they have X" without opening another screen.
    recorded = tenant.get("modules")
    catalogue = get_plan_catalogue()["features"]
    out["features"] = [{
        "id": row["id"],
        "label": row["label"],
        "erpnext": row["erpnext"],
        "required": row["required"],
        "opt_in": row.get("opt_in", False),
        # A tenant with no recorded list falls back to the default set, which
        # never includes an opt-in feature.
        "on": (row["id"] in recorded) if recorded is not None
              else (row["required"] or not row.get("opt_in", False)),
        "explicit": recorded is not None,
    } for row in catalogue]
    return out


def _last_period():
    from frappe.utils import add_months, nowdate

    return add_months(nowdate(), -1)[:7]


def _latest_health(site_name):
    row = frappe.get_all(
        "Alvoraa Tenant Health", filters={"site_name": site_name},
        fields=["name", "on_date", "ok", "error", "errors_24h", "errors_7d",
                "distinct_kinds", "scheduler_enabled", "hours_since_job", "checked_at"],
        order_by="on_date desc", limit=1)
    if not row:
        return None
    row = row[0]
    row["top_errors"] = frappe.get_all(
        "Alvoraa Tenant Error", filters={"parent": row["name"]},
        fields=["title", "count", "last_seen"], order_by="count desc")
    return row


def _tenant_invoices(site_name):
    """Invoices raised for this tenant, newest first.

    Found through the usage records rather than by matching on customer: one
    ERPNext Customer can hold several sites, and showing another site's invoice
    on this page is the kind of mistake that gets repeated to a customer.
    """
    names = [n for n in frappe.get_all(
        "Alvoraa Usage Record", filters={"site_name": site_name},
        fields=["sales_invoice", "period"], order_by="period desc") if n.sales_invoice]
    out = []
    for row in names[:12]:
        inv = frappe.db.get_value(
            "Sales Invoice", row.sales_invoice,
            ["grand_total", "docstatus", "posting_date", "outstanding_amount"],
            as_dict=True)
        if not inv:
            continue
        out.append({
            "invoice": row.sales_invoice, "period": row.period,
            "amount": inv.grand_total, "posting_date": str(inv.posting_date),
            "outstanding": inv.outstanding_amount,
            "state": {0: "draft", 1: "sent", 2: "cancelled"}.get(inv.docstatus),
        })
    return out


def _create_subscription(site_name, alvoraa_plan, customer, modules, packs,
                         implementation_fee=0, billing_frequency="Monthly"):
    """Record what this tenant was sold, at the moment it was sold.

    Created eagerly, before provisioning finishes, and deliberately.

    If the site never comes up, a subscription pointing at nothing is visible on
    the billing screen as a problem to resolve - which is the right way round.
    The alternative is a failed provision leaving no record that anybody agreed
    to anything, and a customer who was sold something the system has forgotten.

    It cannot invoice by accident either: an invoice needs a usage count, and a
    site that does not exist never produces one.

    Returns None when no priced plan was chosen, so every existing caller - and
    the console until it is updated - behaves exactly as before.
    """
    if not alvoraa_plan:
        return None
    if not frappe.db.exists("Alvoraa Plan", alvoraa_plan):
        frappe.throw(f"No such plan: {alvoraa_plan}.")

    included = set(frappe.get_all("Alvoraa Plan Feature",
                                  filters={"parent": alvoraa_plan},
                                  pluck="feature_key"))
    # Anything ticked beyond what the fee covers is an add-on. Silently, because
    # the operator ticked features - they should not also have to know which side
    # of the platform fee each one falls.
    addons = []
    for key in sorted(set(modules or []) - included):
        price = frappe.db.get_value("Alvoraa Module Price", key,
                                    ["rate", "is_sellable"], as_dict=True)
        if price and price.is_sellable:
            addons.append({"feature_key": key, "agreed_rate": price.rate})

    if isinstance(packs, str):
        packs = frappe.parse_json(packs)

    doc = frappe.get_doc({
        "doctype": "Alvoraa Subscription",
        "site_name": site_name,
        # Trial, not Active: nothing has been provisioned yet, let alone used.
        "status": "Trial",
        "customer": customer or None,
        "plan": alvoraa_plan,
        "billing_frequency": billing_frequency or "Monthly",
        "implementation_fee": implementation_fee or 0,
        "started_on": nowdate(),
        "addons": addons,
        "packs": packs or [],
    })
    doc.insert(ignore_permissions=True)
    return {"name": doc.name, "plan": doc.plan, "addons": len(doc.addons),
            "packs": len(doc.packs)}


@frappe.whitelist()
def get_provisioning_plans(customer=None):
    """The priced plans a new tenant can be put on.

    Public plans always; a private one only when the customer it was built for is
    the customer being set up. That is what stops a one-off discount agreed with
    one client quietly becoming an option on every future deal.
    """
    _require_admin()
    if not frappe.db.exists("DocType", "Alvoraa Plan"):
        # Billing has not been set up on this control plane yet. The console
        # falls back to provisioning without a subscription rather than failing.
        return {"plans": [], "billing_ready": False}

    rows = frappe.get_all(
        "Alvoraa Plan", filters={"is_active": 1},
        order_by="sequence asc, band_from asc",
        fields=["name", "plan_name", "band_from", "band_to", "platform_fee",
                "annual_fee", "included_employees", "additional_pepm",
                "is_quote_only", "is_private", "built_for"])

    out = []
    for row in rows:
        if row.is_private and (not customer or row.built_for != customer):
            continue
        row["features"] = frappe.get_all(
            "Alvoraa Plan Feature", filters={"parent": row["name"]},
            pluck="feature_key")
        out.append(row)
    return {"plans": out, "billing_ready": True}


@frappe.whitelist()
def get_customers(search=None):
    """ERPNext customers, for choosing who a new tenant is billed to.

    Read-only and admin-only. Kept here rather than letting the console call
    frappe.client.get_list directly, so every method the page uses stays in one
    place and stays covered by the call-path test.
    """
    _require_admin()
    if not frappe.db.exists("DocType", "Customer"):
        return []
    filters = {}
    if search:
        filters["customer_name"] = ("like", f"%{search}%")
    return frappe.get_all("Customer", filters=filters, fields=["name", "customer_name"],
                          order_by="customer_name asc", limit=50)


def _plan_label(modules):
    """The bundle name for a set of ticked features, or "custom".

    Two things are stripped before comparing, and without them it can never
    match anything.

    `hrms` is a legacy marker that create_tenant prepends to every module list.
    It is not a feature and appears in no plan, so leaving it in made the set
    permanently one member too big - EVERY tenant ever provisioned came out
    "custom", including a full Enterprise selection. It had been that way long
    enough that nobody questioned the label.

    Opt-in features are stripped because they are extras switched on for one
    tenant, not part of any bundle. An Enterprise tenant that also has the
    late-coming rule switched on is still Enterprise.

    One function rather than the two copies that were here before - the copy in
    update_tenant had the same bug, which is what a second copy is for.

    Opt-in keys are stripped from BOTH sides. A plan bundle is defined by its
    non-opt-in members, and `PLANS` still lists the opt-in ones it entitles a
    tenant to - so comparing against the raw list made a full Enterprise tick
    come out "custom" again the moment a bundled feature became opt-in
    (slice 016 made `vendor` opt-in and this test caught it).
    """
    from alvoraa_portal.subscription import OPT_IN, PLANS

    opt_in = set(OPT_IN)
    mset = set(modules or []) - {"hrms"} - opt_in
    return next((p for p, feats in PLANS.items() if set(feats) - opt_in == mset), "custom")

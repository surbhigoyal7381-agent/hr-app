# ALV-724 — the slow link press: impact analysis and strategy

Status: **strategy proposed, not approved, no code written.**
Measured 19 Dec 2026 on `a182-bench` / `test_site` (this worktree's own stack, which
bind-mounts this branch's apps). Every number below is from a run recorded that day.

## 1. A correction first

The earlier record on this ticket, and my own memory note, said the cost was
`frappe.clear_cache()` at `erpnext/setup/doctype/employee/employee.py:174` *because the
call itself is slow*. **That is wrong.** The call is nearly free. What costs is its
effect: it empties the in-process cache in the middle of the press, so everything the
same request does afterwards rebuilds from the database.

Proven by profiling the real press (`cProfile`, one press):

| What | Calls | Cumulative |
|---|---|---|
| `link_the_employee` (the whole press) | 1 | 3.046 s |
| `Employee.on_update` | 1 | 2.288 s |
| ↳ `Employee.update_user` | 1 | 1.787 s |
| ↳ `Employee.update_user_permissions` | 1 | 0.472 s |
| `meta.get_meta` | 749 | 1.985 s |
| ↳ `Meta.__init__` (**built from the database, not cache**) | **65** | 1.757 s |
| `frappe.clear_cache` itself | — | did not register |

65 DocType metas rebuilt inside one button press is the whole story.

## 2. What the no-argument clear actually does

Read in `frappe/cache_manager.py:286-320` this session:

- deletes **every Redis key for the site** except those named in `persistent_cache_keys`
- deletes the shared `bench_cache_keys`
- `reset_metadata_version()`
- empties `frappe.local.cache`, `valid_columns`, `new_doc_templates`
- clears `frappe.utils.caching._SITE_CACHE` and the client cache
- resets `frappe.local.role_permissions`

It runs on **every save of every Employee**, on every tenant — not only this press.

## 3. The three candidates, measured

Three presses each, same site, same session:

| Variant | Runs (ms) | Median | vs baseline |
|---|---|---|---|
| Baseline, as shipped | 2286, 1651, 2210 | **2210 ms** | — |
| `frappe.clear_cache` made a no-op | 711, 780, 627 | **711 ms** | −68% |
| Clear **deferred to `frappe.db.after_commit`** | 937, 952, 929 | **937 ms** | **−58%** |

The deferred variant is the steadiest of the three (929–952 ms across three runs).

## 4. Why deferring is safe, and what proves it

`frappe.db.after_commit` is Frappe's own documented callback queue
(`frappe/database/database.py:130`, `frappe/utils/__init__.py:1104-1142`, whose docstring
names `frappe.db.after_commit` as the example). The cache is still cleared in full; it is
cleared **after** the transaction commits instead of in the middle of it.

Two facts that carry the safety argument, both read in source this session:

1. **The user's own cache is cleared regardless.** `User.on_update`
   (`frappe/core/doctype/user/user.py:325`) calls `frappe.clear_cache(user=self.name)`
   itself, and the tail of `clear_cache` resets `frappe.local.role_permissions` on every
   branch. So the new login's roles, user type and permissions are never left stale by
   deferring the *global* clear.
2. **Clearing after the commit is arguably more correct than before it.** A clear that
   runs before the commit can be repopulated by a concurrent request reading
   pre-commit data. Deferring closes that window rather than opening one.

`CallbackManager.add` does **not** deduplicate, so a bulk save would queue one clear per
employee. A request-scoped guard flag makes it exactly one.

## 5. Functional impact

- **Cross-modular.** The Employee DocType is touched by `alvoraa_portal`,
  `alvoraa_goals`, `hrms` and `erpnext`. Nothing in this repo overrides the Employee
  class today (`override_doctype_class` holds Attendance Request, Employee Checkin and
  Salary Slip only). Our own eight `on_update` handlers (`hooks.py:396-425`) run in the
  same request and today all pay the cold cache.
- **Persona.** HR Manager: every employee edit gets faster. CXO and Employee: no visible
  change. Nobody loses a screen or a field.
- **HRMS domain.** Payroll benefits most: a salary run that saves many employees today
  blasts the whole site cache once per employee.

## 6. Non-functional assessment

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **improves** | −58% on the press, measured; removes 65 Meta rebuilds; helps every Employee save on every tenant |
| Security | **neutral** | The user-level clear still runs in `User.on_update` (proven in source); `role_permissions` still reset |
| Reliability | **neutral** | On a rollback the clear never runs — correct, since nothing was written |
| Scalability | **improves** | A bulk save clears once instead of once per employee |
| Maintainability | **degrades slightly** | A method copied from upstream must be kept in step. Mitigated by a pin test, the pattern this repo already uses for its email overrides (there is a CI step named for it) |
| Data integrity | **improves** | Clearing after the commit closes the repopulate-with-stale-data window |
| Compliance / privacy | **neutral** | No personal data read, written, logged or exposed |

## 7. Honest limit of this fix

Local baseline 2.21 s → 0.94 s. **If the same proportion held on dev**, the dev press
would fall from its measured 7.9–9.1 s median to roughly 3.3–3.8 s — **still above her
2.5 s limit**. That proportion is *inferred, not measured*: dev is a loaded box sharing a
machine with production, and measuring its internals is a dev-stage action needing her
word. So this fix is a large, cheap, broad improvement, and on its own it probably does
not reach 2.5 s on that box.

## 8. Recommended strategy

1. Override the Employee class (`override_doctype_class`, the mechanism this repo already
   uses three times) with one method: `on_update`, identical to upstream except the
   blanket clear is queued on `frappe.db.after_commit`, once per request.
2. Add a **pin test** that fails if upstream's `Employee.on_update` changes shape, so the
   copy cannot drift silently.
3. Add a test that proves the clear still happens, and happens once, after the commit.
4. Re-measure on dev **after** it is deployed there, then decide whether the remaining
   gap needs the background-job route or the infrastructure route.

**Not recommended now:** moving the press to a background job. It changes what HR sees at
the moment of pressing — the confirmation with its counts — and the prototype she agreed
shows that synchronously. That is a design change needing her yes, not a performance fix.

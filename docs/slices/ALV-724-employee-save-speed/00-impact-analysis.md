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

---

# As built — 19 Dec 2026

Approved by Surbhi ("go ahead with the deferred clear") and built. **On the branch, not
pushed.** Commit `ce5b2f21`.

## What changed

| File | What |
|---|---|
| `alvoraa_portal/overrides/employee.py` | New. `AlvoraEmployee.on_update`, upstream's body with the blanket clear queued for after the commit, once per request |
| `alvoraa_portal/hooks.py` | One `override_doctype_class` entry |
| `alvoraa_portal/tests/test_employee_save_speed_724.py` | New. 7 tests |

## Measured with the fix live

Three presses each, same session, baseline produced by patching `AlvoraEmployee.on_update`
back to upstream's body:

| Variant | Runs (ms) | Median |
|---|---|---|
| Upstream behaviour (clear inline) | 2544, 1765, 1674 | **1765 ms** |
| ALV-724 fix live | 955, 788, 1019 | **955 ms** |

−46% here, −58% in the isolated experiment of section 3. Said plainly: **the press roughly
halves.** It is still **not** proven to reach the 2.5 s limit on dev — see section 7.

### A measurement that was wrong, and how it was caught

The first timing run showed **no gain at all** (862–1011 ms against 793–993 ms). The code
was fine; the measurement was not. The baseline arm patched `Employee.on_update`, but the
doctype loads `AlvoraEmployee`, whose own method overrides the parent's — so both arms ran
the fix. The giveaway was that the two arms matched to within noise. Patching
`AlvoraEmployee` instead gave the numbers above. **Anything that patches a method on an
overridden DocType must patch the override class, not the upstream parent.**

## Tests

7 tests, all passing, and **each one was broken and watched to fail for its own reason**
before being restored:

| Break | What failed |
|---|---|
| Clear put back inline | 5 tests |
| Once-per-request guard removed | the bulk-save test only |
| Rollback reset removed | the rollback test only |
| The `hooks.py` entry deleted | 5 tests, including "the doctype really uses our class" |
| The recorded upstream shape altered | the pin test only |

## Regression runs, all OK

| Module | Tests |
|---|---|
| `test_employee_save_speed_724` | 7 |
| `test_joiner_handover_182` | 70 |
| `test_manager_scope` | 17 |
| `test_own_record_permission_alv249` | 33 (two groups: 32 + 1) |
| `test_leaver_report_089` | 47 |
| `test_my_photo_078` | 35 |
| `test_people_settings_078` | 22 |
| `test_field_app_step1_013` | 28 (two groups: 15 + 13) |

A first pass of this table under-reported two of them, because the reporting script read
the **last** "Ran N tests" line and these suites run in more than one group. Counting every
group is what the numbers above do.

All six static checks pass. `ruff` reports no finding on the two new files or on
`hooks.py`.

## Measured on dev, 19 Dec 2026

Dev deploy of `c347a0a7` finished (run `50453884593`). The dev container was read first
and it does carry the fix: `hooks.py` line 1250 maps `Employee` to
`alvoraa_portal.overrides.employee.AlvoraEmployee`, and `overrides/employee.py` is there.
Everything below was measured on **`ppj.dev.alvoraa.co`**, in `env/bin/python`, by
swapping `AlvoraEmployee.on_update` between our method and the upstream one in the same
process — the only A/B that works on an overridden DocType.

**The press, from the same warm cache both ways, three each:**

| | press, ms | median | metas rebuilt inside the press |
|---|---|---|---|
| With the fix | 2289 · 2333 · 1785 | **2289** | 2 · 2 · 3 |
| Upstream behaviour | 4712 · 4170 · 4382 | **4382** | 55 · 50 · 49 |

A 48% cut, and the rebuild count inside the press falls from about 51 to about 2 — which
is the mechanism, seen directly rather than inferred.

**The Employee save on its own**, six interleaved saves of one existing dev employee:
with the fix 2057 · 691 · 507 (median **691**); upstream 3350 · 3317 · 2927 (median
**3317**). The save alone was over the 2.5 s limit before the fix.

**2289 ms is under the 2.5 s limit, but only just**, and these are in-process numbers with
no HTTP, sign-in or JSON cost on top, so the figure a browser would show is higher. Call
it *at* the limit, not comfortably inside it.

### Three earlier dev runs were wrong, and the flaw favoured upstream

The first three attempts gave the fix anything from 1540 ms to 4706 ms against upstream
4297–5513 ms, which is no result at all. The cause was in the measurement, not the code:
**each fixture build saves an Employee and commits**, so in the fixed arm the deferred
clear fired *during the fixture*, leaving the timed press to start on an empty cache —
while in the upstream arm the fixture's own save cleared and rebuilt inline, handing the
timed press a warm one. Every press run was therefore biased against the fix. Warming
after the fixture rather than before it is the whole correction, and the table above is
the run that does it.

One true thing that came out of the broken runs: when a press *does* start on an empty
cache it costs about 4.2 s with the fix too, close to upstream. So the fix does not
remove the rebuild, it moves it off the press. A 10-meta probe timed straight after a
press cost 329 ms with the fix against 570 ms upstream, so nothing large is being dumped
on the next request — a handful of ordinary requests warm it back.

### What was created on dev, and that it is gone

Thirty-two made-up joiners (an Employee, a Website User at `@example.invalid`, and a
submission each) were created and deleted, with their photo-access-log rows, user
permissions and sessions. A sweep afterwards for all four tags, for any
`@example.invalid` user and for any employee linked to one, returned empty every time.
No site setting was touched: rather than turn `allow_login_using_user_name` on, the
script dropped only the `switch_off` reason from `joiner_login.why_not` in process. One
existing demo employee (`HR-EMP-00011`) had its `modified` stamp bumped seven times by
the save-only run.

## Still not done

- **Not measured through a browser.** The numbers above are in-process. What HR actually
  waits for includes HTTP and sign-in cost on top.
- Full CI has not run. Six shards cover the apps this touches; the local runs above are a
  subset chosen for the Employee `on_update` handlers.

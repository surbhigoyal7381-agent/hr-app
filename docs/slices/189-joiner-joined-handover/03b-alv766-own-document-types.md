# ALV-766 — the joiner hand-over gets its own three document types

Surbhi's instruction, 22 December 2026: "keep joiner files in their own separate types."
Names approved by her the same day.

## Why

Slice 189 asks for its three document types **by name**, hardcoded site-wide. DTC already
had its own `CV` and `Offer letter`, created 25 October 2026 under category *Company
Issued*, holding **519** and **620** real files. So on DTC the joiner hand-over and DTC's
own filing system collided on the same two names, and new joiner files would have been
filed alongside DTC's existing ones.

`make_the_hr_only_types` did the right thing — it never overwrites a type that already
exists — which is why DTC's two stayed `hr_only=0` and were reported as a clash.

## The deletion hazard this also removes

`employee_document_retention._types()` selects a type when all three are true: the name is
one of `CLOCKS`, `hr_only=1`, and `keep_months > 0`. `_due_rows` then selects **every**
`Employee Document` row of that type — it does not restrict to joiner-created files.

While DTC's `CV` and `Offer letter` carried the joiner names, a System Manager typing a
number of months would have put DTC's own 1,139 files in scope for the nightly deletion.
Marking them `hr_only=1` (ALV-763) removed the only structural barrier. Giving the joiner
feature its own names takes DTC's files out of `CLOCKS` for good, which is a stronger
guarantee than a check box.

## The change

| Was | Now |
|---|---|
| `CV` | `Joiner CV` |
| `Offer letter` | `Joiner offer letter` |
| `Other interview documents` | `Joiner interview documents` |

One set of names for every tenant. No per-tenant naming scheme and no mapping table —
`CLAUDE.md` §4.

### Product code

| File | Line | What |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/joiner_public.py` | 252 | `HR_FILE_TYPES` |
| `alvoraa_portal/alvoraa_portal/joiner_joined.py` | 69, 70 | `REQUIRED_HR_FILES`, `PERSON_MAY_SEE` |
| `alvoraa_portal/alvoraa_portal/joiner_joined.py` | 114, 146 | two docstrings |
| `alvoraa_portal/alvoraa_portal/employee_document_retention.py` | 11, 43-44 | module docstring and `CLOCKS` |
| `alvoraa_portal/alvoraa_portal/public/js/alvoraa_joiner_submission.js` | 635 | `HR_FILE_TYPES` |
| `alvoraa_portal/alvoraa_portal/hooks.py` | 1088, 1221 | two comments |
| `hrms/.../employee_document_type/employee_document_type.json` | 134 | the `counted_from` field description |

`joiner_joined.HR_FILE_TYPES` is an alias of `joiner_public.HR_FILE_TYPES`, so it follows
without an edit.

### Tests

The three names were renamed in `fixtures_189.py`, `test_joiner_joined_189.py`,
`test_joiner_joined_189_proof.py` and `test_employee_document_retention_189.py`.

`alvoraa_portal/tests/portal_faces_078_test.js` lines 365 and 367 keep `"Offer letter"`:
that is slice 078 mock data for the tick-list dialog, nothing to do with the joiner types,
and after this change it is simply an arbitrary type name. Left alone on purpose.

## What is NOT changed, and why

**The three old types are not deleted.** On the six sites where slice 189 already created
`CV`, `Offer letter` and `Other interview documents`, all three hold **0 files** (read on
the live sites, 22 Dec). After this change they are unused: `hr_only=1` keeps them out of
the tick-list picker, they are on nobody's own list because they have no files, and they
are no longer in `CLOCKS` so the nightly deletion cannot reach them. They are inert, so no
clean-up patch is written. Deleting them is a separate decision for Surbhi.

**DTC's own `CV` and `Offer letter` are untouched by this change.** They keep their 519 and
620 files and their *Company Issued* category. Their `hr_only` / `person_may_see` flags are
a live-config question, tracked on ALV-763, not something this code change sets.

## Non-functional assessment

| Dimension | Verdict |
|---|---|
| Performance | **Neutral** — same number of queries, same shapes; only the string values differ |
| Security | **Improves** — a tenant's own files named `CV` or `Offer letter` can no longer be reached by the joiner upload path (`_hr_type_is_safe`) nor by the retention deletion |
| Reliability | **Improves** — removes a name collision that depends on what a tenant happened to create first |
| Scalability | **Neutral** |
| Maintainability | **Neutral to better** — the names now say which feature owns them |
| Data integrity | **Improves** — this is the point: a tenant's own 1,139 files leave the deletion machinery |
| Compliance / privacy | **Neutral** — counsel C8a is preserved: the person sees their own joiner CV and offer letter, never the interview documents |

## Migration

No patch and no data migration. `make_the_hr_only_types` runs in both `after_migrate` and
`after_install` (`hooks.py:1088, 1221`), so every existing tenant gets the three new types
on the next release and a fresh tenant gets them at install. It is safe to run twice and
never overwrites a type that already exists.

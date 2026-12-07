# ALV-606: read-only words must not look like boxes you can type in

**Asked by:** Surbhi, 7 Dec 2026. **Tier 3** (look only, no rule or permission changes). Design only, no code changed.
**What I read:** `portal.js` and `panels.css` on `origin/dev` (SHA `0d420080`, fetched today) with `git show`. I did not run the page, so every "today" line is **proven by reading code**, not by seeing a screen. Local copy and logins: not used.

## 1. The cause (proven)
`panels.css` has **no style at all for a read-only box** (no `[readonly]` or `:read-only` rule in `panels.css` or the `ess` templates). The code adds `readonly` to the box, and the box keeps the same white fill, border and rounded corners as one you can type in. That is the whole problem.

## 2. Inventory: 19 read-only places in the code (21 hits, 2 are dead)
"Decided by" is the test in the code. `editable` = status is Not Started or Employee Review and the viewer is the employee (`portal.js` ~24546). On the two manager pages it is "status is Manager Review" only.

| # | Page | Field | Element | Attribute | Decided by | Who sees it read-only |
|---|---|---|---|---|---|---|
| 1 | Past Objectives (hierarchical) | Reflection | textarea | readonly (24925) | `editable` | Manager, HR, employee after submit |
| 2-3 | Past Objectives (hierarchical KPI row) | KPI comment, Self-rating | textarea, number | readonly (24994, 25000) | `editable` | same |
| 4-5 | Past Objectives (list view, KPIs inside objectives) | Self-rating, comment | number, textarea | readonly (25051, 25053) | `editable` | same |
| 6-7 | Past Objectives (list view, standalone KPIs) | Self-rating, comment | number, textarea | readonly (25076, 25078) | `editable` | same |
| 8-10 | Past Objectives, each item | Manager comment, Manager rating, Potential | textarea, 2 number | readonly (25674, 25679, 25684) | `riCanRateAsManager()`: manager and Manager Review only | **HR always**, manager outside Manager Review. Employee: not drawn |
| 11 | Past Development | 4 boxes (one code line) | textarea | readonly (25140) | `editable` | Manager, HR, employee after submit |
| 12 | Future Development | 2 boxes | textarea | readonly (25802) | `editable` | same |
| 13 | Future Objectives | Carry-forward tick | checkbox | **disabled** (25162) | `editable` | same. Its note already shows as plain text (Keep) |
| 14-15 | Manager Feedback | Feedback for employee, Internal notes | textarea | readonly (25928, 25932) | status is Manager Review | Manager after submitting |
| 16-17 | Manager Feedback | Reviewer search box, "+ Add to List" | text input, button | readonly (25940), **disabled** (25950) | same | same |
| 18 | Any other configured page | Response | textarea | readonly (26602) | `editable` | same as row 1 |
| 19 | Summary & Submit | Overall comment | textarea | readonly (26632) | `editable` | Employee after submit |
| dead | `prKpiRow` | comment, rating | textarea, number | readonly (25114, 25119) | none calls it (grep of `portal.js`) | nobody |

**Proven: no select box is ever disabled.** The Overall and Potential pickers are only drawn in Manager Review (`prRenderManagerSubmitPage`). **Not checked:** the 097b "Role and KRAs" page is not on `origin/dev`, so it is not counted. Build it as plain text from the start.
**One thing that looks like a bug:** on Manager Feedback, `editable` is "status is Manager Review" with no check of who is looking. **Inferred:** an HR viewer in Manager Review would see live boxes the server then refuses. Ask the engineer to check. It is the same problem the other way round.

## 3. Already right (Keep)
HR "Finalize Review" and the employee's "Manager's Review" already show feedback as plain text (`white-space:pre-wrap`). "Feedback for Reporting Manager" shows the employee's comment on a grey panel, with "No overall comments submitted by the employee." when empty. Carry-forward notes do the same. **The fix is to use this existing pattern everywhere.**

## 4. The display
**Rung:** customisation. One small helper that draws text, and about five lines of CSS. No new component. Rungs below rejected: no existing style can turn a box into text.
- **Words** (reflection, comments, feedback, notes, development boxes): drop the box. Draw the text in the same label, same size and colour as the text on the page (`--fs-base`, `--text`), with `white-space:pre-wrap` so line breaks stay, escaped with `gpEsc` as now. No border, no white fill. Long text wraps. Keep the label above it.
- **Empty:** "Not written yet" in `--text3`, italic, as the code already does ("No overall comments submitted"). Never a blank gap.
- **Ratings** (self-rating, manager rating, potential): plain "4.5 out of 5". Empty: "Not rated". Never 0, never a blank. The small-caps label ("SELF-RATING") stays above it.
- **Tick** (carry forward): the words "Carried forward" or "Not carried forward". A tick icon may sit beside the words. The words carry the meaning.
- **Buttons and search that do nothing** (rows 16 and 17): do not draw them. The code already hides what would be refused, for example Add/Remove (`riCanRemove`).
- **Telling it apart from what you can edit** on the same page: a box with a border means "type here". Plain text without a border means "read only". On a manager's page the employee's self-rating and comment become text, and the manager's own rating and comment stay boxes, so the boxes are the only things that look like work. The page's grey sub-line already says why ("This is the review's own copy…").
- **Screen readers:** text is read in order after its label. A `<label for=…>` whose box is gone becomes a plain label (a label that points at nothing is wrong). Contrast: use `--text` on the page background, the same colours as today's text. **Not measured:** `--text3` against the AA floor in `nfr-budget.md` §7. Measure the empty-state words before release.
- **Phones:** text wraps at 390 px; nothing is a tap target, so the 44 px rule does not apply.
- **Autosave (ALV-603):** read-only pages have no boxes to read, so they must not be asked for values. The engineer checks `prCollectPageData`, `prManagerWords` and `riSaveItemRating` still cope when the box is missing.

## 5. Persona check
**Manager and HR:** they see the employee's words as text, no false invitation to type. **Employee:** after submit, their own words show as text. **CXO:** no change. **One-way rule:** nothing hidden or shown to anyone new. Who sees what does not change.

## 6. Does it need her yes? Yes.
The agreed v3/v4 design draws these as boxes: "v3 shows the boxes read-only outside Manager Review" (`01b`, line 299). Her ALV-606 message is the request, but it changes drawn screens, so I need her yes before the engineer starts. Add to the review prototype only if she wants to see it first. I did not draw a prototype: the pattern already exists on three pages.

## 7. Decisions for Surbhi
1. Plain text with no border everywhere a person cannot change a field? **Recommended: yes.**
2. Empty words "Not written yet" and "Not rated"? **Recommended: yes.**
3. Hide the dead "+ Add to List" and reviewer search once the manager has submitted, instead of showing them disabled? **Recommended: yes.**
4. The HR-in-Manager-Review check (row 14-15): ask the engineer to confirm first. **Not hers to decide until checked.**

**Not in this slice:** a "locked" icon, a "last edited" line, a read-only badge on every field.
**Subtract pass:** I dropped a before/after prototype, a new CSS component, a lock icon and a "read only" tag on each field. Kept: one helper and one empty-state wording.

## Her decision (7 Dec 2026)

"Yes to all three": (1) plain text with no border wherever a field is not editable; (2) empty states "Not written yet" and "Not rated"; (3) hide Add to List and the reviewer search after submit. This supersedes the agreed design's read-only boxes (01b line 299). Build after ALV-603 lands (same code).

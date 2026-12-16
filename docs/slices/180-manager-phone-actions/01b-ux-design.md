# 180 - UX design: Whole team becomes the work page; grooming moves into the person's card

Date: 15 Dec 2026 · Mode: design · Risk tier: 2 (new card on an existing screen; Tier 1 only if the server rules for a mark change) · Status: **draft for Surbhi's decision**
Prototype v1 (clickable, made-up names only): `/Users/mac/hrlocal-data/prototypes/180-manager-phone-actions/prototype-v1.html`, same file in `docs/slices/180-manager-phone-actions/prototype-v1/index.html`. **Not published: I have no Artifact tool in this run. The lead session publishes it.**

**Label key used below:** *proven* = I read the code or measured it · *inferred* = my reading, not run · *not checked* = I did not look.

## v3 changes (15 Dec 2026): the four states the spec found undrawn

Prototype v3: `prototype-v3/index.html` (same file in `/Users/mac/hrlocal-data/prototypes/180-manager-phone-actions/prototype-v3.html`). Everything else is as v2. **The folded filters are not drawn**: Surbhi decided folding is a later slice (⚠ 7). New review control: **Signed in as** (Branch head, or HR Manager with a capped list). Card list gains six states.

| Spec item | What v3 draws | Exact words |
|---|---|---|
| **OQ-12** no match, HR's capped list | Team View for HR reads "Showing the first 50 of 480 people". A line under the box is always there: **"This box searches the 50 people shown, not all 480."** (the box points at it with `aria-describedby`). No match gives: **"No one among the 50 people shown has that name. This box searches only those 50, not all 480."** | The always-visible line stops the false "nobody" before it is typed. A manager's list (not capped) keeps "Nobody in your team has that name. Check the spelling, or clear the box." The numbers come from the server's own `team_total` and the shown count; they are never typed into the string. I added no pointer such as "use Attendance", because I did not check that HR can find an out-of-scope person there. |
| **OQ-13** focus after Undo | Focus goes to the **Mark grooming red** button that reappears. The status line says **"Grooming red removed. Rohit has been told."** (no login: **"…Rohit has no login, so tell them it was removed."**, and the card returns to the no-login state, so the told-in-person tick still applies). Walked by script: focus on the Mark button in both cases. | Why the button: the focus is on the thing the manager can do next, and it is where Undo was. Build note: render the status line once and change its text; a line created at the same moment as the redraw may not be announced. [not checked with a screen reader] |
| **OQ-14 / AC-22** other refusals | Three card states, a quiet grey line, **no button**, the server's own sentence (like Contract staff, not amber): leave all day, **"Rohit was on leave all day, so there is nothing to mark."** · grade not set, **"Rohit's grade is not set, so a grooming red cannot be priced. Ask HR to set it."** · slip closed, **"Rohit's pay slip for December is submitted, so grooming reds for December are closed. They cannot be added or removed now."** | These are the manager variants from `grooming.py` (no leave type, no "set the grade on the employee record"). The card must print what the server sends and not retype it. |
| **AC-66** HR who is also the direct manager | Three states: can mark, at the limit, review pending. Same card as a branch head. **Not drawn for her:** any rupee figure, "Record the review", the HR lines of `gmReview`, "Remove this mark", "Keep it". Checked by script: no "Record the review" text and no ₹ or "Rs." anywhere in the card; the only button at the limit is "Raise it with HR". | One oddity to name: the manager wording at review says "HR will talk to Rohit about it. You do not need to do anything." She *is* HR. The spec says manager wording only (EC-9, an assumption). ⚠ DECISION 11: keep the manager sentence for her (my default, nothing hidden she could not read in the month), or give her a one-line "You are also HR: record the review from Rohit's month." Owner: Surbhi. |

**Also found and fixed in the prototype:** the "no match" message sat inside the tile grid, so it was squeezed into one 110 px cell and read a word per line. This was true of the manager's no-match in v1 and v2 as well. In the build the message must span the whole row (`.team-grid > .empty-state{grid-column:1/-1}`) or sit outside the grid.
**HR and the card:** an HR Manager opening a tile that is **not** her own direct report sees no grooming card (no greyed box); her own reports show the card (01c: the card is for direct reports only). In the prototype the first six tiles stand for her own reports.

**Overflow scan re-run (same test as v2: past its own box, plus clipped text), 112 views** (v2's 76 plus HR's capped Team View with and without a no-match, the manager no-match, and the six new card states), at 360, 390, 195 (200% text) and 1280. **Result: 0 of 112 views with a spill or clipped text**, page `scrollWidth` equals `clientWidth` in all. Unchanged from v2: counts at 185-279 px, first day to fix at **588 px** at 50, 80 and 100 reports, card top 373 px, Mark button 458 px, search match at 375 px, no element under 44 px at 360. Scan file: `/Users/mac/hrlocal-data/prototypes/180-manager-phone-actions/overflow-scan-v3.json`. Not done: a screen-reader pass, a real phone, the sheets' tap targets.

## v2 changes (15 Dec 2026): the "Check-in history" button spilling out of its tile

**Surbhi's words on v1:** "check-in history button going overflowing". Prototype v2: `prototype-v2/index.html` (same file in `/Users/mac/hrlocal-data/prototypes/180-manager-phone-actions/prototype-v2.html`). Everything else is as v1; her other decisions are still open.

**Two corrections to v1 first.** (1) My v1 text said no element on a phone was under 44 px. In the v1 file the 24 px laptop rule for day-name buttons sat *after* the 44 px phone rule and won, so 50 day-name buttons were 24 px on a phone. Fixed in v2 (order swapped); v2 measures clean. (2) v1 said the person card had no sideways overflow at 200% text. It did, and 360 and 390 too; see below. My v1 check measured only the page edge, not a box inside a card.

**Cause (proven, from the real CSS and markup, measured in the prototype):**
- The Team View tile is a grid cell: `minmax(110px, 1fr)` on a phone (`panels.css:978`), about 137 px wide at 360, with 14 px side padding, leaving about 108 px inside.
- The button is `.btn.btn-outline.btn-sm`. `.btn` is `white-space:nowrap` (`panels.css:230`). On a phone `frame.css` gives every `.btn` 18 px side padding, which beats the 13 px of `.btn-sm`. "Check-in history" cannot wrap, so it is about 130 px wide and runs out of a 108 px box.
- Measured spill (v1): 21 px at 360, 6 px at 390, 37 px at 200% text. Desktop (1280): none; the tiles are wider.

**Fix, one shared rule (what the build uses):** `@media(max-width:768px){.btn{white-space:normal;max-width:100%;justify-content:center;text-align:center}}`. A button wraps to two lines and never exceeds its box; one-line buttons look the same. It also cured the "Try again" button at 200% text. Risk: it touches every `.btn` on a phone. It only changes a button that would otherwise run out of its box. The build engineer should look at the portal's widest buttons once.

**Other spills found by scanning every tile, every card state, both sheets, Whole team (Held on and off) at 360, 390, 195 (200% text) and 1280: 76 views.** Test: any element wider than its tile, card or screen (`getBoundingClientRect`), plus any element whose `scrollWidth` exceeds its `clientWidth` (this finds clipped text, which a page-width check misses).

| Where | Size | Cause (proven) | Fix in v2 |
|---|---|---|---|
| Person card, strip Present / Absent / On Leave / Avg hours | clipped 14 px at 360, 7 at 390, up to 63 at 195 ("AVG HOURS/D") | `panels.css:393` says two per row on a phone, but `.sc-stat{flex:1}` at line 1795 comes later and wins, so the rule never ran | `.sc-stat-row{flex-wrap:wrap}` and `.sc-stat-row .sc-stat{flex:1 1 calc(50% - 1px)}` at 640 px; label `overflow-wrap:anywhere`; value 18 px at 260 px and under |
| Whole team pager (Showing, Previous, Next) | "Next" 45 px past the screen at 195 | `.tr-pager` is a flex row with no wrap | `.tr-pager{flex-wrap:wrap}` |
| Team View tab row ("Manager Notes") | 39 px past the screen at 195 | `.team-view-tabs` no wrap | `.team-view-tabs{flex-wrap:wrap}` |
| Grooming card text and the review blocks | clipped up to 32 px at 195 (long words) | none set | `.gm-card,.gm-flag{overflow-wrap:anywhere}` |
| "Try again" in the card's failed state | 26 px at 195 | same `.btn` nowrap | the shared `.btn` rule above |

**Measured result (prototype v2, same scan):** v1 = 53 of 76 views with a spill or clipped text. **v2 = 0 of 76**, at 360, 390, 195 and 1280. Page `scrollWidth` equals `clientWidth` in all of them. Side effects: the card's strip becomes 2 x 2 on a phone, so the grooming card top moves from 316 to **373 px** and the Mark button from 401 to **458 px** (still inside the first 800 px). Whole team is unchanged: counts at 185-279 px, first day to fix at **588 px** at 50, 80 and 100 reports. No element under 44 px at 360 on Whole team, Team View and the card. Not measured: the sheets' tap targets, real names, a real phone. The scan file is `/Users/mac/hrlocal-data/prototypes/180-manager-phone-actions/overflow-scan-v1-v2.json`.

**Not fixed (existing, outside this slice):** the bottom bar runs past 195 px at 200% text (excluded from the scan); 11 px text on a laptop; grey-on-grey 4.38:1 in the group header. The fixes above are CSS only; the PM may want them as one small "phone overflow" change for every page, since `.btn` and `.sc-stat` are used elsewhere. Not checked: other pages that use `.btn` or `.sc-stat`.

## 0. What changed since the brief (bad news first)

1. **Surbhi changed the grooming plan twice on 15 Dec.** First: "i din't like the idea the way grooming red is shown here. it should be shown somewhere like may be in the team's view". Then: "when Individual team member card is open". So **grooming leaves Attendance > Whole team completely, not even as one line**. This replaces Q2 option (b) in the brief. There is no search sheet any more.
2. **Team View is a worse place to reach than Whole team, on a phone.** It is not on the bottom bar (menu, then Team View), it shows people as tiles two to a row, and it has no search. At 80 reports the middle person's tile sits **5,536 px** down. Putting grooming inside the card would have moved the 66-button wall into a 5,500 px hunt. So this design adds one small thing Surbhi did not ask for: **"Find a person" on Team View** (⚠ DECISION 1). Without it I would not call the card route phone-ready.
3. **The card's own call carries no grooming data.** `get_employee_scorecard` (`hr_api.py:1199`) has no mention of grooming (proven: `git grep -c grooming` on `hr_api.py` at `origin/dev` 11035b63e finds none). The data is available from **two calls that already exist**, so no new endpoint (section 6).
4. **The brief's chip line "Held · Absent · No clock-out" never appears together in the code.** Where the Held rule is on, the "No clock-out" chip is hidden (`trChips`, proven by reading). The prototype has a switch for both cases.
5. **I did not open the live portal, and touched no bench.** Everything is the code at `origin/dev` 11035b63e (fetched 15 Dec, same commit the scan read) and a static render of the real CSS. Real names, real shift text and the Hindi view will change heights a little. [inferred]

## 1. Frame

**Who, when, where:** Sanjay, a branch head with 80 reports, on a phone between customers. Two jobs: (a) see what needs him today and fix a day for a report; (b) now and then, mark or raise one person's grooming.
**In scope:** Branch head. **Left out on purpose:** area manager, HR screens (HR still marks from a person's month; unchanged), the employee's own screens (unchanged).

| Persona | What changes |
|---|---|
| **Branch head** | Whole team opens on counts and the first day to fix. Grooming is found by opening a person. |
| **CXO** | Nothing. |
| **HR Manager** | Nothing on screen. HR is still told by bell at the limit (proven: `notify_flag` sends to HR users). |
| **Employee** (one-way rule) | Nothing is hidden from them. A mark still tells them at once, with the manager's name and the reason. The server path is unchanged. [proven: server calls are reused] |

## 2. Evidence and where it is stored

- Code read at `origin/dev` 11035b63e: `portal.js` (`trChips`, `trBar`, `trDay`, `trOpen`, `gmToday`, `gmCard`, `gmRow`, `gmPaintSheet`, `gmReview`, `renderTeamData`, `openEmpScorecard`, `renderScorecard`), `panels.css`, `frame.css`, `design_system.html`, `policies.html`, `team.html`, `appraisals.html`, `grooming.py`, `attendance_correction.py`, `hr_api.py`.
- Surfaces searched for "can a manager mark grooming anywhere else": Whole team Today card (`gmToday`), a person's month (`gmBox`, HR only can mark; a manager can only undo), the sheet. Not searched: the Desk.
- Login and tenant: **none. No tenant was opened.** Names are made up. Pictures and numbers: prototype render; files in `/Users/mac/hrlocal-data/prototypes/180-manager-phone-actions/` (`measurements-v1.json`). Scan pictures: `/Users/mac/hrlocal-data/ux-review/2026-12-15/`.
- **Parity note:** where this document says "the real page", it means the code. The prototype copies the real CSS rules by script (frame.css and panels.css verbatim, phone rules native in a 360 px frame, no hand copy). The page **markup** is hand-written to mirror the real render functions, because the real functions need the whole portal. Proposed CSS changes are in one marked block, listed in section 9.

## 3. Findings

| ID | Impact | Kind | Size | Level | Evidence |
|---|---|---|---|---|---|
| WT1 | High | Fix | S | P2 | Whole team today: first day needing a look at 9,905 px (80 reports) in my harness; the scan measured 9,676. Cause: the grooming card is first. |
| WT2 | Medium | Fix | S | P2 (brief: needed before ship) | Day-name buttons (`.tr-open`) are 19-20 px tall; 50 of them on one page. Phone floor is 44 px. |
| WT3 | Low | Keep | - | - | Real chip code hides "No clock-out" when the Held rule is on. |
| WT4 | Low | Fix | S | P3 | `.nav-badge` is red for any count (third sighting). Neutral in the prototype. |
| TV1 | High | New | S | **P2** | Team View: behind the menu on a phone; two tiles per row, 224 px each; no search. Person 40 of 80 at 5,536 px; person 50 of 100 at 6,717 px. |
| TV2 | Low | Fix | S | P3 | The "Check-in history" button runs outside its tile at 360 px (seen in my render of the real markup). Not new. |
| TV3 | Low | Improve | S | P3 | Four summary tiles stack to about 100 px each, so the first tile is at 809 px with no search (375 px with a search). |
| SC1 | Low | Fix | S | P3 | Card's Back button is 39 px tall on a phone. |
| SC2 | Medium | New | M | - | The card has no grooming place. Designed here. |
| GM1 | Low | Fix | S | P3 | `grooming.today` returns not-clocked-in people as **names only** (`not_in`), no id. |
| A1 | Low | Fix | S | P3 | `.tr-group-sub` is grey on grey: 4.38:1 in light mode (needs 4.5:1). Existing. |
| A2 | Low | Fix | S | P3 | At 200% text (195 px room) Whole team overflows sideways by 45 px. I did not isolate the cause. The bottom bar also runs past 195 px. Existing. [inferred: from the same real CSS] |

**Keep (already works):** counts as chips with a number; worst-first sort; "Ask HR to fix" with a written reason; the reason sheet (real wording, 48 px reason rows, tick for a person with no login); Undo until midnight; "Raise it with HR" at the limit; the 3-mark review lines; the amber (not red) tag on a mark; a skeleton while it loads (`gm-skel`; the 300 ms figure is not measured).

## 4. Flows

### 4a. Whole team (work first)
Bottom bar Attendance > picker "Whole team" > counts line > first day needing a look > tap its name for the month, or "Ask HR to fix" > reason > Send. Nothing about grooming on this page. The page no longer calls `gmToday()` when it opens, so **it makes one call fewer** (proven: `trOpen` calls it today).

### 4b. Mark a person (phone)
Menu > Team View > **Find a person** (type) > the person's tile > **Grooming red card** > Mark grooming red > pick the reason > Mark grooming red. The person is told at once, with the manager's name and the reason (unchanged). Undo stays on the card until midnight.

### 4c. States of the grooming card (all drawn in the prototype, "Person's card shows" list)

| State | What the card says | Action offered |
|---|---|---|
| Loading | Two grey blocks, then "Loading Rohit's grooming…" | none |
| Could not load | "Could not load grooming for Rohit" / "Nothing was changed. Check your connection and try again." | Try again |
| Not clocked in today | "Rohit has not clocked in today, so cannot be marked yet." | none (Q9 unchanged) |
| Can mark, no earlier mark | "Clocked in 9:12 am" / "You have not marked Rohit this month." / the existing help paragraph | **Mark grooming red** |
| Can mark, earlier marks by you | "You marked Rohit on Thu 3 Dec (No name badge) and Wed 9 Dec (Not in uniform)." | Mark grooming red |
| Half-day leave this afternoon | adds "Half-day leave this afternoon" to the clock-in line | Mark grooming red |
| No login | Same card; the sheet adds the "I have told Rohit in person today" tick and refuses without it | Mark |
| Marked today by you | amber tag "Grooming red" + the reason, "Marked by you at 10:02 am. Rohit has been told. You can undo this until midnight." | **Undo** |
| Marked today by HR | "Marked by Neha Rao (HR) at 10:05 am. Only HR can remove it." | none |
| At the limit | the server's sentence "Rohit has had 3 grooming reds this month, the most allowed." | **Raise it with HR** |
| Already raised | the same sentence + "Raised with HR on Tue 15 Dec. HR will talk to Rohit." | none |
| Review pending | "Grooming review pending … HR will talk to Rohit about it. You do not need to do anything." | none |
| Review recorded | HR's note, readable by the manager only | none |
| Contract staff | "Contract staff are not given grooming reds." | none |
| Grooming off for the company | **no card at all** (no greyed card) | none |

Sentences marked "existing" or "the server's" are the real ones (`gmRow`, `gmReview`, `grooming.py`). New sentences are in section 7.

### 4d. Where each old thing now lives

| Thing | Where it was | Where it is now |
|---|---|---|
| Mark | one button per person, Whole team | the card, one button |
| Undo | on the person's row, Whole team | the card (and still in the person's month, as today) |
| Raise with HR | on the person's row at the limit | the card |
| 3-mark review lines | person's month (HR gets "Record the review") | the card shows the manager's lines; HR's button stays in the month |
| Count line "You have marked N this month" | foot of the Today card | **removed** (it was a team total) |
| "Not clocked in: Asha and 3 others" | foot of the Today card | the card says it for the one person |

### 4e. Edge cases asked for

- **Empty team:** Team View says "No direct reports." (real text). No card, no search (search is drawn only with a team).
- **A manager with 5 reports:** search still works but is not needed. It costs one tap on a page where five tiles show anyway. **Recommendation: one rule for everyone, draw search always.** A rule "search only above 8" is a second behaviour to test and to explain. (Same answer as the brief's option (c).)
- **100 reports:** distances in section 5. Search keeps the first match at 375 px.
- **A person not clocked in:** cannot be marked; the card says why, offers no button.
- **Report moves or leaves while the card is open:** the server still refuses a mark outside the reporting line; the sheet shows the server's sentence. [proven for the server; the sheet's error line exists in `gmPaintSheet`]
- **Search with no match:** "Nobody in your team has that name. Check the spelling, or clear the box."

## 5. The numbers (360 x 800 phone frame, made-up team, same render for before and after)

**Measured by `measurements-v1.json`. Before = the real page order drawn in my prototype ("Whole team TODAY" screen).**

| Reports | Before: px to first day needing a look | Scan's number | After: counts line | After: first day needing a look (top) | Screens (800 px) after |
|---|---|---|---|---|---|
| 50 | 6,671 | 6,462 | 185-279 px | **588 px** | 0.7 |
| 80 | 9,905 | 9,676 | 185-279 px | **588 px** | 0.7 |
| 100 | 12,144 | 12,019 | 185-279 px | **588 px** | 0.7 |

- My "before" is within 2.5% of the scan's, so the two renders agree. [proven for made-up data]
- **After does not grow with the team**: the first day is at 588 px and ends at 728 px, inside the first screen. Target from the brief: at most 800 px. **Met at 360 px.**
- **At 200% text (195 px room) the first day is at 925 px**, about 2.3 screens of 400 px. Not met. It is the filter boxes (From, To, Person, Group by, Show) that sit between the chips and the day list, 360 px tall at 360 wide. Folding them is a bigger change; I did not draw it (⚠ DECISION 7).
- **Grooming card on the person's card:** top at 316 px, Mark button at 401-445 px. Inside the first screen in every state (bottom 442 to 647 px).

**Distance to a person, Team View (the new cost):**

| Reports | Scroll to the middle tile | With "Find a person" | Tile height |
|---|---|---|---|
| 50 | 3,645 px | first match at 375 px | 224 px |
| 80 | 5,536 px | 375 px | 224 px |
| 100 | 6,717 px | 375 px | 224 px |

**Tap counts, from Home, to mark one person**

| Route | Before | After (with search) | After (no search, scroll) |
|---|---|---|---|
| Open the page | 2 (Attendance; Whole team) | 2 (menu; Team View) | 2 |
| Find the person | 0 (they are in the list; at 80 reports the middle one is about 4,900 px down [computed from row height]) | 2 (tap the box and type; tap the tile) | 1 (tap the tile after about 5,500 px of scrolling) |
| Mark | 3 (Grooming red; reason; Mark) | 3 (Mark grooming red; reason; Mark) | 3 |
| **Total** | **5** | **7** (counting the box tap; typing is not a tap) | 6 |

I walked the 7-tap route in the prototype by script: menu opens, Team View opens, search leaves one tile, the card opens, the sheet opens with focus on its title, no reason gives "Choose a reason first.", a reason keeps focus on that reason, Mark closes the sheet and moves focus to **Undo**, Escape closes the sheet and returns focus to Mark. [proven in the prototype only]
**Honest result: marking costs 2 more taps than today, and lacks the 5,000 px hunt.** The brief's "no more than 4 taps to mark" is met only from inside Team View (tile, Mark, reason, Mark = 4, plus the search tap = 5). That target was written for the old design. ⚠ DECISION 2 asks whether 7 from Home is acceptable for a rare act.

## 6. What Team View loads, and where grooming data can come from (read the code)

**Today:** opening Team View calls `loadTeamPanel()`: `hr_api.get_manager_dashboard` (team, today's status, on leave, pending leave, month leave), `loadTeamLateList()`, and `hr_api.get_pending_approvals`. Each tile opens a **full panel, not a drawer**: `openEmpScorecard()` calls `hr_api.get_employee_scorecard(employee_id)` and `renderScorecard()` writes cards into `#sc-body` (stats row; Role and KRAs; Pending Requests; then a grid: Attendance 6 months, Goals, Leave balances, Appraisal history). [proven: code read]

**Grooming data in that call: none.** [proven]

**Smallest answer with no server change (recommended for the first build):** when a manager opens the card, the browser asks two calls that already exist:
1. `grooming.today` (whitelisted). One flat call; returns, for this person, `can_mark`, `why_not`, `mark`, `raise`, `needs_told_tick`, and the reason lists. It is the same call the Whole team card makes today. Returns `show:false` when grooming is off or the caller has no team, so the card is simply not drawn.
2. The Attendance month call (`attendance_correction.month`, already used by "See their month"), whose `grooming` key holds the manager's own marks this month and the review lines. Used only for the "You marked Rohit on …" line and the review block.

**Smallest server change, if Surbhi prefers one call (⚠ DECISION 3, owner `hrms-fullstack-engineer`):** add `out["grooming"] = grooming.month_lines(employee_id, month_start, today)` to `get_employee_scorecard`, as `attendance_correction.py:845` already does for the month. Same read gate; the key is absent when the viewer may not see it. It does not replace `grooming.today`, because `month_lines` gives only HR a `can_mark`. So the card still needs `today` for the Mark button. **Not a new endpoint; I do not recommend it for v1** because it adds a server change to a screen that otherwise needs none.
Payload size of the month call, and the 3G time of two calls: **not checked**. Budget (nfr-budget §2): core manager view p95 ≤ 1.5 s; whitelisted call ≤ 500 ms. The card draws a skeleton at once and the rest of the card does not wait for it.

**One small data gap (GM1):** `today` lists people who have not clocked in as names only. For a person not in `rows`, the card would match by name. Two people with one name could get the wrong sentence. Smallest fix: the server adds the employee id to each `not_in` entry. [inferred; ⚠ DECISION 4 for the engineer]

**Where the card goes in the page:** after the stats row (and after Pending Requests when there is one), **before** Role and KRAs, full width. Phone: top at about 316 px. Reason: a manager opened this card to act; on a phone the grid below is about 2,000 px long. It stays one short card when nothing is happening.

## 7. How a manager sees who reached 3 marks (⚠ DECISION 5)

Today the Whole team list shows the limit on that person's row, and HR gets a bell at the limit. With grooming only inside a card, **the manager learns only by opening that card**; the manager gets no bell (proven: `notify_flag` notifies HR users only).

| Option | Cost | Verdict |
|---|---|---|
| **A. Nothing extra** | A manager who has not opened that card does not see it. But the manager has nothing they *must* do: raising is optional, HR is already told, and the Mark button is not offered at the limit | **Recommended** |
| B. A small badge on the tile | Needs `grooming.today` on every Team View load (a new call on every visit) and puts a pay-related status on 80 tiles that anyone can read over a shoulder. It is the thing Surbhi disliked, in small form | Not recommended |
| C. A line in the existing bell | New code | Out of this slice |

## 8. Screens (360 x 800 first, then desktop). Words are exact.

### 8.1 Whole team, phone (prototype: "Whole team (new order, no grooming)")
Top to bottom: top bar · **Attendance** / "Whole team" · picker · **count chips** (Everything · Held 9 or No clock-out 6 · Absent 5 · "Fix for several people") · filter boxes · first day (worst first, with its "Ask HR to fix") · the rest of the list · pager. Nothing else.
The chips are the real ones, unchanged. Two rules from the brief:
- **No red on plain count badges:** the sidebar and bottom-bar count (`.nav-badge`) turns neutral (WT4). The chips with a problem word ("No clock-out", "Absent: too few hours") stay red/amber, because they name a problem, and the day rows under them use the same colour. ⚠ DECISION 6 asks if she wants the chips neutral too.
- Day-name buttons become 44 px tall on a phone and 24 px on a laptop (WT2).

### 8.2 Whole team, desktop
Same order. The chips sit in one row at the top (first day at 288 px), the filters in one row under them. Nothing is hidden on desktop that shows on a phone.

### 8.3 Team View, phone (prototype: "Team View")
Title "Team View" / "80 direct reports" · tabs · **Find a person** (label above the box, 16 px text, placeholder "Type a name") · four summary tiles · "Today's Team Attendance" tiles. While there is text in the box, the four summary tiles are hidden, so the match is right under the box (375 px); the tiles come back when the box is empty. The tiles themselves are the real ones and carry **no grooming word, colour or count**.
Nothing is stored: the typed text lives in memory only (shared handsets).

### 8.4 Team View, desktop
Same box, left-aligned, 420 px wide, above the summary tiles. The tile grid is the real one (several tiles per row).

### 8.5 The person's card, phone (prototype: "A person's card")
The grooming card as in 4c. Heading **Grooming red**, small text "Today · Tue 15 Dec". One button at most, full width, 44 px tall, outline style (not the primary purple; this is a deliberate act, not the page's main job). The existing help paragraph shows only where Mark is offered. Amber, never red, as today.

### 8.6 The person's card, desktop
Same card, full width above the two-column grid. The Mark button is 40 px tall on a laptop (above the 24 px rule).

### 8.7 The reason sheet (not redrawn; the real one is reused)
Title "Grooming red for Rohit Khan today?" · help "Choose the one reason that fits. Choose Other only if none fits." · five reason rows (48 px) · info line "Rohit will be told now, with your name and this reason. You can undo this until midnight." · buttons "Mark grooming red" and "Cancel". Phone: a bottom sheet. Desktop: a centred dialog. Escape closes it; focus returns to the Mark button.

### 8.8 New words (English; every string below is wrapped for translation; Hindi is not shipped)

| Where | English |
|---|---|
| Card title | Grooming red |
| Card day | Today · {day} |
| Clock-in line | Clocked in {time} |
| Button | Mark grooming red |
| None this month | You have not marked {First} this month. |
| Some this month | You marked {First} on {date} ({reason}) and {date} ({reason}). |
| Marked today by you (month line) | You marked {First} today. |
| Not clocked in | {First} has not clocked in today, so cannot be marked yet. |
| Load failed | Could not load grooming for {First} / Nothing was changed. Check your connection and try again. / Try again |
| Loading | Loading {First}'s grooming… |
| Find a person (label) · placeholder | Find a person · Type a name |
| No match | Nobody in your team has that name. Check the spelling, or clear the box. |

**"3 marked" must not read as a quota. The rules the wording follows:**
1. **No team total anywhere.** The old line "You have marked N grooming reds this month" is removed; a total about everyone reads as a target.
2. **A fact about one person, by you, with dates and reasons** ("You marked Rohit on Thu 3 Dec (No name badge)"), never a bare number.
3. **Never "N of 3", "1 left", "2 more allowed", a bar or a ring.** Nothing counts down.
4. **The limit is stated only where it stops something**, in the server's own sentence "{First} has had 3 grooming reds this month, the most allowed." This sentence is counsel-checked and existing; I kept it. It does say "3", which is the rule, not a target.
5. The month line says "by you" because a manager's data holds only the manager's own marks (proven: `month_lines`); it can be fewer than the person's real total. The limit sentence (which counts everyone's marks) is what tells the truth about the limit.

Hindi: the new strings are short; Hindi runs about 30% longer, which these cards take (they wrap). Machine drafts are not in the prototype. ⚠ DECISION 8.

## 9. Proposed CSS changes (the only departures from the real files; one block in the prototype)

| Change | Why |
|---|---|
| `.tr-open` min-height 44 px on a phone, 24 px otherwise | WT2 |
| `.sc-back-btn` 44 px on a phone | SC1 |
| `.nav-badge` background `var(--text2)`, text `var(--surface)` | WT4. 7.47:1 light, 8.97:1 dark (computed) |
| `.gm-btn`, `.bk-open` may wrap and never exceed the width, on a phone | At 195 px the "Raise it with HR" button ran 12 px past the screen |
| `.tv-find` (box and label for Find a person) | New, built from the existing `.form-control` |
| v2: shared `.btn` wrap rule, `.sc-stat-row` wrap, pager and tab-row wrap, card text wrap | see "v2 changes" above |

Prototype-only scaffolding (not for the product): the `.sidebar` top offset, the review bar, and an `.ac-tag` fallback.

## 10. Accessibility, WCAG 2.2 AA (checked on the prototype; [human pass not done])

| Item | Result |
|---|---|
| Tap targets (phone, 44 px) | Whole team, Team View and the card: **no element under 44 px** in the 360 px render after the proposed changes. The sheet was not audited; its reason rows are 48 px by the real CSS. Before them: 50 day-name buttons at 20 px and Back at 39 px. [measured] |
| Targets on a laptop (24 px) | Lowest is 33 px (buttons, boxes), after `.tr-open` at 24 px. [measured] |
| Field text | Search box and the reason box: 16 px on a phone (real rule `frame.css` ≤768). [read] |
| Text under 12 px | 0 on a phone. **265 text nodes on a laptop** at 11 px (`--fs-xs`) in the Whole team page. Existing, known (learning: floor raised only on phone). P3. |
| Contrast, light | Grey text on white 5.12:1. Grey on the grey group header **4.38:1: fails AA** (A1, existing). Dark text on the amber tint 13.3:1. Message text on grey 6.39:1. Dark mode: grey on surface 6.48:1. Amber text on white and the dark-mode amber pairs: **not computed**. |
| Colour never the only signal | The tag says "Grooming red"; chips have words; the day dot sits beside a written flag. |
| Focus order | Search box, then tiles. In the card: Back, grooming button, the rest. The sheet takes focus on its title, Escape closes it, focus returns to the button that opened it (walked in the prototype). Whether Tab stays inside the sheet: not checked. After a mark, focus moves to **Undo**; after Undo, back to the page. |
| Labels | The search box has a visible label. The card buttons keep the real spoken names ("Mark a grooming red for Rohit Khan"). |
| 200% text | Card: no sideways overflow (0 px). Whole team: **45 px overflow, existing** (A2). |
| Screen reader | The card is a section named by its heading; status lines are `role="status"`. |

## 11. Privacy

- **Least on screen:** names of 70 people beside a pay-affecting button are gone from every page. Grooming shows for one named person at a time, after the manager chose that person.
- Nothing about grooming on a tile, in the URL, in a push, or in the search text. No new data is collected or shown. The card shows the manager only what the server already gives a manager (their own marks, today's marks, the review lines).
- **Money:** a manager never sees a rupee figure (unchanged; `month_lines` gives none to a manager).
- **Small-group rule:** no aggregate is drawn, so none applies.
- **Shared handsets:** search text and card state are kept in memory only.

## 12. Heuristics, red team, refusals

- **Refusals checked:** no ranking, no per-person score, no AI, no monitoring. The change removes a daily list of staff beside a pay action.
- **One-way rule:** the employee is told at once as before; the manager's convenience is not bought with the employee's experience. The cost to the manager is two taps and the loss of the overview.
- **Red team.** *Network drops while marking:* the real sheet already keeps the choice and offers "Try again" (proven in `gmPaintSheet`: `s.failed`). *Two people with one name:* the tile shows role; the card shows the full name; GM1 risk is only for the not-clocked-in sentence. *Brand new manager:* the card explains the rule in one paragraph. *Manager wants an overview of today's marks:* gone (⚠ DECISION 9). *100x data:* distances do not grow with team size on Whole team; Team View grows only if the manager scrolls.

## 13. ⚠ DECISIONS for Surbhi

| # | ⚠ | Decision | My recommendation | Owner |
|---|---|---|---|---|
| 1 | DECISION | Team View is behind the menu on a phone and has no search; the middle person at 80 reports is 5,536 px down. Add a **Find a person** box on Team View as part of this slice? Options: (a) yes, small, browser only; (b) no, scroll; (c) also add Team View to the bottom bar (the brief's Q8; bigger) | (a). Without it, grooming moves from "one wall" to "one long hunt" | Surbhi |
| 2 | DECISION | 7 taps from Home to mark one person (5 today). Acceptable for a rare act? | Yes, because Mark is rare and the daily job (Whole team) gets faster | Surbhi |
| 3 | DECISION | The card's data: (A) two existing calls, no server change; (B) add one key to `get_employee_scorecard` | A for v1; B only if the month call is slow on 3G (not measured) | `hrms-fullstack-engineer` |
| 4 | DECISION | Give `not_in` an employee id so the card never matches by name | Yes if (A) is chosen; tiny server change | `hrms-fullstack-engineer` |
| 5 | DECISION | How does a manager see who reached 3 marks? | Nothing extra (section 7, option A) | Surbhi |
| 6 | DECISION | "No red on plain count badges": I made the menu and bar counts neutral and **kept** the problem chips (No clock-out, Absent: too few hours) red. Make the chips neutral too? | Keep red on the two that name a problem | Surbhi |
| 7 | DECISION | At 200% text the first day is at 925 px because five filter boxes sit above the list. Fold them behind one "Filters" line? | Not now; a separate small slice, after you see this one | PM |
| 8 | DECISION | The new strings are wrapped for translation, no Hindi text ships. Who reviews the Hindi (Q7 from the brief)? | A native reader; do not ship machine Hindi | Surbhi |
| 9 | DECISION | The manager loses the "who have I marked today" overview. Undo is still on the card and in the person's month. Accept? | Accept; it is what you asked for. The mark message already says "You can undo this until midnight" | Surbhi |
| 10 | COMPLIANCE | Parity: this replaces the Whole team card agreed on 24 Oct (prototype v2) and Q2 option (b) from the brief. The counsel-checked rules (limit of 3, told at once, one reason, undo until midnight) are untouched. If the build changes any of them it becomes Tier 1 and goes back to counsel. | Say yes to the placement; no rule changes | Surbhi |
| - | Question | Q9 (a present report who never punches cannot be marked) is still not answered; the card says "cannot be marked yet" and the rule is as today. | Leave as today | Surbhi |

## 14. Usability test plan (High impact: Team View route to grooming)

Five branch heads (50+ reports) on their own phones, English or Hindi as they use it. Tasks: (1) "Find who has not scanned out today." (2) "Mark Rohit Khan for not wearing a name badge." (3) "You marked someone by mistake. Take it back." (4) "Someone has been marked three times. What would you do?" **Success:** (1) in under 30 s and no scrolling past one screen [my target, not evidence]; (2) done without help in under 90 s; (3) found Undo on the card unaided; (4) says "raise it with HR" or "nothing, HR knows". **What would change the design:** two of five cannot find the card (then a link from Whole team's day-name); two ask where today's list went (then an overview line, back in Team View only); anyone reads "most allowed" as a goal (reword).

## 15. What the business analyst must turn into acceptance criteria

1. Whole team has **no grooming element** (no card, count line, "Mark someone", sheet), and `gmToday` is not called when it opens.
2. Order: counts chips, filter boxes, day list; the first day needing a look ends inside the first 800 px at 360 px wide, at 50, 80 and 100 reports.
3. Day-name buttons and the card's Back button are at least 44 px tall on a phone.
4. Menu and bottom-bar count badges are neutral (not red).
5. Team View has a labelled "Find a person" box (16 px text); typing filters tiles in the browser; with text typed the four summary tiles are hidden; nothing is stored.
6. Tiles show no grooming word, colour or count.
7. When a manager opens a direct report's card, a "Grooming red" card appears **only** if `grooming.today` returns `show:true` and that person is in its rows or in `not_in`; otherwise **no card** and no greyed box.
8. Every state in 4c is drawn with the words given; "Mark grooming red" opens the **existing** reason sheet and calls the existing `mark`, `undo` and `raise_with_hr`; the employee is still told at once.
9. The month line says "by you" and contains no total, no "of 3", no "left".
10. After a mark, focus moves to Undo; Escape closes the sheet and returns focus to its button; the "told in person" tick still blocks a mark for a person with no login.
11. Every string on the Team View search and the card is inside `drT(`; Whole team's touched strings too.
12. Server: no new endpoint; a mark outside the reporting line is still refused; the employee notice test still passes.
13. Query count of opening a card does not depend on team size (assert at 20 and 100 reports, OPS-4). New `portal.js` code at most about 10 KB gzipped (OPS-3).
14. A person who is not a manager (or whose company has grooming off) sees no card.
15. Do **not** copy the markup of `gmRow`: the card reuses `gmOpen`, `gmReview` wording and `GM_WORDS`, so the words exist once. (`gmReview` and `gmBox` read the page-global month data; the card needs them to read its own data. The engineer decides how.)

## 16. Subtract pass

Removed from this design: the searchable "Who do you want to mark?" sheet (no longer needed); a Team View grooming section and filter (Surbhi dropped them); a badge on the tile; any "Marked today" list; a Hindi draft; a folded filter bar (offered, not drawn); a Team View on the bottom bar (named, not drawn). Kept one addition Surbhi did not ask for: Find a person (⚠ DECISION 1), because the route is not usable on a phone without it.
**Not in this slice (for the PM):** folding the filter boxes (WT/200%); fixing the Check-in history button that spills out of its tile (TV2); the grey-on-grey contrast (A1); the 11 px laptop text floor; the "act for Ravi" page; the Team View summary tiles as a 2 x 2 grid.

## 17. How to look at the prototype

Open `prototype-v1.html`. The bar at the top has: Device (phone 360, phone at 200% text, desktop), Screen, Reports (5, 50, 80, 100), "Person's card shows" (all 16 states), Held rule, Theme, and **Measure this view**, which prints the distances. In the page: menu > Team View > type a name > tap the tile > Mark grooming red. Phone rules are the real `@media` rules running at 360 px. All names and numbers are made up ("Sample" tag on each page).

## Surbhi's design decision — 15 Dec 2026

"go with this design, yes to all recommendations" — prototype v2 is the agreed design.

- ⚠1 keep the browser-only "Find a person" box on Team View.
- ⚠2 seven taps from Home to mark one person is acceptable.
- ⚠3 v1 uses the two existing calls (grooming.today + the month call's grooming key); revisit only if timing at 100 reports misses 500 ms p95 (OPS-D, §2).
- ⚠4 add the employee id to grooming.today's not_in entries (one-line server change).
- ⚠5 no 3-mark badge on tiles; HR's bell stays the only alert.
- ⚠6 plain counts neutral; "No clock-out" and "Absent" chips stay red.
- ⚠7 CORRECTED 15 Dec: the orchestrator misreported the designer's recommendation as "fold the filters now". The real recommendation was "not now, a separate slice". Surbhi re-decided on the corrected question: NOT in this slice; folding the filters is a later separate slice. The 200%-text first-day target is not claimed.
- ⚠8 Hindi text reviewed by a native reader before it ships; strings wrapped now.
- ⚠9 accepted: the manager loses the one-list "who did I mark today" overview.
- ⚠10 replaces the 24 Oct grooming card.
- The shared phone rule letting buttons wrap (.btn white-space:normal) and the other overflow fixes are in scope.
- Q9 not separately answered: a present report who never punches still cannot be marked (unchanged).
- ⚠11 (15 Dec, prototype v3): keep the manager sentence ("HR will talk to Rohit. You do not need to do anything.") for an HR Manager who is also the direct manager; no extra pointer. She records the review from the person's month as usual. Prototype v3 is the agreed design.

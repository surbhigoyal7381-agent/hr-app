# 096 test cases for a person to run: managers asking HR to fix a run of days, or the same days for several people

Slice 096, step 4 (test cases written for a person). Written 4 Dec 2026 from the code at `0ed4b19a` (= `origin/dev`),
branch `slice/096-manager-bulk-attendance-fixes`. Nothing here was run on dev or production: **no dev or production screen was opened to
write it.** Every word in quotes was copied from the code (`portal.js` `bk*` and the employee-card functions, `held_team.py`,
`attendance_correction.py`, `punch_fix.py`, `overrides/attendance_request.py`, `held_day.py`), or from the screen templates
(`frame.html`, `policies.html`, `org-settings.html`). Where a label could not be read in the code it says **"not read, check on dev"**.

**Surbhi's decisions this document follows (not reopened):** 20 people at most in one several-people send (the Held send of 086 stays at 50);
10 sends an hour (Held send: 30); up to 7 days; six reasons only for a run of days and for the several-people send; the paid-month rule is
for runs and the several-people send only (a single day is unchanged); a held day in a run is refused (the Held view is separate);
"no employee Confirm" for a manager's plain status fix, **only through the portal door**; the employee's question goes only to HR, as a
To Do for each HR user (no new field); "Nobody in HR can receive this message here..." when no HR user can get it; the lost-answer wait is the
portal's shared 15 seconds; the HR count (AC-121) counts this calendar month only; a Declined request still blocks an overlap; "One of N sent
together." can be read by the employee over Frappe's REST door (accepted); the 7-day, future-day and paid-month rules guard the portal door only
(accepted).

## 0. Read this first

### 0.1 How to read a case

Every case has: an ID and title; who signs in; the path (a shared path is written once as "How to reach ..." and pointed to);
what must exist first; numbered steps; **You should see**; **It is a Fail if**; **Why it matters** (where it is not obvious); and a **Result** box.
Tick one box and write what you saw. **Blocked** means the setup was not possible; say why.

Pictures: there are no screenshots, because none can be taken without opening dev. The agreed drawings are in
`docs/slices/096-manager-bulk-attendance-fixes/prototype-v8.html` (open the file in a browser): screen 1 = month page, screen 2 = Whole team one
person, screen 3 = several people, screen 4 = HR, screen 5 = the employee. The build follows v8 with the changes listed in
`03-implementation-notes.md` (cap 20, link wording "Anything not right? Tell your HR.").

### 0.2 Where, and who (dev only: **check every name on dev before running**)

- Address: `https://ppj.dev.alvoraa.co` (the AK Jewellers tenant on dev). Portal = `https://ppj.dev.alvoraa.co/hrms-employee`.
  Desk = `https://ppj.dev.alvoraa.co/app/...`. If dev's tenant address is different, use that one. **Never run these on production.**
- As of 2 Dec 2026 dev held data only for this tenant: manager **Vikram Yadav (PPJ-0049)** with direct reports **Suresh Sandhu** and **Sahil Sandhu**;
  manager **Vishal Sharma (PPJ-0329)** with direct report **Deepak Dhillon**; shift **PPJ Store Shift 11:00-20:30**. That was not re-checked for this document.
- Names used below: **MGR1** = Vikram Yadav. **MGR2** = Vishal Sharma. **EMP1** = Suresh Sandhu. **EMP2** = Sahil Sandhu. **OTHER** = Deepak Dhillon.
  **HR** = a login that holds HR Manager (or HR User) for this company. **SYS** = a System Manager login (ask who has one). Test people made for the cases are called **TEST-x** and carry invented names.
- Each of MGR1, EMP1 and the HR login needs a sign-in. If EMP1 has no login, HR creates one in Desk: `/app/user` > **Add User**, then opens
  `/app/employee/<EMP1's id>` and fills **User ID**. (Frappe's own labels; not read from this repository.)

### 0.3 Setup recipes (used by many cases)

**S1. The days.** Pick today's date. **D1 to D7** are seven days in a row that end two days ago (D7 = today minus 2, D1 = today minus 8). Choose them so that none is today.
If a day is a weekly off or holiday for EMP1, say so on the case and expect the "off day" behaviour instead of "Absent".

**S2. Seven Absent days for EMP1 and EMP2.** HR signs in, Desk > `https://ppj.dev.alvoraa.co/app/attendance` > **Add Attendance**: Employee = EMP1, Attendance Date = D1,
Status = **Absent**, Shift = **PPJ Store Shift**, **Save**, then **Submit**. Repeat for D1 to D7, and again for EMP2. (Frappe's own labels; check on dev. If dev already has Absent rows
on suitable days, use them.) To undo a run of cases: HR **Cancel**s each Attendance Request it approved, and **Decline**s any waiting one, in Desk > `/app/attendance-request`.

**S3. Switches (Org Settings).** Portal > left menu, section **Management**, **Org Settings** (only HR sees it). The box **"Let a manager ask for a day to be fixed for their team"** must be ticked
(it is on when never touched). Under it, **"How far back a manager can ask"**: empty = no limit (use empty unless a case says a number). The Held-days card on the same page has **"Company"**, and
**"Requests an employee may raise in a month"** (0 = no limit). Whether the company has the employee-Confirm switch on: **not read, check on dev** (the case says when it matters).

**S4. A manager who is also an employee with a login.** MGR1 signs in at the portal and sees, in the left menu under **Main**: **Attendance**. If the menu has no such item, stop: the login is wrong.

**S5. Test people (invented).** HR creates in Desk > `/app/employee` > **Add Employee**: **TEST-Skip** (reports to EMP1, so MGR1's skip-level), **TEST-Left** (reports to MGR1,
then set Status = Left), **TEST-Joiner** (reports to MGR1, Date of Joining = D3), **TEST-Other** (reports to MGR2). Each gets a Shift = PPJ Store Shift and Absent days as in S2 where a case needs them.

**S6. Developer tools.** Cases that say "console" use the browser's developer tools (Chrome: right-click > **Inspect** > **Console**), on the portal page, signed in as the person named. The portal exposes one helper,
`gpFetch(method, args)`. Example (a single call; it sends the CSRF token for you):
`gpFetch("alvoraa_portal.held_team.send_bulk", {rows: JSON.stringify([{employee:"PPJ-0049", from_date:"2026-11-12", to_date:"2026-11-12", reason:"Marked Absent by Mistake", explanation:"test"}])}).then(r => console.log(JSON.stringify(r)), e => console.log("REFUSED: " + e.message))`.
Put real ids and dates in. A refusal shows after **REFUSED:**.

### 0.4 How to reach (written once)

- **R1. The portal, signed in.** Open `https://ppj.dev.alvoraa.co/hrms-employee`, sign in as the person the case names.
- **R2. A report's month and day (manager).** R1 as MGR1. Left menu, under **Main**, click **Attendance**. Click the box **Search by name or ID** (label above it: **Whose record**), type the first letters of the person's name,
  click the person in the list. The line under the page title now says **"Viewing <name>"**. The days are a table with **Day, IN, OUT, Worked, Status** (a list on a phone). Click the row of the day. A panel opens under it. For a
  day with no request yet, the panel holds the form **"What went wrong?"** with the button **"Ask HR to fix this day"**. (If the panel shows a request card instead, that day already has a request.)
- **R3. Whole team (manager).** R1 as MGR1, **Attendance**, click **Search by name or ID**, click the first item **Whole team** ("Days that need a look, across everyone"). The title line reads **"Whole team"**. You see the chips
  **Everything** (and others), the button **"Fix for several people"**, and one row per day with the button **"Ask HR to fix"** (it turns into **Cancel**).
- **R4. The several-people view.** R3, then click **"Fix for several people"**. The title reads **"Ask HR to fix the same days for several people"**; there is a link **"Back to the whole team"** above it. The bar with the Send button is at the bottom once somebody is ticked.
- **R5. The Held view.** R3, then click the amber chip **Held <n>** (it shows only where something is held), or in R4 click **"Open Held view (<n>)"**.
- **R6. HR's list.** R1 as HR, **Attendance**. Scroll down to the section **"Waiting for you"** (it shows only when something waits). Each card has **See their month**, **Approve**, **Decline**. Above it, if any change is unconfirmed or a manager's request waits, the card **"... changes not yet confirmed this month"** (the "before payroll" card).
- **R7. The employee's own page.** R1 as EMP1, **Attendance**. The box **"Corrections you have asked for"** (heading) lists requests; a request a manager filed for you shows the block **"Your manager asked HR to change your attendance"**. Your own month is the table of days; click a day row for the day panel.
- **R8. HR's To Do and bell.** To Do: HR signs in to Desk, `https://ppj.dev.alvoraa.co/app/todo`. Bell: portal, left menu, under **Main**, **Notifications**.
- **R9. A request in Desk.** `https://ppj.dev.alvoraa.co/app/attendance-request`, open the row. Fields are Frappe's own: **Employee, From Date, To Date, Reason, Explanation**. (Labels: Frappe's own, not read from this repository.)

### 0.5 Words that are on screen but read oddly (found while writing this; expect them literally)

- With one person the bar reads **"1 people ready"**, the count reads **"1 people"**, the dialog reads **"Send 1 requests to HR?"**: the words are not made singular. Cosmetic (P4). The same for "{n} people are not listed" (that one has a one-person form: "1 person is not listed").
- The month-page form and the Whole team form say **"Please choose a reason."** (not "Choose what went wrong.") and **"Write a reason so HR can decide."**.
- The month page and Whole team forms show the success as a **3-second toast** ("Sent to HR. 5 days, one request. HR will decide once."), not a banner.
- On the month and Whole team forms an offline or lost answer shows the page's older sentence **"We could not reach the office."**, not the 096 sentences of AC-11 (those are on the several-people view only). Each of these is tested as a known gap (`GAP` line in `portal_bulk_fix_096_qa_test.js`).

---

## A. A manager asks for one person, with Last day (month page and Whole team form)

### A1. The Last day box is on the form and starts on the first day
**Who:** MGR1, portal. **Path:** R2 for EMP1. **Setup:** S2 (D1 to D7 Absent for EMP1).
1. In R2, click the row of day D1.
2. Read the form under the day.
3. Click the **Last day** date box and look at which days the calendar lets you pick.
**You should see:** a label **"Last day"** with **"Up to 7 days"** beside it; the box set to D1; the help **"First day: <D1 as Thu 12 Nov 2026>. Leave the last day as it is to ask for one day only."**; a list **"What went wrong?"** with **nine** reasons (Forgot to Punch In, Forgot to Punch Out, Missed Punch Both Ways, Marked Absent by Mistake, Work From Home, On Duty, Field Work, Training, Other); the sentence **"HR decides this. Your name goes on the request, so they know you are standing behind it."**; the button **"Ask HR to fix this day"**. The calendar greys every day before D1 and every day after D1 plus 6 (or after today, whichever is earlier).
**It is a Fail if:** the box is missing, set to another day, or lets you pick a day after D1 plus 6 or after today.
**Why it matters:** a manager can only ask for up to a week, and not for a day that has not happened.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A2. Leave Last day alone: one day, as before
**Who:** MGR1. **Path:** R2, EMP1, row of D1. **Setup:** S2.
1. Choose the reason **Marked Absent by Mistake**.
2. In **Reason (Required)** type `Door reader was down`.
3. Do not touch Last day. Click **Ask HR to fix this day**.
4. HR: R9 (Desk list of Attendance Request), open the new request.
**You should see:** a green toast **"Sent to HR."**; in Desk: From Date = D1 and **To Date = D1**; Explanation = `Door reader was down`, then a blank line, then **"Raised by Vikram Yadav (PPJ-0049), their reporting manager, on behalf of the employee."**
**It is a Fail if:** To Date is not D1, or there are two requests.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A3. Pick five days: the form changes its words
**Who:** MGR1. **Path:** R2, EMP1, row of D1. **Setup:** S2; make sure D1 to D5 contain exactly one weekly off for EMP1 (HR: see C20 to set a weekly-off list), otherwise skip the weekly-off words.
1. Choose the reason **Other** first (to test the clear in A4 later you may keep it).
2. Set **Last day** to D5.
**You should see:** the line **"Covers 5 days, <D1 as Thu 12 Nov 2026> to <D5 as Mon 16 Nov 2026>. 4 Absent, 1 weekly off. Several days: only reasons that put a day right are offered. A reason that lowers a day, or needs its own words, is for one day at a time."** (the counts are what the page holds for those days; with no weekly off it reads "... 5 Absent."); if a weekly off is inside: **"<Sun 15 Nov> is a weekly off. It is left as it is."**; the reason list now holds **six** reasons in this order: **Missed Punch Both Ways, Marked Absent by Mistake, Work From Home, On Duty, Field Work, Training**; the sentence **"HR decides once, for all 5 days. Your name goes on the request."**; the button reads **"Ask HR to fix 5 days"** (on Whole team: **"Send 5 days to HR"**).
**It is a Fail if:** "Other", "Forgot to Punch In" or "Forgot to Punch Out" is still offered for several days; or the button words stay as one day.
**Why it matters:** several days can only put days right, never lower them.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A4. A reason chosen before is cleared when the days grow, and comes back for one day
**Who:** MGR1. **Path:** R2, EMP1, row of D1. **Setup:** S2.
1. With Last day = D1, choose the reason **Other**.
2. Set Last day to D3. Look at the reason list.
3. Set Last day back to D1.
**You should see:** after step 2 the list shows **"Choose a reason..."** (Other is gone, not kept); after step 3 the list holds the nine again.
**It is a Fail if:** "Other" stays selected while Last day is later than the first day.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A5. Send five days: one request, the days read "Waiting for HR"
**Who:** MGR1. **Path:** R2, EMP1, row of D1. **Setup:** S2.
1. Set Last day to D5. Reason **Marked Absent by Mistake**. Reason box: `Reader down all week`.
2. Click **Ask HR to fix 5 days**.
3. Look at the table of days D1 to D5. Then HR opens R9.
**You should see:** a green toast **"Sent to HR. 5 days, one request. HR will decide once."** (3 seconds); the month reloads and D1 to D5 each show **"Waiting for HR"**; in Desk **one** request with From Date = D1, To Date = D5, Reason = Marked Absent by Mistake.
**It is a Fail if:** more than one request exists, or a day in the range does not read "Waiting for HR".
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A6. The words for a last day that cannot be used
**Who:** MGR1. **Path:** R2, EMP1, row of D1. **Setup:** S2.
1. Click the Last day box and **type** a date before D1 (type with the keyboard; the calendar will not offer it).
2. Type a date eight days after D1.
3. Type tomorrow's date.
**You should see (each time, in red under the box, spoken as an alert):** step 1 **"The last day cannot be before the first day."**; step 2 **"7 days at most in one request. The last day you can pick is <D1 plus 6 as Wed 18 Nov 2026>. For more days, send a second request."**; step 3 **"You cannot raise a correction for a day that has not happened yet."** Pressing the button with one of these dates sends nothing.
**It is a Fail if:** a request leaves, or no words appear.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A7. Pressing the button with something missing
**Who:** MGR1. **Path:** R2, EMP1, row of D1. **Setup:** S2.
1. Leave the reason list on **Choose a reason...**. Click **Ask HR to fix this day**.
2. Choose a reason, leave **Reason** empty. Click the button again.
**You should see:** a red toast **"Please choose a reason."**; then a red toast **"Write a reason so HR can decide."** and the cursor moves to the Reason box. Nothing is sent (Desk list unchanged).
**It is a Fail if:** a request is filed.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A8. Double press files once
**Who:** MGR1. **Path:** R2, EMP1, row of D1 (use a day with no request). **Setup:** S2.
1. Fill the form for one day. Double-click **Ask HR to fix this day** as fast as you can (or press it, then press Enter on it at once).
2. HR: R9, count the requests for EMP1 on that day.
**You should see:** exactly **one** request. (The page ignores a second press while the first is out; the loading screen shows.)
**It is a Fail if:** two requests exist.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A9. The person already has a request waiting for a day in the range
**Who:** MGR1. **Path:** R2, EMP1. **Setup:** S2. First file A2 for **D3 only** (one day), leave it Waiting.
1. Click the row of D1. Set Last day to D5. Reason **Marked Absent by Mistake**, words `Again`.
2. Click **Ask HR to fix 5 days**.
**You should see:** the page does **not** warn you when you pick the days (nothing is asked of the server by picking). After the press a red line beside the button: **"Nothing was sent. Suresh Sandhu already has a request waiting with HR for <D3 as Fri 13 Nov 2026>. One request cannot cover it. Pick days that leave it out, or wait for HR."** Your words and Last day stay in the form. Still one request in Desk.
**It is a Fail if:** a second request is filed, the sentence shows Frappe's raw HTML link, or what you typed is wiped.
**Why it matters:** the spec (AC-10) asked for the warning before sending ("Pick a last day before ..."). The build only says it after the press. Known gap, P3.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A10. The same, from the Whole team page
**Who:** MGR1. **Path:** R3. **Setup:** S2.
1. Find a row for EMP1 on D1 and click **Ask HR to fix**.
2. The form says **"What happened on this day?"**. Set Last day to D3, reason **Marked Absent by Mistake**, words `Reader down`. Click **Send 3 days to HR**.
3. Do the same for a one-day request on another person's day.
**You should see:** step 2: toast **"Sent to HR. 3 days, one request. HR will decide once."**; step 3: toast **"Sent to HR. They will confirm or reject it."** (the older words; "confirm" is not true for a plain status fix. Cosmetic, note it).
**It is a Fail if:** the request is not in Desk.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A11. Offline, month form
**Who:** MGR1. **Path:** R2, EMP1, row of D1. **Setup:** S2.
1. Fill the form for one day. In developer tools open the **Network** tab and set throttling to **Offline**.
2. Click **Ask HR to fix this day**. Then set throttling back to **No throttling**.
**You should see:** nothing leaves; a red toast **"We could not reach the office."**; the typed words and Last day are still in the form; no request in Desk.
**It is a Fail if:** a request is filed, or the form empties.
**Why it matters:** AC-11 asks for "Nothing was sent. You are offline. What you typed is still here. Connect, then press Send again." on this form. The build shows the older sentence. Known gap, P3 (`GAP` line in the DOM test).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A12. The answer is lost, month form
**Who:** MGR1. **Path:** R2. **Setup:** S2.
Cannot be done by hand without a proxy that drops the reply. **Blocked on purpose.** Proven by the page test with the reply dropped: one POST, the form kept, nothing reloaded (`portal_bulk_fix_096_qa_test.js`, "AC-11: a lost answer is not sent again by the page"). The shown words are the known gap "We could not reach the office.".
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A13. An employee's own form has no Last day
**Who:** EMP1, portal. **Path:** R7, click the row of a day with an Absent status, then the link **"Something wrong? Tell HR"**.
1. Read the form.
**You should see:** the reason list and **"Anything HR should know"**; **no** "Last day" box.
**It is a Fail if:** a Last day box shows on the employee's own form.
**Why it matters:** an employee asking for their own day is unchanged by this slice.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A14. A held day on the month page is not a range
**Who:** MGR1. **Path:** R2, a day of EMP2 that is Held (see C8 for how to make one).
1. Click the Held day's row.
**You should see:** the held panel with the punches and the time form (the 086/085 way), **not** the "Last day" form.
**It is a Fail if:** the Last day form shows on a Held day.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### A15. A day too old for the manager's window
**Who:** MGR1. **Path:** R2, EMP1. **Setup:** S3: HR sets **"How far back a manager can ask"** to **5**.
1. Click the row of a day older than 5 working days.
2. Then HR sets the box to **0**, click the same day again after reloading.
3. Then HR empties the box (put it back).
**You should see:** step 1 instead of a form: **"This day is outside the window a manager can file within, so it is HR's to correct. The oldest day you can raise here is <date>, counted in <the holiday list's name>."**; step 2 a day before today shows the same sentence; step 3 the form is back.
**It is a Fail if:** the form is offered and the server then refuses (a button that dies), or the window blocks a manager when the box is empty.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---

## B. The several-people send

### B1. The button is there only for a manager with a team
**Who:** MGR1, then OTHER's colleague with no reports (EMP1's own login), portal. **Path:** R3.
1. As MGR1 look beside the chips.
2. As EMP1 (no reports) open **Attendance**; look for **Whole team** and the button.
**You should see:** MGR1: the button **"Fix for several people"** beside the chips. EMP1: no button; if the picker has **Whole team** it says **"Nobody reports to you, so there is nothing to review here."**
**It is a Fail if:** a person with nobody reporting to them sees the button.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B2. What the view holds, top to bottom
**Who:** MGR1. **Path:** R4. **Setup:** S2.
1. Read the whole view without ticking anything.
**You should see:** link **"Back to the whole team"**; title **"Ask HR to fix the same days for several people"**; **"Pick the days, say what went wrong, tick the people. Each person gets their own request, and HR decides each one."**; **"This screen is for Absent days only. Held days (a punch is missing) need a time, not a reason. Fix those in the Held view."**; **"A reader down for the whole store? Tell HR. They can repair every day for everyone at once."**; **First day** and **Last day (Up to 7 days)**, both set to yesterday; **"What went wrong?"** with **"Choose a reason..."** and the six reasons; **"Several days: only reasons that put a day right are offered. A reason that lowers a day, or needs its own words, is for one day at a time."** (until a reason is picked); **"Write a reason for each person you tick. HR needs a reason on every request. HR and the person can read it. No health or family details."**; the box **"Use the same reason for everyone ticked"** (not ticked); a line about held days; a count such as **"2 people"**; one row per person with a tick box.
**It is a Fail if:** there is a "select all" control, or anybody is already ticked.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B3. Who is listed
**Who:** MGR1. **Path:** R4. **Setup:** S2 (D1 to D7 Absent for EMP1 and EMP2; EMP2 has D4 not Absent: HR sets that Attendance to Present).
1. Set **First day** D1 and **Last day** D5.
**You should see:** EMP1 and EMP2 both listed; EMP1 reads **"Absent on 5 days: <D1 as Thu 12 Nov>, ..."** (the days as "Thu 12 Nov"), EMP2 reads **"Absent on 4 days: ..."**; a one-day pick reads **"Absent on Thu 12 Nov"**. The line **"N people are not listed: they have nothing to fix on these days."** counts only MGR1's direct reports and names nobody ("1 person is not listed: ..." for one).
**It is a Fail if:** a skip-level (TEST-Skip), a person of MGR2, MGR1 himself, or a person who is Left is listed.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B4. Tick one person and the box appears
**Who:** MGR1. **Path:** R4. **Setup:** B3.
1. Click the row of Suresh (the whole row is the tick target).
**You should see:** a box **"Reason for Suresh"** with **Required**, the grey text **"Say briefly what happened. No health or family details."**; a red line **"Add a reason to include Suresh."**; at the bottom the bar: **"1 ticked, but no reason yet. Add a reason for each to include them."** and the button **"Send 0 to HR"** greyed out.
**It is a Fail if:** the button is on with no reason.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B5. Ready, then the confirm window
**Who:** MGR1. **Path:** R4. **Setup:** B3, First day D1, Last day D3.
1. Choose **Marked Absent by Mistake**. Tick Suresh, type `Reader down`. Tick Sahil, type `Reader down too`.
2. Read the bar. Click **Send 2 to HR**.
3. In the window, press **Tab** repeatedly, then **Escape**.
**You should see:** bar **"2 people ready · HR decides each one. Your name goes on each."** and **"Send 2 to HR"**; the window (a dialog) **"Send 2 requests to HR?"** with **"Your name goes on each request. HR decides each one. Each person gets one request, for the days you chose."**; a line **"Marked Absent by Mistake · <D1 as Thu 12 Nov 2026> - <D3 as Sat 14 Nov 2026>"**; then **"Suresh Sandhu: Reader down"** and **"Sahil Sandhu: Reader down too"**; buttons **"Go back"** and **"Send 2 to HR"**. Tab goes round inside the window only; Escape closes it and the cursor is back on the bar's Send button. Desk shows **no** new request yet.
**It is a Fail if:** anything was sent before you confirmed, or Tab leaves the window, or the window has a sentence about the employee being asked to confirm.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B6. Send, all go
**Who:** MGR1. **Path:** R4. **Setup:** B5 up to the window.
1. Click **Send 2 to HR** in the window.
2. Look at the page. Then HR: R9.
**You should see:** while sending the window's button reads **"Sending 2... please keep this page open"**; then a green banner **"2 of 2 sent to HR. HR will decide each one."**; Suresh and Sahil now read **"Already waiting with HR for <D1 as Thu 12 Nov 2026>."** with the tag **"Waiting for HR"** and no tick; in Desk two requests, each with From = D1, To = D3, Reason = Marked Absent by Mistake.
**It is a Fail if:** the banner count differs from what Desk holds.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B7. What each request says
**Who:** HR. **Path:** R9 for each of the two requests from B6.
1. Open the Explanation field of each.
**You should see:** the manager's own sentence first (`Reader down`), a blank line, **"One of 2 sent together."**, a blank line, **"Raised by Vikram Yadav (PPJ-0049), their reporting manager, on behalf of the employee."**
**It is a Fail if:** the "One of N" line sits before the manager's sentence.
**Why it matters:** the notice that is printed for staff reads only up to the first blank line, so the manager's sentence must come first.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B8. A send of one person has no "One of" line
**Who:** MGR1, then HR. **Path:** R4, then R9. **Setup:** two new Absent people or new days.
1. Tick one person only, give a reason, send, confirm.
**You should see:** the banner **"1 of 1 sent to HR. HR will decide each one."**; the request's Explanation holds the sentence and the stamp, **no** "One of 1 sent together.".
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B9. Changing the days wipes the ticks
**Who:** MGR1. **Path:** R4. **Setup:** S2.
1. Tick two people and type words in their boxes.
2. Change **First day** (or **Last day**).
**You should see:** the list is read again; **no** ticks and **no** words are kept.
**It is a Fail if:** words from the other days stay on a person.
**Why it matters:** a reason written for one set of days must not travel to another.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B10. Nothing is stored in the browser
**Who:** MGR1. **Path:** R4. **Setup:** S2.
1. Type words in two boxes. Open developer tools > **Application** > **Local Storage** and **Session Storage** for the site.
2. Send. Look again. Then sign out, press the browser **Back** button.
3. Reload the page with words typed.
**You should see:** both storages empty at every step; after sign-out and Back, no names or words on screen; after a reload the ticks and words are gone.
**It is a Fail if:** any storage holds a name, a date or a word.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B11. "Nobody needs fixing"
**Who:** MGR1. **Path:** R4. **Setup:** pick a day on which no report is Absent.
1. Set both days to that day.
**You should see:** **"Nobody needs fixing on <Thu 19 Nov 2026>."** and **"People appear here when they are marked Absent on the days you pick, and have no request waiting. Pick other days to look again."** with the button **"Pick other days"** (it moves the cursor to First day).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B12. The days of the view cannot be wrong
**Who:** MGR1. **Path:** R4.
1. Type a Last day 8 days after First day. 2. Type a Last day before First day. 3. Type tomorrow as Last day.
**You should see:** 1 and 3: the red words of A6 under the dates and the list is **not** read (no names). 2: the Last day **jumps to equal** the First day (the page corrects it without words; the spec asked for words: P4 difference).
**It is a Fail if:** a list of people appears for an 8-day span or a future day.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B13. The reason's own sentence
**Who:** MGR1. **Path:** R4.
1. Choose each of the six reasons in turn and read the help line under the list.
**You should see:** the reason's own help text followed by **"The day would be marked Present."**, except **Work From Home**, which ends **"The day would be marked Work From Home."**
**It is a Fail if:** Work From Home says Present.
**Why it matters:** the manager must know what the day will become.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B14. The rows go in the order shown
**Who:** MGR1. **Path:** R4. **Setup:** three people listed (EMP1, EMP2, TEST-Skip's replacement: a third direct report).
1. Tick the third person first, then the first.
2. Send. In Desk look at the creation order.
**You should see:** requests created in the order of the list, not the order you ticked in.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B15. The Held pointer
**Who:** MGR1. **Path:** R4. **Setup:** one of EMP2's days in the range is Held (C8) with no request.
1. Set days to include it. Read the amber line. Click **Open Held view (1)**.
**You should see:** **"1 held day on these dates needs a time."** (several: **"3 held days on these dates need a time."**) and **"Not fixed here. Open the Held view to send the time."**; the button **"Open Held view (1)"**; with none: **"No held days on these dates."** and no button. The button opens the Held view on the earliest held day.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### B16. Waiting and held people have no tick
**Who:** MGR1. **Path:** R4. **Setup:** EMP1 has a waiting request overlapping the range; EMP2 has a Held day inside it.
**You should see:** EMP1: **"Already waiting with HR for <the first overlapping day>."** and the tag **"Waiting for HR"**; EMP2: **"Held on <day>: a punch is missing. Send the time from the Held view."** and the tag **"Held"**; neither has a tick or a box. A person whose only request was **Declined** is listed as ready (see C16).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---
## C. Range and date rules (what the server refuses, in words)

Most of these are refusals the **server** makes. Use the forms where you can; where a form cannot make the bad request (the calendar stops you), use the console of S6 on the portal page signed in as MGR1.
The helper for a one-person request is `gpFetch("alvoraa_portal.attendance_correction.raise_for_report", {employee:"<id>", from_date:"YYYY-MM-DD", to_date:"YYYY-MM-DD", reason:"Marked Absent by Mistake", explanation:"test"}).then(r => console.log(JSON.stringify(r)), e => console.log("REFUSED: " + e.message))`.
After every refusal, HR opens R9 and checks **no** new request exists for that person.

### C1. A last day after today is refused by the server
**Who:** MGR1, console. **Setup:** S2. Today = T.
1. Call `raise_for_report` for EMP1, `from_date` = T minus 1, `to_date` = T plus 1.
**You should see:** **REFUSED: You cannot raise a correction for a day that has not happened yet.** No request in Desk.
**It is a Fail if:** a request is filed.
**Why it matters:** an approval by habit would otherwise mark days that have not happened.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C2. Exactly seven days are filed
**Who:** MGR1. **Path:** R2, EMP1, row of D1. **Setup:** S2.
1. Set Last day to D7. Reason **Marked Absent by Mistake**, words `Seven days`. Click **Ask HR to fix 7 days**.
**You should see:** toast **"Sent to HR. 7 days, one request. HR will decide once."**; one request, From D1, To D7.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C3. Eight days are refused by the server
**Who:** MGR1, console. **Setup:** S2 plus an eighth Absent day D0 = D1 minus 1.
1. Call `raise_for_report` for EMP1, `from_date` D0, `to_date` D7.
**You should see:** **REFUSED: 7 days at most in one request. The last day you can pick is <D0 plus 6, written like Mon 16 Nov 2026>. For more days, send a second request.** Nothing filed.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C4. A run that crosses a month end
**Who:** MGR1. **Path:** R2, EMP1. **Setup:** Absent rows for 6 days that cross a month end in the past (for example 29 Oct to 3 Nov), HR sets **"Requests an employee may raise in a month"** to **1** (S3, company of EMP1) and **no filing window**. Put both settings back after.
1. File the 6 days as one request (Last day = the 3 Nov side). Reason **Marked Absent by Mistake**.
2. File a one-day request for the **next** month's day after the run (4 Nov or later; Absent row for it).
3. File a one-day request for a day **before** the run in the first month (28 Oct; Absent row for it).
**You should see:** 1 filed (From = first day, To = last day, as picked); 2 filed (the run counts once, in the month of its **first** day, so the next month is still free); 3 refused: **"Suresh Sandhu has used the 1 requests a month the organisation allows, so this one cannot be sent. Ask HR to file it."**
**It is a Fail if:** step 2 is refused, or step 3 is filed, or the run counts as two.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C5. A run that crosses a year end
**Who:** MGR1, console. **Setup:** pick the latest 29 Dec to 3 Jan that is wholly in the past (not more than about 12 months back); no filing window. EMP1's holiday list covers those days (else the days are skipped: read C9).
1. Call `raise_for_report` for EMP1, `from_date` 29 Dec, `to_date` 3 Jan (6 days).
2. Then, where a Salary Slip ended on 31 Dec exists for EMP1, repeat (see C6): the sentence must name a day of December **with its year**.
**You should see:** 1: filed. 2: **"<Mon 29 Dec 2025> is already on a final salary slip. Ask HR to correct it."** (the first day on the slip, with the year).
**Why it matters:** a range over New Year must not mix up its two months.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C6. A paid month is refused, for a run
**Who:** MGR1. **Path:** R2, EMP1. **Setup:** a **submitted** Salary Slip for EMP1 covering at least D1 to D3 (HR: Desk > `/app/salary-slip`, filter Employee = EMP1, Status = Submitted). If none exists and none can be made on dev, mark **Blocked** ("needs a final slip"); the check is automated.
1. Try to file D1 to D5 as one request.
2. HR **Cancel**s the slip. File the same request again.
**You should see:** 1: **"<D1, written like Thu 12 Nov 2026> is already on a final salary slip. Ask HR to correct it."** (no pay figure in it), nothing filed; 2: filed.
**It is a Fail if:** no refusal while the slip is submitted, or the sentence holds an amount.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C7. A single day on a paid day is still accepted (unchanged on purpose)
**Who:** MGR1. **Path:** R2, EMP1. **Setup:** C6's slip.
1. File **one** day (D1 only) with Last day left alone.
**You should see:** **filed** ("Sent to HR."). This is Surbhi's decision until her answer on Q2.
**It is a Fail if:** it is refused with the paid-day sentence (that would be a change nobody asked for).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C8. A held day inside a run is refused; a held day alone is not
**Who:** MGR1 (and HR for setup). **Setup:** a Held day for EMP2 on D3. How HR makes one: Desk > `/app/employee-checkin` > **Add Employee Checkin**: Employee = EMP2, Time = D3 at 11:05, then let attendance run (or ask SYS how dev makes Held rows). A day is Held when the person has one punch and the company's Held switch is on (Org Settings, Held-days card, **Company** then the tick; label not read, check on dev). If dev has any Held day, use it. Else **Blocked**.
1. R2 for EMP2: File D1 to D5 (Last day D5).
2. Then file D3 only.
**You should see:** 1: **"<D3, written like Fri 13 Nov 2026> is held. A held day needs a time, not a reason. Send it from the Held view, or pick days that leave it out."**; 2: the panel is the held form (A14), not the reason form.
**It is a Fail if:** the run is filed and later cannot be approved (HR gets "A held day is released only by a request for that one day").
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C9. All days off: said in words; one day off: Frappe's table
**Who:** MGR1, console (the form may not offer a day off). **Setup:** HR gives EMP1 a Holiday List with two holidays in a row (Desk > `/app/holiday-list` > Add Holiday List with two rows, then `/app/holiday-list-assignment` > New: Assigned To = EMP1's id, **Holiday List**, From Date earlier than today). Use the two days as H1, H2.
1. Call `raise_for_report` for EMP1, `from_date` H1, `to_date` H2.
2. Call it again with `from_date` = `to_date` = H1.
**You should see:** 1: **"Every day from 12 to 13 Nov is a day off or leave, so there is nothing to fix."** (same month: "12 to 13 Nov"; over a month end: "31 Oct to 2 Nov"); 2: Frappe's own refusal, a small table headed **Date, Reason, Action** with the word **Holiday** and **Skip**. Nothing filed either time.
**It is a Fail if:** 1 shows the table, or either is filed.
**Why it matters:** a manager would otherwise be shown a technical table for a whole week off.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C10. A run with a weekly off in the middle is filed; approval leaves the off day alone
**Who:** MGR1, then HR. **Path:** R2 (file), R6 (approve). **Setup:** S2, and a weekly off for EMP1 inside D1 to D5 from EMP1's own list (C9 steps, one holiday with **Weekly Off** ticked in Desk's Holiday List row; label not read, check on dev). EMP1 is Absent on all five, **including** the weekly-off day (as a wrong shift can leave it).
1. Pick D1, Last day D5 on the month page. Read the words. File.
2. HR approves (R6, **Approve**).
3. HR: Desk > `/app/attendance` > filter EMP1, D1 to D5. Read Status of each.
**You should see:** 1: the page names the weekly-off day as a day that is left as it is (month page line under the days; read its exact words on screen and write them here: ________) before sending; 3: the four working days **Present**; the weekly-off day still **Absent** (not changed); nothing went down.
**It is a Fail if:** the weekly-off day became Present, or any day went from Present to Absent or Half Day.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C11. A day of approved leave inside a run
**Who:** MGR1, then HR. **Setup:** HR gives EMP1 an approved **Leave Application** for D3 (Desk > `/app/leave-application`, then Submit; the leave type must exist and be paid or LWP; check on dev). Absent rows for the other days.
1. File D1 to D5.
2. HR approves. Read each Attendance row.
**You should see:** 1: filed; 2: D3 stays **On Leave**; the other four Present.
**It is a Fail if:** the leave day was written as Present.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C12. A waiting request overlaps, said with the first day it touches
**Who:** MGR1, console. **Setup:** a Waiting request for EMP1 for D3 to D4.
1. Call `raise_for_report` for EMP1, D1 to D5.
2. Call it for D4 to D6.
**You should see:** 1: **"Suresh Sandhu already has a request waiting with HR for <D3, written like Fri 13 Nov 2026>. One request cannot cover it. Pick days that leave it out, or wait for HR."**; 2: the same with **D4**. One request stays. The sentence has no web link.
**It is a Fail if:** the sentence holds Frappe's link (`<a href`...) or names the wrong day.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C13. An approved request overlaps
**Who:** MGR1, console. **Setup:** HR approved a request for EMP1 covering D2.
1. Call `raise_for_report` for D1 to D3.
**You should see:** **"HR already approved a request for <D2, written like Thu 12 Nov 2026>. One request cannot cover it. Pick days that leave it out."**
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C14. A declined request still blocks (Surbhi's decision, Q3)
**Who:** MGR1, console. **Setup:** HR **Decline**d a request for EMP1 covering D2 (R6 > **Decline**).
1. Call `raise_for_report` for D1 to D3. Then for D2 alone.
2. Open the several-people view (R4) with D1 to D3.
**You should see:** 1: **"HR already declined a request for <D2, written like Thu 12 Nov 2026>. Ask HR to file it."** for both; 2: EMP1 is listed as ready to tick (the list does not count a declined draft), and a send for EMP1 gives her row **"Not sent. HR already declined a request for <day>. Ask HR to file it."**.
**It is a Fail if:** the declined request is silently replaced, or the sentence is Frappe's raw table.
**Why it matters:** acceptable simplification noted in the build: the list shows the person, the filing says no.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C15. A withdrawn request still blocks
**Who:** EMP1 then MGR1, console. **Setup:** EMP1 files an own request for D2 and takes it back (R7, day D2, the request card, link **"Take it back"**).
1. MGR1 calls `raise_for_report` for D1 to D3.
**You should see:** **"A request for <D2, written like Thu 12 Nov 2026> was withdrawn. Ask HR to file it."**
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C16. A cancelled request no longer blocks, and leaves no day to offer
**Who:** HR, then MGR1. **Setup:** a range of 3 days approved for EMP1 (I2), then HR **Cancel**s it in R9.
1. Look at EMP1's days in Desk > `/app/attendance`.
2. MGR1: R4 with the same 3 days.
3. MGR1: R2, EMP1, file the same 3 days again.
**You should see:** 1: the three Present rows are **gone** (no record), not back to Absent; 2: EMP1 is **not listed** (nothing Absent); 3: filed (the cancelled request does not block).
**Why it matters:** cancelling an approved range does not put Absent back, so the several-people view cannot offer the person again. HR must file those days or the manager uses the one-person form.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C17. Weekly off from the employee's list, and from a shift's own list (DTC Ambala, Monday)
**Who:** HR (setup), MGR1, HR. **Setup:** two employees under MGR1 (TEST people): **TEST-A**: a Holiday List Assignment to a list with Monday as **Weekly Off**. **TEST-B**: no weekly off in the assignment, but his **Shift Type** has a **Holiday List** with that Monday as Weekly Off (Desk > `/app/shift-type` > the shift > field **Holiday List**; label not read, check on dev). Both Absent on D2 and D4, no record on the Monday D3.
1. File D2 to D4 for each; HR approves each.
2. Read the Monday's Attendance row for each. Read the month page weekly-off line for each (A3).
**You should see:** TEST-A: Monday untouched; the month page names the Monday as a weekly off (read its words on screen). TEST-B: **today the code writes Present on the Monday** (the approval reads only the employee's own list; the shift's list is not read) and the page does not call it a weekly off. That is a known risk, P2: AC-19 says no weekly off becomes Present.
**It is a Fail if (TEST-A):** the Monday becomes Present. **TEST-B is recorded, not a pass or fail of the build**: write what you saw. Proven by `test_a_weekly_off_that_only_the_shifts_list_names_is_not_written_as_present` (marked expected-failure).
**Why it matters:** at a tenant whose weekly off lives only on the shift (DTC Ambala is not that: it uses employee assignments), approval would pay a day off as Present. Not checked: whether any live tenant has that shape.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C18. The manager's filing window holds for a run
**Who:** MGR1, console. **Setup:** S3: **"How far back a manager can ask"** = 5; EMP1 Absent 9 days ago and 3 days ago (and the days between).
1. Call `raise_for_report` for EMP1, from 9 days ago to 7 days ago.
2. Call it for 3 days ago to today minus 1.
3. HR empties the box and repeats step 1. HR sets it to **0** and repeats step 2 with a day before today.
**You should see:** 1: **"This day is more than 5 working days old, so it is outside the filing window - ask HR to correct it. The oldest day you can file for is <date>, counted in <name of the holiday list>."**; 2: filed; 3: filed with the box empty; with **0**: **"Your organisation only lets a manager file for today. Ask HR to correct an earlier day."** The window is checked on the **first** day only.
**Put back:** empty the box.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C19. A joiner: the run starts before the joining day
**Who:** MGR1, console. **Setup:** TEST-Joiner (S5): Date of Joining = D3, Absent on D3 and D4.
1. Call `raise_for_report` for TEST-Joiner, `from_date` D1, `to_date` D4.
2. Call it with `from_date` D3.
**You should see:** 1: **"From date can not be less than employee's joining date"** (Frappe's own sentence), nothing filed; 2: filed.
**It is a Fail if:** a request is filed for days before the joining day.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C20. The last day may be today
**Who:** MGR1, console. **Setup:** EMP1 Absent yesterday and today (HR adds today's Absent row, or skip the Absent need: the one-person door does not need one).
1. Call `raise_for_report` for EMP1, `from_date` yesterday, `to_date` today.
**You should see:** filed (a day that has happened, including today, is allowed; tomorrow is not).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C21. Not the six reasons, or a half day, for a run
**Who:** MGR1, console. **Setup:** S2.
1. Call `raise_for_report` for D1 to D3 with `reason` "Other" (and words). Then "Forgot to Punch In". Then "Forgot to Punch Out". Then with `reason` "Marked Absent by Mistake" and `half_day: 1`.
2. Control: the same call for one day with reason "Other".
**You should see:** 1: each refused: **"Several days: only reasons that put a day right are offered. A reason that lowers a day, or needs its own words, or a half day, is for one day at a time."** Nothing filed. 2: accepted as today.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### C22. The one-person door is for direct reports only
**Who:** MGR1, console. **Setup:** S5 (TEST-Skip, TEST-Other).
1. Call `raise_for_report` for TEST-Skip (reports to EMP1), for TEST-Other (reports to MGR2), and for TEST-Left.
**You should see:** for the first two **"<name> does not report directly to you, so this is their own ..."** (the sentence continues; copy the full words you see into Notes); for the person who has left a refusal too (not an Active employee). Nothing filed.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---

## D. Reasons, the per-person box, and the "same reason" tick box

All in R4 as MGR1 with S2 and **First day D1, Last day D3**, EMP1 and EMP2 listed.

### D1. Six reasons, in order, nine for one day
1. With Last day D3 open the list **What went wrong?**. 2. Set Last day = First day and open the **one-person form** (R2) list.
**You should see:** 1: **Missed Punch Both Ways, Marked Absent by Mistake, Work From Home, On Duty, Field Work, Training**. 2: nine (the six plus **Forgot to Punch In, Forgot to Punch Out, Other**).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D2. The reason is one for the whole send
1. Choose **Training**. Tick EMP1 and EMP2.
**You should see:** one list for the whole send; nothing offers a different reason per person. (A person who needs another reason goes in a second send.) In Desk both requests say Training.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D3. A reason is required for each person; blanks do not count
1. Tick EMP1. Type only spaces (or Enter) in the box. 2. Type one word.
**You should see:** 1: still **"Add a reason to include Suresh."** and the bar says **"1 ticked, but no reason yet. Add a reason for each to include them."**; 2: the red line goes, the bar reads **"1 people ready ..."**.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D4. Five hundred characters at most
1. Paste 600 characters into the box. 2. Count what stays.
**You should see:** the box keeps **500** (the field stops at 500). In the console a direct row with 501 characters gets **"Not sent. Keep the reason to 500 characters."**
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D5. The same reason: (a) typing copies to every ticked box
1. Tick EMP1, type `Own words` in her box. Tick EMP2.
2. Tick **Use the same reason for everyone ticked**. Type `Reader was down` in **"Reason for everyone ticked"**.
**You should see:** the new box with the help **"It is copied into each ticked person's own box below, and into anyone you tick later. You can still change any one box. Every request keeps its own reason. HR and the person can read it. No health or family details."**; EMP1's `Own words` is **replaced** by `Reader was down` (as drawn), and EMP2's box has it too.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D6. (b) A person ticked later gets the copy only if their box is empty
1. Continue D5. Change EMP2's box to `Ravi was on site`. Tick a third person (the copy tick is on).
**You should see:** the third person's box already holds `Reader was down`; EMP2's `Ravi was on site` is not overwritten.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D7. (c) Editing the shared box again re-copies into every ticked box
1. Continue. Add a letter to the shared box.
**You should see:** every ticked person's box now holds the shared words, **replacing** EMP2's hand edit.
**Why it matters:** this is how v4 drew it; the manager must know a hand edit is lost when the shared box is touched again.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D8. (d) Unticking the copy box wipes nothing
1. Untick **Use the same reason for everyone ticked**.
**You should see:** the shared box goes away; every person's own box keeps its words.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D9. A one-by-one edit is what is sent
1. Copy on, shared `Reader was down`. Change EMP1's own box to `Reader down; Sahil on site`. Send, confirm.
2. HR: R9, each request's Explanation.
**You should see:** the confirm window lists each person with their own words; Desk: EMP1's request carries her edit, EMP2's carries the shared words, each followed by the line "One of 2 sent together." and the stamp.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D10. Blank lines inside the words
1. In EMP1's box type `First line`, Enter, Enter, `Second line`. Send two people. HR opens EMP1's request. Then EMP1 opens R7.
**You should see:** Desk: `First line` then **one** new line then `Second line` (blank lines gone), then the line "One of 2 sent together." (then the stamp). EMP1's card shows both lines.
**It is a Fail if:** the employee's card shows only "First line".
**Why it matters:** the card (and the notice) read up to the first blank line. For the **one-person** month form, a blank line is **not** collapsed: the employee sees only the first paragraph. Known defect, P3: `test_the_month_page_form_for_a_run_of_days_collapses_blank_lines_too` (expected failure). Try it too: R2, a 3-day request with a blank line in the words; the employee's card shows only the first paragraph.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D11. Words that look like code are shown as words
1. Type `<b>bold</b> & "quotes" <script>alert(1)</script>` in a person's box. Send. 2. Read it on: the confirm window, HR's card (R6), the employee's card (R7).
**You should see:** the exact characters as text everywhere; no bold, no pop-up.
**It is a Fail if:** markup runs or the text is cut at a symbol.
**Why it matters:** these words are written by a manager and read by HR and the employee.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D12. Empty words and a reason of nothing, direct to the server
**Who:** MGR1, console. **Setup:** S2.
1. Send one row (`send_bulk`) with `explanation` `"  "`, and another with `explanation` made of Enter characters only.
**You should see:** each row **"Not sent. Say why, so HR can decide. A reason is needed on every request."**; nothing filed.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### D13. Extra keys in a row change nothing
**Who:** MGR1, console. 1. Send one row with the five keys plus `half_day: 1`, `alvoraa_needs_confirm: 0`, `missing_time: "09:00"`.
**You should see:** filed as a plain request: in Desk **Half Day** not ticked, no missing time; HR can see nothing extra.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---

## E. The cap of 20, the rate limit

### E1. Twenty-one people ready: twenty go
**Who:** MGR1. **Path:** R4. **Setup:** 26 invented direct reports of MGR1, each Absent on D1. HR makes them in bulk: Desk > `/app/data-import` > **Add Data Import**: Document Type **Employee**, Import Type **Insert New Records**, file with 26 rows (first name, company, gender, date of birth, date of joining, status Active, **Reports To** = MGR1, Shift); then the same for **Attendance** (Employee, Attendance Date, Status = Absent, Shift). If dev cannot do this, **Blocked** (automated: the page test and `test_the_edges_of_the_rows_argument`).
1. First day = Last day = D1. Choose a reason. Tick 21 people, type a reason in each (use the copy tick box).
2. Read the bar. Click **Send 20 to HR**. Read the window's lines.
**You should see:** **"20 people ready"**, then **"HR decides each one. Your name goes on each."** and **"20 at most in one send. The first 20 go now; 1 stay here for the next send."**; button **"Send 20 to HR"**; the window **"Send 20 requests to HR?"** lists exactly 20 lines (the first 20 **in the order shown on the page**, not the order ticked).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### E2. After the send the extra one is still there
1. Continue: confirm. 2. Look at the 21st person.
**You should see:** banner **"20 of 20 sent to HR. HR will decide each one."**; the 21st is still ticked with their words; send again: 1 request (no "One of ... sent together." line in Desk).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### E3. The server refuses 21 rows
**Who:** MGR1, console. 1. Call `send_bulk` with 21 rows (any valid employees, the same day).
**You should see:** **REFUSED: 20 at most in one send.** and **nothing filed** (not even the first 20). With exactly 20 rows the call is accepted.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### E4. Bad shapes get a sentence, never a stack trace
**Who:** MGR1, console. 1. Call `send_bulk` with `rows` = `[]`, then `"not json"`, then `{"a":1}` (an object), then a list holding a string.
**You should see:** `[]` and an object: **"There is nothing to send. Tick at least one person and give a reason."**; `"not json"`: **"The people could not be read. Reload the page and try again."**; the string row: that row **"Not sent."** with a sentence. Never a Python error.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### E5. The eleventh send in an hour is refused
**Who:** MGR1, console. **Setup:** no other send by MGR1 in the last hour.
1. Run `for (let i = 1; i <= 11; i++) await gpFetch("alvoraa_portal.held_team.send_bulk", {rows: "[]"}).then(r => console.log(i, "OK"), e => console.log(i, e.message))` (put the line in an `async` function).
**You should see:** calls 1 to 10 answer **"There is nothing to send. Tick at least one person and give a reason."**; call 11 answers **"Too many sends. Please wait a while."**
**Put back:** the limit clears after an hour; do not run this on a manager who must send that hour.
**Why it matters:** one manager cannot file 500 requests in a minute.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### E6. The Held send has its own limit
**Who:** MGR1. **Setup:** E5 just done.
1. R5: send one held day the 086 way (or run E5's loop against `alvoraa_portal.held_team.send_held` with `rows: "[]"`).
**You should see:** the Held send is **not** refused after E5 (its own limit is 30 an hour); a Held send of 51 rows answers **"50 at most in one send."**
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---
## F. Partial failure and "One of N"

### F1. One person is refused, the rest go
**Who:** MGR1. **Path:** R4. **Setup:** S2, plus EMP3 whose Absent day is D1 and who **already has a Waiting request** for D1 (made after the page was opened: open R4 first, then HR/another session files it).
1. Tick EMP1, EMP2, EMP3 with a reason each. Send, confirm.
**You should see:** banner **"Sent 2 of 3 to HR. 1 not sent. The reason is on each one below."**; EMP3's row says **"Not sent. <sentence>"** (the sentence of C12, or **"Not sent. Already waiting with HR. Someone sent a request for this day a moment ago, so nothing more is needed."**); EMP3 stays ticked with her words; the button now reads **"Send 1 to HR"**.
**It is a Fail if:** all three were stopped, or EMP3 disappeared from the page.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### F2. A second send for the rest
1. Continue F1: untick EMP3 or fix her cause, then press the button again.
**You should see:** nobody is filed twice (EMP1 and EMP2 stay one request each in Desk).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### F3. "One of N" counts only the rows that were filed
1. Send three people where one is refused (F1). HR opens the two filed requests.
**You should see:** each Explanation in Desk ends with **"One of 2 sent together."** (the number sent in this send; read it against the three ticked and note what you see). A send of one person has **no** such line.
**Why it matters:** HR must see the real size of the group, and no stray line on a single request.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### F4. The employee never sees "One of N"
**Who:** EMP1 after a send of 2 or more (R7). 1. Open the day and read the card.
**You should see:** the manager's reason, but **not** the line "One of 2 sent together." (HR sees it in Desk; the employee must not learn who else was in the send).
**It is a Fail if:** the line shows on the employee's card.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### F5. Every refusal sentence, one by one
**Who:** MGR1, console, with `send_bulk` rows. For each, the row answer is **"Not sent. <sentence>"**:

| Cause | How to make it | Sentence you should see |
|---|---|---|
| No reason | `explanation` "" | "Not sent. Say why, so HR can decide. A reason is needed on every request." |
| 501 characters | a 501-letter string | "Not sent. Keep the reason to 500 characters." |
| Not a direct report | TEST-Skip | "Not sent. This person is not one of your direct reports." |
| Day not yet | to_date tomorrow | "Not sent. You cannot raise a correction for a day that has not happened yet." |
| Nothing Absent | a person with no Absent day in the range | "Not sent. There is nothing to fix for this person on these days." |
| Two rows for one person | same employee twice | the second: "Not sent. Already waiting with HR. Someone sent a request for this day a moment ago, so nothing more is needed." |

**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### F6. A manager's failure is never half a request
1. In Desk, after F1, open each request that exists and the list of Attendance Requests created in the last minute.
**You should see:** every request is complete (employee, dates, reason, Explanation, stamp). None is missing its reason, none is half-written.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---

## G. A lost answer, offline, a double press, paging

### G1. A double press sends once (several people)
**Who:** MGR1. **Path:** R4, two people ready.
1. Click **Send 2 to HR**. In the window click **Send** twice, fast. (Or press Enter twice.)
**You should see:** two requests in Desk (one per person), no more. The button is disabled while the send runs.
**It is a Fail if:** any person has two requests.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### G2. A double press sends once (month form)
**Who:** MGR1. **Path:** R2, EMP1, D1.
1. Click **Ask HR to fix 1 days** twice, fast.
**You should see:** one request. (Proven by a page test: the second press does nothing while the first runs.)
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### G3. The answer is lost on the several-people send
**Who:** MGR1, Chrome. **Setup:** R4 ready with 2 people.
1. Send. When the window shows, open Chrome's Developer tools (F12) > **Network** > pick **Offline** *after* clicking Send in the window. 2. Wait **15 seconds**. 3. Put the network back **Online**.
**You should see:** after 15 seconds the banner reads **"We did not get an answer from the office. Some requests may have gone through. Checking now, please do not send again."** Once online again, it checks by itself and the banner reads **"Checked with the office. 2 of 2 are now waiting with HR. 0 still ready."** (if the request did reach the server) and the two people drop off the list; if it did not reach, **"0 of 2 ... 2 still ready"** and they stay ticked. If the check also fails: **"We could not check. Reload the page to see which people are still listed before sending again."**
**It is a Fail if:** the page offers the same send again as if nothing happened, or sends it by itself.
**Why it matters:** a second send of a lost answer could double every request. The server also refuses it as a duplicate (G4).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### G4. The same send twice arrives (the lost answer was in fact sent)
**Who:** MGR1, console. 1. Call `send_bulk` with 2 rows. 2. Call the **same** payload again at once.
**You should see:** the second answers each row **"Not sent. Already waiting with HR. Someone sent a request for this day a moment ago, so nothing more is needed."** (or the sentence of C12); Desk shows 2 requests, not 4.
**Why it matters:** the retry after a lost answer must file nothing.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### G5. Offline before pressing
**Who:** MGR1, Chrome. 1. R4 ready. Go **Offline** (Network). 2. Click **Send**, confirm.
**You should see:** an error under the list at once (the browser has no network, so the answer cannot be lost); your list is **kept ticked** with the words. Write the exact words you see.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### G6. Offline on the month form, after the button is pressed
**Who:** MGR1. **Path:** R2. 1. Offline. 2. Click **Ask HR to fix 1 days**. 3. Wait 15 s. 4. Online, Reload.
**You should see:** a sentence beside the button after the press. **Known gap (P3):** the month form does not give the careful lost-answer wording of G3 (recorded as GAP lines by the page test). On Reload, look whether the request exists before pressing again; write what you saw.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### G7. The page lists 50 people, the rest on page two
**Who:** MGR1. **Path:** R4. **Setup:** 60 direct reports each Absent on D1 (E1's Data Import).
1. Read the list. Scroll to the bottom. 2. Look for **Show more**.
**You should see:** 50 people with a line that **more are waiting** and a way to load the next page; tick someone on page one, load page two, the page-one tick stays; page two's people can be ticked and sent in the same send (cap 20 still applies).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### G8. The cap of 20 counts across pages
1. Tick 12 on page one, 12 on page two. Read the bar.
**You should see:** **"20 people ready"** and **"20 at most in one send. The first 20 go now; 4 stay here for the next send."** (the first 20 in page order.)
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### G9. A person on page two is checked on the server, not the page
**Who:** MGR1, console. 1. Send a row for a person who is a direct report but beyond the 50 on page one.
**You should see:** accepted: the list is only a view; the check is the server's.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---

## H. The employee's view

How to reach the employee's own cards (**R7**): sign in as EMP1 at `https://ppj.dev.alvoraa.co/hrms-employee`. Left menu, under **Main**, click **Attendance**. Open the day by clicking its date in the month list.

### H1. The employee sees who asked, for each day
**Who:** EMP1. **Setup:** MGR1 filed D1 to D3 for her (I1).
1. Open D1, D2, D3 in turn (R7).
**You should see:** on **each** of the three days a card headed **"Your manager asked HR to change your attendance"**, the range (D1 to D3 and "3 days"), **"Vikram Yadav sent this on <date>."**, **"Absent to Present"** (or the new status), **"Reason: <words>"**, and while waiting **"HR decides this. Nothing on your days changes until then. You do not need to confirm it, and you will see the answer here."** Not only on the first day.
**It is a Fail if:** the middle day shows nothing.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### H2. The employee can ask HR a question about it
**Who:** EMP1, R7, a day with a manager's request.
1. On the card click **"Anything not right? Tell your HR."** 2. In the box **"What is not right?"** (marked Required; help **"Only HR will read this."**) type `I was on a visit that day`. 3. Click **"Send to HR"**.
**You should see:** **"Sent to HR. Your day stays as it is until HR decides."** HR gets a **ToDo** (one per HR user in the company) and a **bell** (R8). The manager does **not** see it.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### H3. The question twice
1. Click **Ask HR about this** again on the same card, send a second question.
**You should see:** **"You have already sent HR a message about this request."** and no second ToDo. With the box left empty the card says **"Write what is not right, so HR can look into it."**
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### H4. Nobody in HR to receive the question
**Who:** EMP1, in a company with **no** HR user in scope. **Setup:** a TEST company whose HR Managers/Users are disabled or none. If you cannot make this, **Blocked** (automated).
1. Ask HR about the day.
**You should see:** **"Nobody in HR can receive this message here. Please tell HR in person. ..."** (the sentence continues; copy it); nothing is created; the card does not claim a question was sent.
**It is a Fail if:** the page says "sent" while no ToDo exists.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### H5. Another person's day sheet is not readable
**Who:** EMP1, console. 1. Call `gpFetch("alvoraa_portal.punch_fix.day_sheet", {date:"<D1>"})`, then try `{date:"<D1>", employee:"<EMP2 id>"}`.
**You should see:** the call returns **only EMP1's own record**; the extra key is ignored (EMP2's day is never in the answer).
**It is a Fail if:** EMP2's data comes back.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### H6. The employee's own request, filed by herself, has no manager line
**Who:** EMP1. **Path:** R7. 1. Click the own-filing button on the day (read its label on screen) for a day. Pick a reason. Send.
**You should see:** her card has **no** "Your manager asked HR..." block and **no** "One of N". It works as before 096.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### H7. After HR decides, the employee sees the result
**Who:** EMP1 (R7), after HR's **Approve** or **Decline** (I1/I3).
**You should see:** approved: **"HR approved this on <date>."** and **"What changed: ... now show Present instead of Absent."**; declined: **"HR did not approve this. Your days stay as they are."** and **"Note from HR: <note>"**. A closed request refuses a question: **"This request is closed, so there is nothing to ask about."**
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---

## I. HR's side

How to reach HR's waiting corrections (**R6**): sign in as the HR user at `https://ppj.dev.alvoraa.co/hrms-employee`. Left menu, under **Main**, click **Attendance**. Find the section **Waiting for you** and the corrections list.

### I1. A range shows as one request that says it came from a manager
**Who:** HR. **Setup:** B1 or A1 done. 1. R6. 2. Open the request.
**You should see:** one request: employee, **D1 to D3**, the reason, the words, the stamp **"Raised by Vikram Yadav (PPJ-0049), their reporting manager, on behalf of the employee."** and, if from a send of 2 or more, **"One of 2 sent together."**
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### I2. Approve: day by day, never down
1. **Approve** the range of I1 (D1 to D3). 2. Desk: `/app/attendance`, filter Employee = EMP1, D1 to D3.
**You should see:** each day **Present** (or **Work From Home** / **On Duty**, matching the reason), one row per day; the days that were already Present are not touched. The request says **Approved**.
**It is a Fail if:** any day ends worse than before (Present to Absent or Half Day).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### I3. Decline
1. **Decline** a range with a note `Not enough evidence`. 2. Read the attendance rows.
**You should see:** nothing changed; the request says Declined with the note; the employee sees it (H7).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### I4. HR gets one ToDo and one bell per request (not per day)
1. After a range of 3 days is sent, in Desk open `/app/todo`, filter Reference Type = Attendance Request.
**You should see:** one ToDo per HR user in scope for the request, not three; the **Notifications** page (left menu, **Notifications**) lists one line for the request (the line reads "<name> sent HR a query about a request filed by <manager>." for an employee question).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### I5. AC-121: the count before payroll
**Who:** HR. **Path:** R6, the pre-payroll card at the top of the Attendance page (headed "<n> changes not yet confirmed this month"). **Setup:** 3 manager requests waiting in this calendar month and 1 own request waiting.
1. Open the pre-payroll view.
**You should see:** under the heading a line **"3 requests filed by managers are still waiting for HR this month."** (with one: **"1 request filed by a manager is still waiting for HR this month."**). A request from last month is not in this month's count.
**It is a Fail if:** manager requests are not counted, or last month's are.
**Why it matters:** payroll must not run while corrections are still waiting without HR knowing.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### I6. HR files the same on behalf (Desk)
**Who:** HR. **Path:** `https://ppj.dev.alvoraa.co/app/attendance-request/new`.
1. Employee = EMP1, From D1, To D3, Reason Marked Absent by Mistake. Save.
**You should see:** saved as an ordinary request; none of the manager rules (7 days, six reasons) apply in Desk: try 10 days and reason **Other**: both are saved.
**Why it matters:** the rules belong to the portal door only (Surbhi's decision).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### I7. The notice register (088)
1. Open the register (Org Settings or the Desk list `/app/punch-fix-notice`; ask SYS if it is on for the company).
**You should see:** a manager-raised range **is not** on the monthly notice list when it only restores a day (check against 088's rule); nothing from 096 breaks the list page.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---

## J. Security and privacy: every refusal is a "Fail if it works"

**Why this group matters (for all):** the manager's powers must stop at their own direct reports, their own company, and their own switch. A hole here shows one person's attendance to a person who must not see it.

### J1. Not a direct report (several-people send)
**Who:** MGR1, console. 1. Send one row for TEST-Skip, one for TEST-Other.
**You should see:** each row **"Not sent. This person is not one of your direct reports."** Nothing filed.
**It is a Fail if:** a request exists for either.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### J2. The manager of another company
**Who:** MGR-B (a manager in a **second** company; if none, make TEST-Other2 in company B reporting to MGR1: a misconfigured cross-company link). 1. MGR1 sends a row for the person in company B.
**You should see:** refused; the manager's list never shows people of company B.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### J3. A person who has left
**Who:** MGR1, console. **Setup:** TEST-Left (status Left, still points to MGR1).
1. Open R4 for D1. 2. Send a row for TEST-Left.
**You should see:** TEST-Left is **not listed**; the send answers a refusal; nothing filed.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### J4. A manager who has left, or lost the role
**Who:** TEST-MgrLeft. **Setup:** TEST-MgrLeft's Employee status = Left, user still enabled. 1. Sign in, R4.
**You should see:** a `send_bulk` call is refused with **"You cannot send for anybody. Your organisation may not let managers, or you may not be an active employee. Ask HR to fix these days."**; the list call lists no people.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### J5. The company switch is off
**Who:** HR/SYS then MGR1. **Path:** `https://ppj.dev.alvoraa.co/hrms-employee`, left menu **Management** > **Org Settings**, box **"Let a manager ask for a day to be fixed for their team"**.
1. Untick the box for the company. Save. 2. MGR1: reload R2 and R4. 3. MGR1 console: call `raise_for_report` and `send_bulk`.
**You should see:** 2: no **Ask HR to fix** controls, no several-people view; 3: `send_bulk` is refused with **"You cannot send for anybody. Your organisation may not let managers, or you may not be an active employee. Ask HR to fix these days."**; `raise_for_report` is refused too (write its sentence). **Put back:** tick it again.
**It is a Fail if:** a request is filed with the switch off.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### J6. The filing window is measured on the first day (see C18)
Run C18 as the security case: an old day must not be filed by a manager by hiding it in a range that starts inside the window.
1. Window 5. Call `raise_for_report` from 9 days ago to today minus 1 (a range that **starts** outside).
**You should see:** refused with **"This day is more than 5 working days old, so it is outside the filing window - ask HR to correct it. ..."** (checked on the first day).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### J7. A manager cannot read the employee's question
**Who:** MGR1. 1. After H2, open R2 for EMP1's day and R6 as far as MGR1 can. 2. Console: `frappe`-style reads: `gpFetch("frappe.client.get_list", {doctype:"ToDo", filters:{}})`.
**You should see:** nothing of the employee's words; the ToDo list shows only MGR1's own ToDos.
**Why it matters:** the employee may be asking HR about their own manager.
**It is a Fail if:** the question text can be read by the manager, or the ToDo is owned by the manager.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### J8. The REST insert keeps the Confirm rule (D-2)
**Who:** EMP1, console. 1. POST straight to the REST door: `fetch("/api/resource/Attendance Request", {method:"POST", headers:{"Content-Type":"application/json", "X-Frappe-CSRF-Token": frappe.csrf_token}, body: JSON.stringify({employee:"<EMP1 id>", from_date:"<D1>", to_date:"<D1>", reason:"Marked Absent by Mistake", alvoraa_missing_time:"09:00", alvoraa_needs_confirm:0})}).then(r => r.text()).then(console.log)`.
**You should see:** if filed, the saved request still carries **"needs Confirm"** (the key is set back); nothing the employee types turns Confirm off.
**It is a Fail if:** a request is saved with the Confirm field off.
**Why it matters:** an employee who tries to switch off the check on their own request.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### J9. Not signed in, wrong method, no CSRF
**Who:** nobody signed in, then MGR1. 1. In a private window open `https://ppj.dev.alvoraa.co/api/method/alvoraa_portal.held_team.send_bulk`. 2. As MGR1 open `.../api/method/alvoraa_portal.held_team.bulk_days?...` by typing it in the address bar (a GET). 3. As MGR1 in the console POST `send_bulk` **without** the CSRF token header.
**You should see:** 1: refused, a "Not permitted" or sign-in page; 2: `bulk_days` answers (it is a read: GET is allowed) but `send_bulk` by GET answers **"Method not allowed"** (405) or a refusal; 3: the call is refused (CSRF).
**It is a Fail if:** a GET filed anything.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### J10. No pay figure in any manager-visible sentence
1. Read every refusal sentence you saw in C and F.
**You should see:** none holds an amount, a salary, a slip number or an account number. (The paid-month sentence names only the date.)
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### J11. The log line carries no reason words
**Who:** SYS, a person with server access (ask; do not do on dev yourself). 1. Ask the SYS to read the security log line after H2.
**You should see:** a line naming who asked about which request, with **no** words of the question.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### J12. A role taken away in the middle
**Who:** MGR1. 1. Open R4 and tick someone. 2. HR removes MGR1's Employee login role (or disables the user). 3. MGR1 presses Send.
**You should see:** the send is refused (a sentence, or the sign-in page); nothing filed.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---

## K. The older features that share this code

### K1. 086: the Held view still sends 50 at a time
**Who:** MGR1. **Path:** R5 (**Held** view). **Setup:** Held days (C8).
1. Pick a held day, give the time, send.
**You should see:** works as before. A 51-row call refuses with **"50 at most in one send."** (E6).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### K2. 087: a punch fix still needs the employee's Confirm
**Who:** MGR1 then EMP1. 1. MGR1 raises a request **with a missing time** (the one-person form, with a time). 2. EMP1 opens the day.
**You should see:** EMP1 is asked to **Confirm** before HR can decide; the request is **not** Approvable until she does.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### K3. 060: single filing, one day
**Who:** MGR1. 1. R2, one day, Last day left alone, reason **Other** with words.
**You should see:** filed as before 096 (nine reasons, any single day).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### K4. The employee files for herself
**Who:** EMP1. 1. H6.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### K5. HR files in Desk
**Who:** HR. 1. I6.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### K6. The monthly limit of requests for an employee
**Who:** EMP1. **Setup:** S3 limit 2.
1. File two own requests. File a third.
**You should see:** the third is refused with **"You have used the 2 requests a month the organisation allows ..."**; manager-filed requests count for the month of the first day (C4).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---

## L. Extra edge cases found while reading the code

### L1. The manager is also the employee's HR
1. A user who is both MGR1 and an HR User raises a request for EMP1; then HR-decides it.
**You should see:** the Raiser cannot decide their own request (the decision belongs to a different person); the approve button is not offered to the raiser.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### L2. An employee with no reporting manager
1. TEST-NoMgr with an empty Reports To. 2. Nobody can raise for them; HR can.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### L3. A circular reporting line (A reports to B, B to A)
1. MGR1 reports to EMP1 and EMP1 to MGR1 (HR sets it; Desk may refuse; if so, Blocked).
**You should see:** each can raise only for a **direct** report; no skip-level chain is followed; no loop.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### L4. The same person twice in the list (two managers)
Not possible: an employee has one **Reports To**. Mark Pass when Desk shows one field only.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### L5. A re-hired employee reusing an old id
1. An Employee record with status **Active** and the same name as an earlier **Left** one (a new id).
**You should see:** old requests stay with the old id; the new person starts clean.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### L6. A time-zone edge
1. File at 23:55 and at 00:05 IST for "yesterday" and "today".
**You should see:** "today" is the company's day (the site's time zone), not the browser's; the future-day refusal flips at midnight of the site.
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### L7. Two managers of the HR side decide at the same time
1. Two HR users open the same request; both press **Approve**.
**You should see:** one succeeds; the other sees **"already decided"** (no double write; one Present row per day).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

### L8. A one-person form and a several-people send for the same person, at once
**Who:** MGR1 in two browser windows. 1. Window 1: R2 for EMP1 D1 (do not press yet). Window 2: R4 EMP1 D1 (do not press). 2. Press both as close as you can.
**You should see:** exactly **one** request. **Known defect (P2):** the one-person form does not take the same lock as the several-people send, so two can be filed. Automated: `test_a_one_person_filing_and_a_several_people_send_for_the_same_person_file_one_request` (expected failure). Write what you saw (two is the defect).
**Result:** [ ] Not run [ ] Pass [ ] Fail [ ] Blocked. Notes: ________

---
## M. Traceability: every requirement to a case and to the automated proof

Automated proof names: **B** = `test_bulk_fix_096.py` (builder), **Q** = `test_bulk_fix_096_qa.py`, **E** = `test_bulk_fix_096_edges.py` (round 3), **D** = `portal_bulk_fix_096_test.js` (builder DOM), **D2** = `portal_bulk_fix_096_qa_test.js` (includes the round 3 month-page section). Test names are in `04-test-report.md` (coverage table) and the round 3 section. "Manual only" says why. The spec's exact words were written before three review rounds; **where a spec sentence and the code differ, this document follows the code at `0ed4b19a`.**

| Requirement | Cases | Automated proof |
|---|---|---|
| AC-1 to 6, 9, 12 Last day box, limits, words | A1 to A7, C1 to C3 | D; D2 (round 3 month form) |
| AC-7 double press (month form) | A8, G2 | D2 round 3 |
| AC-8 sent banner, AC-10 overlap told, AC-11 offline | A5, A9 to A12, G5, G6 | D2 round 3; the wording gaps are GAP lines (known, P3) |
| AC-13, 14, 16, 17, 18, 20, 21, 22 range rules | C1 to C16, C19 to C21 | B `TestRangeRules`; E (month end, year end, joiner, cancelled) |
| AC-15 filing window | A15, C18, J6 | Q `TestTheFilingWindow` |
| AC-19 approval day by day, AC-4 weekly off | C9 to C11, C17, I2 | Q `TestApprovingARange`; E `TestWhereTheWeeklyOffComesFrom` (shift-list shape: **expected failure, defect**) |
| AC-23, 55, 96, 97 who may ask | C22, J1 to J5, J12 | B, Q |
| AC-24 reason, blank lines | D3, D4, D10, D12 | B, Q; E `TestTheWordsAreKeptWhole` (month form: **expected failure, defect**) |
| AC-25 to 30 the list | B3, B16, C14, C16 | B `TestTheList`; E (cancelled) |
| AC-31 paging | G7 to G9 | E `TestThePagesOfTheList` |
| AC-32, 66 never cached | J9 | B source check; Q headers |
| AC-33 to 38, 41 to 46 several-people view | B1 to B16, D1 to D9 | D |
| AC-39, 53 cap of 20 | E1 to E4, G8 | B, Q, D2 |
| AC-40, 101 nothing stored | B10 | D, D2 (logout-Back by hand: B10) |
| AC-47 to 49 offline, lost answer, double press | G1, G3 to G5 | D2 (lost answer wording is the build's, not the spec's) |
| AC-51 GET, guest, CSRF | J9 | Q `TestTheDoorsOverHttp` |
| AC-52 11th send, AC-68 limits pinned | E5, E6 | Q, B |
| AC-54 extra keys | D13 | B |
| AC-56, 57, 59 per row | F1, F5 | B |
| AC-58 every row held to the rules | F5, C-group by console | Q `TestEveryRowIsHeldToTheRules` |
| AC-60 lock, AC-61 replay | F2, G4, L8 | B (sequential); E race test (one person form vs send: **expected failure, defect**) |
| AC-62, 63 One of N, response keys | B7, B8, F3, F4 | B, Q |
| AC-64, 99 log and Error Log carry no words | J10, J11 | B, Q; E `test_the_security_log_line_...` (reads the real log file) |
| AC-65, 67, 103 size, volume | not a case | measured numbers in `04-test-report.md`; manual only: needs a dev copy at volume |
| AC-69 to 73 held view | A14, B15, C8, K1 | B, D |
| AC-74 to 78, 88 no Confirm / D-2 | J8, K2 | B, Q, D |
| AC-79 to 87 employee view | H1, H7, F4 | B, D; slip line unit-tested only |
| AC-90 day sheet own record | H5 | E `TestTheDaySheetIsOwnRecordOnly` |
| AC-91 to 94 HR card | I1 to I4 | D |
| AC-95 manager cannot edit or delete | J (console: try `frappe.client.set_value` on the request) | Q |
| AC-98 no new field, DocType | not a case | one-time diff check, not a standing test |
| AC-100 payload | G1 | D |
| AC-102 audit | I1 | B partly |
| AC-104 release checks | not a case | manual only: release step, not a test |
| AC-105 cancel effect | C16 | Q records; E `TestACancelledRange` |
| AC-106 phone, a11y | **no case**: needs a real phone | manual only: needs a device. Gap, P3 |
| AC-107 Hindi | not built (accepted) | none |
| AC-108 nothing new on a worker's phone | H6 | D |
| AC-109 to 114 ask HR | H2 to H4, J7 | B `TestAskHr`, D |
| AC-115, 116 HR sees it, bell | H2, I4 | B |
| AC-118 private to HR | J7 | B, Q |
| AC-119 security.log line | J11 | E (reads the log file) |
| AC-120 no counts of queries | J7 | E `test_nothing_the_manager_or_hr_can_read_carries_a_count_of_queries` |
| AC-121 HR count before payroll | I5 | B `TestHrCount` |
| SEC-1 to SEC-9 | J-group | rows above |
| PRIV-1 to PRIV-4 | D11, H2, J7, J10, J11 | rows above. PRIV-5 (monthly notice) is **not built**; I7 only checks the list still loads |
| OPS items | not cases | measured or release steps in `04-test-report.md` |

**Not covered by any case or test (be honest):** a real phone at 360 px (AC-106); Hindi (AC-107); volume of 50 people by 7 days on a copy of real data (AC-65); a released image (AC-104); two true parallel sends from two browsers (L8 does it by hand); a live tenant that keeps its weekly off only on the shift (C17 shows the risk, nobody has checked whether one exists).

## N. Summary of what this document found (for the person who signs it off)

1. **P2: approval ignores a weekly off named only by the shift's holiday list** (C17). Test: E `test_a_weekly_off_that_only_the_shifts_list_names_is_not_written_as_present` (expected failure).
2. **P2: the one-person form takes no lock, so it can race the several-people send** (L8). Test: E `test_a_one_person_filing_and_a_several_people_send_for_the_same_person_file_one_request` (expected failure).
3. **P3: the month-page form keeps blank lines in the words, so the employee sees only the first paragraph** (D10). Test: E `test_the_month_page_form_for_a_run_of_days_collapses_blank_lines_too` (expected failure).
4. **P3: the month page and Whole team form lack the spec's offline and lost-answer wording** (A11, A12, G6). D2 GAP lines.
5. **P4: the success shows as a toast, not a banner** (A5).

## Dev run, 4 Dec 2026 (ppj.dev.alvoraa.co, origin/dev 0ed4b19a)

Run by Claude in Chrome, signed in as **Kamal Gupta (PPJ-0001, owner)**: he was the session already open, and he has 15 direct reports. Vikram Yadav was not used because that needs his password. portal.js served with `?v=1796389541.0` and has the new screen (checked `bkSend` exists).

| What | Result | What was seen |
|---|---|---|
| Whole team → **Fix for several people** opens | Pass | Heading "Ask HR to fix the same days for several people"; "15 people are not listed: they have nothing to fix on these days." for 3 Dec (direct reports only) |
| 9-day range (25 Nov to 3 Dec) refused on screen | Pass | "7 days at most in one request. The last day you can pick is Tue 1 Dec 2026. For more days, send a second request." |
| Last day in the future (5 Dec) refused on screen | Pass | "You cannot raise a correction for a day that has not happened yet" |
| Only six reasons offered | Pass | Work From Home, On Duty, Missed Punch Both Ways, Marked Absent by Mistake, Field Work, Training |
| Reason's own result (review fix) | Pass | "The day would be marked Work From Home." |
| Tick with no reason | Pass | "Add a reason to include Ankit."; button "Send 0 to HR" |
| Real send, 2 people, 1 to 2 Dec, own words each | Pass | Confirm box listed both with their own words; after send both rows "Waiting for HR". Server: HR-ARQ-26-12-00015 (Ankit Sodhi) and HR-ARQ-26-12-00014 (Gurpreet Dhillon), Work From Home, 1-2 Dec, own words + "One of 2 sent together." + "Raised by Kamal Gupta (PPJ-0001), their reporting manager, on behalf of the employee.", `alvoraa_needs_confirm` 0, Waiting |
| Server: 21 rows | Pass | HTTP 417, "20 at most in one send." |
| Server: six bad rows in one send | Pass | sent 0, not_sent 6: overlap ("Already waiting with HR..."), not a direct report ("Not sent. This person is not one of your direct reports."), 9 days, future day, reason "Other", empty reason — each its own sentence |
| Server: GET | Pass | HTTP 403, nothing filed |
| Server: POST without CSRF token | Pass | HTTP 400 CSRFTokenError, nothing filed |

**Minor wording seen:** the bottom bar says "1 people ready" (should be "1 person ready"). A row already waiting says "Already waiting with HR for Tue 1 Dec 2026" though the request covers 1 to 2 Dec.

**Not run on dev:** the employee view (group H) and the HR side (group I) need the employee's and an HR user's login; the month-page form (group A); paging, lost answer, offline (group G, proven in DOM tests); the 10-an-hour limit (would use up Kamal's sends; proven over HTTP locally).

**Left on dev, needs HR:** HR-ARQ-26-12-00014 and HR-ARQ-26-12-00015 are test requests ("QA test 096 ... please ignore"). A manager cannot take back a request (086 rule), and Kamal cannot decide his own filing, so an HR user other than Kamal should **Decline** both. Do not approve them.

**Done 6 Dec 2026:** both declined as Administrator through `attendance_correction.decide` (approve 0), with the note "Test request from the 4 Dec 2026 QA run of slice 096. Not a real request, so declined." Afterwards: status Declined, decided as HR, still a draft, no Attendance row linked. Email is muted on ppj.dev, so nothing was sent.

## Fix-round checks, 6 Dec 2026 (ppj.dev on `dev-5421885`, production on `prod-e33c879`)

The two P2 fixes in 54218858 (section N, items 1 and 2: cases C17 and L8), checked after the 5 Dec release. Every ppj.dev write below ran inside one database transaction and was **rolled back**: afterwards no test request existed and every value was back to what it was.

| What | Result | What was seen |
|---|---|---|
| Weekly off named only on the shift's list, one-day request | Pass | Setup, for the test only: PPJ Head Office Shift given the "Delhi Store Holiday List - Off Monday" list; HR-EMP-00004's own list keeps Mon 30 Nov as a working day, stored Absent. Stock hrms `get_attendance_warnings` said "Attendance already marked, Overwrite"; ours said "Holiday, Skip", and saving the request was refused ("No attendance records to create": Holiday, Skip). |
| Same, a 30 Nov to 1 Dec request approved | Pass | 30 Nov stayed Absent with the message "Attendance not submitted for 30-11-2026 as it is a Holiday."; 1 Dec became Present, linked to the request. Stock `should_mark_attendance` returned True for 30 Nov, so the check could fail. |
| One-person filing waits for a several-people send (Employee lock first) | Pass | Three connections at once as Kamal, for 4 Dec, after a warm-up (the first call takes about 8 s to load). Connection A held PPJ-0257's Employee lock for 15 s, as `send_bulk` does. A one-person filing for PPJ-0185 went through in 0.3 s; the same filing for PPJ-0257 waited, and went through at 15.3 s, 0.2 s after A let go. |
| Not shown on dev | Gap | The waiting filing then refusing because it sees the first one's saved request. That needs a real saved request; `test_bulk_fix_096_edges.TestTheOnePersonFormAgainstTheSend` proves it locally. |
| Production, read-only | Pass | All five app containers run `prod-e33c879`; `attendance_correction.py`, `held_team.py` and `overrides/attendance_request.py` match `main` byte for byte; the served `portal.js` on dtc and grace matches `main`. No Error Log entry from these files on any of the 7 sites since the deploy. The three requests approved there since (2 DTC, 1 Grace) were on working days, so the weekly-off skip has not yet met a real case. |

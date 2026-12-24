#!/usr/bin/env node
/**
 * Run the portal's jsdom tests, and say plainly which ones did not run.
 *
 * Slice 034 / ALV-111. Five tests under alvoraa_portal/tests/ load the real
 * rendered page in jsdom and click it. None of them had ever run: jsdom was not
 * installed anywhere, so every one of them stopped at
 * "Cannot find module 'jsdom'" and nobody saw it. jsdom is now a pinned
 * devDependency in the repository's package.json and these run in CI.
 *
 * **Slice 045, Wave 4: the SKIP map is empty, and the three that had never run
 * now do.** 045 AC-62 to AC-64.
 *
 * The comment this file used to carry said the three skipped tests were "about
 * the Growth screens, which Wave 3 rebuilds". **That was wrong twice over:**
 * Growth is Wave 4's, not Wave 3's, and the reason they were skipped was not
 * the wave but a missing fixture. What happened to each:
 *
 *   portal_tree_test.js      and portal_redesign_test.js needed a
 *   portal_redesign_test.js  `get_performance_tree` payload as argv[3]. There
 *                            is one now - `alvoraa_portal/tests/fixtures/
 *                            performance_tree.json`, captured from a real call
 *                            with every name replaced, by
 *                            `alvoraa_portal.tests.make_performance_tree_fixture`.
 *                            Both run here, with the page and the fixture.
 *   portal_appraisal_test.js drove #panel-appraisals, a panel the page has not
 *                            had for a long time. It is REPLACED by
 *                            next_growth_team_test.js, which drives the Growth
 *                            panel that exists - AC-64's first option. The
 *                            commit that did it says why.
 *
 * **Two things the newly-running tests found, which is the argument against
 * skipping in the first place.** The filter popover on the Objectives screen
 * was never portaled out of the sticky control bar, so it painted underneath
 * the sidebar - the CSS comment beside it had said for months that it could
 * not live there. And two blocks of `portal_redesign_test.js` were written
 * against controls the page had replaced, so they crashed rather than failed.
 * A skipped test is not coverage; it is a question nobody is asking.
 *
 * The lists are checked, not trusted: if a test appears, disappears or is
 * renamed, this script fails rather than quietly running less. The expected
 * count is asserted too (AC-64), so a fourth cannot go missing unnoticed.
 */
const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const DIR = path.join(__dirname, "..", "alvoraa_portal", "tests");
const PAGE = path.join(__dirname, "..", "alvoraa_portal", "alvoraa_portal",
                       "www", "hrms-employee.html");
const TREE_FIXTURE = path.join(__dirname, "..", "alvoraa_portal", "alvoraa_portal",
                               "tests", "fixtures", "performance_tree.json");

/* Each entry is the file and the arguments it needs. Two of them take the page
   and a payload; the rest find the page themselves. */
const RUN = [
  /* Slice 082: the public event form's script - what Send posts, every
     failure keeps the answers, the organiser's QR dialog. Reads its two
     server-rendered pages from tests/fixtures. */
  { file: "event_form_082_dom_test.js" },
  { file: "people_trends_090_dom_test.js" },
  { file: "people_trends_090_gaps_dom_test.js" },
  { file: "portal_dom_test.js" },
  { file: "portal_notes_test.js" },
  { file: "next_frame_test.js" },
  { file: "next_panels_test.js" },
  /* Slice 043, Wave 3: the Time and Pay panels. */
  { file: "next_time_pay_test.js" },
  /* Slice 045, Wave 4: the Growth and Team panels. Replaces
     portal_appraisal_test.js, which drove a panel the page no longer has. */
  { file: "next_growth_team_test.js" },
  /* Slice 051: the salary drawer on the EXISTING portal - both pay figures,
     the year so far, and the Why? behind a deduction. */
  { file: "portal_salary_test.js", args: [PAGE] },
  /* Slice 060: which endpoint "Ask HR to fix this day" sends to. A
     manager's on-behalf request went to the caller's own endpoint and
     came back 403; nothing in the suite noticed, because the arguments
     were right and only the method was wrong. */
  { file: "portal_correction_test.js", args: [PAGE] },
  /* Slice 089: the leaver report - the icon only when the server says so, a
     real dialog, what Send posts, every failure keeps the date, the personal
     card draws only the keys it was sent, the Administrator card's Save. */
  { file: "portal_leaver_report_089_test.js", args: [PAGE] },
  /* Slice 100, Part B: the two visibility cards, the Private tag and the warning panel. */
  { file: "portal_visibility_100_test.js", args: [PAGE] },
  /* Slice 100 re-verify: the hire dialog (linkItNow) - AC-8, AC-14, AC-15. */
  { file: "joiner_dialog_100_test.js" },
  /* Slice 182: the joiner form's banner, state lines, Issue dialog and the
     wrong-number confirm and result screens. */
  { file: "joiner_login_182_test.js" },
  /* Slice 063: the Paid Leaves card, the leave list, Cancel and the Apply
     pop-up at a company whose pay rule set is on, against prototype v3. */
  { file: "portal_leave_063_test.js", args: [PAGE] },
  /* Slice 045, Wave 4: the two that needed a get_performance_tree payload. */
  { file: "portal_tree_test.js", args: [PAGE, TREE_FIXTURE] },
  { file: "portal_redesign_test.js", args: [PAGE, TREE_FIXTURE] },
  /* Slice 064: the Positions chart, the delete dialog and the seat and
     people trays. The checks live in scripts/check_positions_tree.js;
     this runs them in CI so a bad merge that drops one fails here. */
  { file: "portal_positions_test.js" },
  /* Slice 069: the wall chart - nothing private reaches paper, with the HR
     copy off and on; every seat and name prints; the panel makes no server
     call; the page size and title are set for the print and taken away. */
  { file: "portal_wall_chart_test.js" },
  /* Slice 070 (ALV-217): every wait ends at 15 s, the honest leave send and
     its check before a resend, one date format, Weekly off. Waits 16 s once,
     for OPS-S4's slow answers. */
  { file: "portal_phone_070_test.js", args: [PAGE] },
  /* Slice 095: advances and loans - the request page's cost line, the closed-choice words, what Send
     posts, and that a typed reason is text. The browser's copy of the EMI formula is fed the server's cases. */
  { file: "portal_advance_095_test.js", args: [PAGE] },
  /* Slice 174: the employee card for an old loan or advance (chip, months still to come, the bottom note). */
  { file: "portal_advance_opening_174_test.js", args: [PAGE] },
  /* Slice 175: the employee's card in each payout state, and the Accept sheet's first-month sentence. */
  { file: "portal_advance_payout_175_test.js", args: [PAGE] },
  { file: "desk_advance_095_test.js" },
  /* Slice 188 (AC-87): the Desk reprocess dialog and the "Nothing has changed" message name the waive-offs kept. */
  { file: "desk_reprocess_waiver_188_test.js" },
  /* ALV-659: the employee's card after HR changed the monthly amount (only the months from the change on, the odd
     last month), and the Desk "Change monthly amount" dialog (refusal text shown, button re-enabled, plain words). */
  { file: "portal_advance_change_659_test.js", args: [PAGE] },
  { file: "change_dialog_659_test.js" },
  /* Slice 066: a grooming call with no answer says "try again" - after 070
     changed lost calls to carry `kind`, gmIsNet had stopped seeing them. */
  { file: "portal_grooming_066_test.js", args: [PAGE] },
  /* Slice 180: the grooming card on a person's card (one state each, id-only match, late reply, escaping,
     what Mark/Undo/Raise send, where the keyboard goes) and Find a person on Team View. */
  { file: "portal_grooming_card_180_test.js", args: [PAGE] },
  /* ALV-222: the sign-out is on the bar, says "Sign out", is 44px, is not back
     inside the dropdown, and ALV-213's account menu still has its own. A gate
     for slice 062: an installed icon on a shared handset with no findable way
     out lands the next person on the last person's record. */
  { file: "portal_signout_222_test.js", args: [PAGE] },
  /* Slice 187: Home inside the phone app's My HR draws no Check In/Out, only a line to the app; no marker, no change;
     the preview Home's own Check In button is pinned so a swap forces the hide to follow. */
  { file: "portal_my_hr_187_test.js", args: [PAGE] },
  /* Slice 193: with the new app's user-agent token the portal hides its own bar, Sign out, My Account, Log out and Check In
     and says where Check in is; without it, every old word draws as before (AC-15, AC-17). */
  { file: "portal_my_hr_193_test.js", args: [PAGE] },
  { file: "portal_my_hr_193_independent_test.js", args: [PAGE] },
  /* Slice 187 (AC-92): an ended session sends the worker to sign in (the closed screen's address inside the app);
     an ordinary refusal does not leave the page. Both api() and gpFetch(). */
  { file: "portal_session_ended_187_test.js", args: [PAGE] },
  /* The sidebar starts pinned open unless the person unpinned it (22 Nov 2026). */
  { file: "portal_sidebar_pinned_test.js" },
  // Slice 088: HR's change-notice card, the A4 print preview and the record
  // dialog. It asserts the PAYLOAD each button sends, not the HTML it draws.
  { file: "portal_register_notice_088_test.js" },
  /* Slice 086: the Held view - what Send posts, what a refusal keeps, nothing stored. */
  { file: "portal_held_team_086_test.js", args: [PAGE] },
  /* ALV-637: ?held=team opens the Held view; bad values open Home; the address loses the query. */
  { file: "portal_held_link_637_test.js", args: [PAGE] },
  { file: "portal_held_months_104_test.js", args: [PAGE] },
  /* Slice 096: the Last day box, the several-people view, the employee's block and link, HR's count and query line. */
  { file: "portal_bulk_fix_096_test.js", args: [PAGE] },
  /* Slice 096, test round: 51 ticked sends 50, two quick presses make one POST, offline sends nothing, a refusal keeps
     the words, a lost or hanging answer is checked and never re-sent. */
  { file: "portal_bulk_fix_096_qa_test.js", args: [PAGE] },
  /* Slice 191 (ALV-745): the line and the "I told {first name} in person." box on the day form, the missing-scan
     form and the Whole team row form; never pre-ticked; what is sent; the refusal kept inside the form; the
     several-days toast unchanged. */
  { file: "portal_acting_191_test.js", args: [PAGE] },
  /* Slice alv-punchfix-simplify (ALV-490): the day panel, "Add missing time",
     short days with two times, and what each button sends. */
  { file: "portal_punchfix_simplify_test.js", args: [PAGE] },
  { file: "portal_punchfix_simplify_qa_test.js", args: [PAGE] },
  /* ALV-490 release 2: the 12/24-hour switch and the time helper, the manager's month panel,
     and ALV-507 to ALV-511. */
  { file: "portal_punchfix_release2_test.js", args: [PAGE] },
  { file: "portal_punchfix_release2_qa_test.js", args: [PAGE] },
  /* ALV-770 (slice 203): a day with no scan takes two times - what the page sends, the window, the 12-hour clock, a refusal. */
  { file: "portal_no_punch_alv770_test.js", args: [PAGE] },
  { file: "portal_no_punch_alv770_qa_test.js", args: [PAGE] },
  { file: "portal_away_times_789_test.js", args: [PAGE] },
  { file: "portal_away_times_789_qa_test.js", args: [PAGE] },
  /* Slice 076, Part A: Home's Pending and Notices cards, the leave sheet, the
     bell's number, the grid reflow. Oldest first across kinds; the card's
     "N unread" is the bell's number; nothing a person wrote becomes an
     element; no "Send a notice" button before Part B. */
  { file: "portal_home_076_test.js", args: [PAGE] },
  /* ALV-743: a manager opening a KPI update to approve it gets the review screen, not the owner's entry form. */
  { file: "portal_kpi_review_743_test.js", args: [PAGE] },
  { file: "portal_joiners_189_test.js", args: [PAGE] },
  /* Slice 175, Option A: HR's loan reminders on Pending for you, the tap that opens the request on the Desk, and
     the CXO count row. */
  { file: "portal_loan_reminders_175_test.js", args: [PAGE] },
  /* Slice 176: goal check-ins. The form, the gaps, the send, the phone draft, hostile words drawn as text, the Home
     card and the HR link, and the old one-goal modal being gone. */
  { file: "portal_goal_checkins_176_test.js", args: [PAGE] },
  /* Slice 076, Part B: Send a notice - for holders only, the confirm above
     25, the 5-a-day screen, errors at the field, "It may have gone through",
     Notices I sent with Cancel, and the holders list. */
  { file: "portal_notices_send_076_test.js", args: [PAGE] },
  /* Slice 076, Part C: the expense sheet (what Approve and Send decline
     send, the server's refusal in its own words), "Declined: <reason>" on
     the employee's claim, the Birthdays card, My profile's tick and the
     organisation switch that asks before switching off. */
  { file: "portal_expense_birthdays_076_test.js", args: [PAGE] },
  /* Slice 078: My profile (the privacy notice BEFORE the control, and the two
     surfaces it has to name - appraisals and emails), what the upload sends,
     a lost answer that keeps what was typed, the ONE mini profile and its
     field list, Escape closing the enlargement before the drawer, no
     photograph meaning no button, and the settings card whose Cancel writes
     nothing and whose picker offers the safe allow-list only. */
  { file: "portal_faces_078_test.js", args: [PAGE] },
  /* Slice 079: My profile's "Needed" marks and the save that still goes
     through, the two columns in source order, and the settings card's fourth
     picker - which offers the six details the code allows rather than the
     sixteen the prototype drew, and saves what is asked before what is
     compulsory. */
  { file: "portal_joiner_079_test.js", args: [PAGE] },
  /* ALV-288: the address says which screen you are on. A click and a route from
     code both write it, a fresh page at #att-record comes back to Attendance
     Record, Back and Forward move between screens - and, the one that matters,
     a plain employee typing #org-settings gets Home silently, because all 23
     panels are in everybody's page and only the sidebar has ever kept one out
     of reach. */
  { file: "portal_routing_288_test.js", args: [PAGE] },
  { file: "portal_safari_tab_802_test.js", args: [PAGE] },
  /* Slice 083: the notifications page, the bell on a laptop and the one number.
     The page's address (a VISIBLE nav item, or reload drops to Home), the badge
     being work owed plus unread notices and written in exactly one place, the
     chips sending nothing, five rows per group with the TRUE total, tapping
     work owed writing nothing, "Mark all as read" being a POST in the notices
     group only, and no timer and no client storage. */
  { file: "portal_notifications_083_test.js", args: [PAGE] },
  { file: "portal_approvals_099_test.js", args: [PAGE] },
  { file: "portal_levels_177_test.js", args: [PAGE] },
  /* Slice 178: the screens of KRA-anchored scoring - the Goals page by area, the area guide, the add-a-measure dialog,
     the approval card, HR's ready list and the check-in history header. */
  { file: "portal_kra_178_test.js", args: [PAGE] },
  { file: "portal_company_checks_199_test.js", args: [PAGE] },
  /* Slice 103: proof on attendance fixes, as the approver sees it: the proof line state by state, ticks on verified rows,
     what the bulk press sends, and the proof viewer's Verified, next / Skip walk. */
  { file: "portal_proof_103_test.js", args: [PAGE] },
  { file: "portal_waiver_188_test.js", args: [PAGE] },
  /* Slice 098 wave B: the joiner's one-page form, against the REAL joining.html -
     at most 48 KB, no script error, the page's verdict equal to the server's on
     the shared fixture, a muted Send that sends nothing, one save in flight, a
     429 never retried, no `bringing`. */
  { file: "joiner_page_098b_test.js" },
  /* ALV-310, ALV-305, ALV-304: the one settings dialog becomes a table, so the
     second decision is a column and a tick no longer throws the keyboard focus
     to <body>; the plain words reach the rows AND the preview, asserted as the
     text a person sees rather than the hidden attribute; and the five values
     the invite gate demands can finally be set from a screen, checked by what
     the dialog SENDS. */
  { file: "portal_settings_dialog_310_test.js", args: [PAGE] },
  /* 097a: the read-only "Your role" card on My profile and the scorecard. */
  { file: "portal_role_card_097a_test.js", args: [PAGE] },
  { file: "portal_role_card_097a_qa_test.js", args: [PAGE] },
  /* 097b-1: how the appraisal wizard behaves (pages, Next/Back, every save payload). */
  { file: "portal_review_wizard_097b1_char_test.js", args: [PAGE] },
  /* 097b-1: the save fix (a failed save stays on the page) and the new frame. */
  { file: "portal_review_wizard_097b1_test.js", args: [PAGE] },
  /* 097b-1 QA: no signal, a 502, a late answer, Back in flight, translated frame words. */
  { file: "portal_review_wizard_097b1_qa_test.js", args: [PAGE] },
  /* ALV-589 PM gaps: no Add/Remove after a send-back, and the manager's hint line. */
  { file: "portal_review_wizard_alv589_buttons_test.js", args: [PAGE] },
  /* ALV-609: the Attendance Insights organisation filters name their own
     plural. The branch one read "All branchs" on every multi-branch tenant
     because the label was built by adding an "s" to a singular word. */
  { file: "portal_att_insights_filters_test.js" },
  /* Attendance export (folder 100-attendance-report-export-and-filters): the Download button's states and what it
     sends, the check on the reply before anything is saved, a 25-second wait that is not a failure, and ALV-619
     (a chosen Branch or Department stays on screen). Not "slice 100": the employee-documents slice owns that. */
  { file: "portal_attendance_export_test.js", args: [PAGE] },
  /* Step 4 proof for the same slice: the Download request carries the screen's filters for EVERY filter the
     page can set, and never a page, a start, a depth or a chip the server refuses. */
  { file: "portal_attendance_export_verify_test.js", args: [PAGE] },
  /* ALV-727: sending one of my documents from a phone - the photograph is made small first, it goes in the
     background as JSON to send_my_document with a bar under its row, a refusal is said there with no pop-up,
     and a page the phone restarted opens My profile and says to choose the file again. */
  { file: "portal_my_documents_upload_alv727_test.js", args: [PAGE] },
  /* Slice 194 (ALV-750): the Absent without leave card on Home - rows, See all and its sheet, the error card
     that is never "No one", a refusal that draws nothing, the own line, the phone hero's Today control. */
  { file: "portal_absent_194_test.js", args: [PAGE] },
  { file: "portal_absent_197_test.js", args: [PAGE] },
  /* Slice 201: the phone-notification strip, the HR card and the night hint (what the page sends, refuses, remembers). */
  { file: "portal_web_push_201_test.js", args: [PAGE] },
];

/* **Empty, and it stays empty.** AC-62: an entry here needs a ticket and a
   date, not a wave. */
const SKIP = {};

/* AC-64. A number, so a test that disappears is a failure rather than a
   shorter run nobody reads. Raise it deliberately when you add one. */
const EXPECTED_BROWSER_TESTS = 84;   // ALV-789 portal_away_times_789_qa_test.js (the tester's independent check of the same), ALV-789 portal_away_times_789_test.js (the two times on On Duty, Work From Home, Field Work and Training), ALV-802 portal_safari_tab_802_test.js (Tab stays inside a popup in Safari), 201 portal_web_push_201_test.js (phone notifications), ALV-770 portal_no_punch_alv770_test.js and portal_no_punch_alv770_qa_test.js (a no-scan day takes two times), 197 portal_absent_197_test.js (Left? and Mark left on the absent tile), 199 portal_company_checks_199_test.js (the company lines on the HR tab and in the wizard), 194 portal_absent_194_test.js (Absent without leave on Home), 193 portal_my_hr_193_independent_test.js (the independent check of the same), 193 portal_my_hr_193_test.js (the portal inside the one app), 191 portal_acting_191_test.js (the line and the tick box for a report with no login), 189 portal_joiners_189_test.js (the New joiners card on Home), ALV-743 portal_kpi_review_743_test.js (a manager reviewing a KPI update sees no entry form), 188 desk_reprocess_waiver_188_test.js (the Desk reprocess line), 188 portal_waiver_188_test.js (marks and waive-off screens), 187 portal_session_ended_187_test.js (session ended on the live page), 187 portal_my_hr_187_test.js (My HR view hides Check In), ALV-727 portal_my_documents_upload_alv727_test.js (my documents upload from a phone), 182 joiner_login_182_test.js (joiner form login lines and dialogs), 178 portal_kra_178_test.js (the KRA scoring screens), 180 portal_grooming_card_180_test.js (the grooming card and Find a person), 177 portal_levels_177_test.js (manager page, HR trail, employee words, notice line), 176 portal_goal_checkins_176_test.js, 104 portal_held_months_104_test.js (the earlier-month banner, slice 104), ALV-659 portal_advance_change_659_test.js and change_dialog_659_test.js, 175 portal_loan_reminders_175_test.js, 103 portal_proof_103_test.js, ALV-637 portal_held_link_637_test.js, 095 desk_advance_095_test.js (Desk buttons and the next-month default), attendance export portal_attendance_export_test.js and portal_attendance_export_verify_test.js, 095 portal_advance_095_test.js, 174 portal_advance_opening_174_test.js, 100 joiner_dialog_100_test.js (hire dialog AC-8/14/15), 100 portal_visibility_100_test.js, ALV-609 portal_att_insights_filters_test.js, 098b joiner_page_098b_test.js, 099 portal_approvals_099_test.js, ALV-589 portal_review_wizard_alv589_buttons_test.js, 097b-1 QA portal_review_wizard_097b1_qa_test.js, 097b-1 portal_review_wizard_097b1_test.js, portal_review_wizard_097b1_char_test.js, 097a QA portal_role_card_097a_qa_test.js, 097a portal_role_card_097a_test.js, 096 portal_bulk_fix_096_test.js and portal_bulk_fix_096_qa_test.js, ALV-490 release 2 portal_punchfix_release2_test.js, ALV-490 portal_punchfix_simplify_test.js and portal_punchfix_simplify_qa_test.js, 090 people_trends_090_gaps_dom_test.js, 090 people_trends_090_dom_test.js, 086 portal_held_team_086_test.js,   // 089 portal_leaver_report_089_test.js, 088 portal_register_notice_088_test.js, sidebar pinned portal_sidebar_pinned_test.js, 082 event_form_082_dom_test.js, 083 portal_notifications_083_test.js, ALV-310/305/304 portal_settings_dialog_310_test.js, ALV-288 portal_routing_288_test.js, 079 portal_joiner_079_test.js, 078 portal_faces_078_test.js, 076 C portal_expense_birthdays_076_test.js, 076 B portal_notices_send_076_test.js, 063 added portal_leave_063_test.js, 064 added portal_positions_test.js, 069 portal_wall_chart_test.js, 070 portal_phone_070_test.js, 066 portal_grooming_066_test.js, ALV-222 portal_signout_222_test.js, 076 portal_home_076_test.js

const onDisk = fs.readdirSync(DIR).filter((f) => f.endsWith("_test.js")).sort();
const known = [...RUN.map((r) => r.file), ...Object.keys(SKIP)].sort();
if (onDisk.join(",") !== known.join(",")) {
  console.error("The DOM test list here and the files on disk disagree.");
  console.error("  on disk: " + onDisk.join(", "));
  console.error("  listed:  " + known.join(", "));
  console.error("Add the new test to RUN, or to SKIP with the reason it cannot run.");
  process.exit(1);
}
if (known.length !== EXPECTED_BROWSER_TESTS) {
  console.error(`There are ${known.length} DOM tests and this script expects ` +
                `${EXPECTED_BROWSER_TESTS}. If that is deliberate, change ` +
                "EXPECTED_BROWSER_TESTS in the same commit and say why.");
  process.exit(1);
}
for (const entry of RUN) {
  for (const arg of entry.args || []) {
    if (!fs.existsSync(arg)) {
      console.error(`${entry.file} needs ${arg}, which does not exist. ` +
                    "Capture it with " +
                    "`bench --site <site> execute " +
                    "alvoraa_portal.tests.make_performance_tree_fixture.main`.");
      process.exit(1);
    }
  }
}

let failed = 0;
for (const entry of RUN) {
  console.log("=== " + entry.file);
  try {
    execFileSync(process.execPath,
                 [path.join(DIR, entry.file), ...(entry.args || [])],
                 { stdio: "inherit" });
  } catch (e) {
    failed++;
  }
}
for (const [name, why] of Object.entries(SKIP)) {
  console.log("=== " + name + "  NOT RUN: " + why);
}
console.log(`\nDOM tests: ${RUN.length} run, ${Object.keys(SKIP).length} not run, ${failed} failed`);
process.exit(failed ? 1 : 0);

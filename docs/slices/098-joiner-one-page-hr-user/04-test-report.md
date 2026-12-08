# 098 wave B - test report (joiner one-page form)

Tester: test automation engineer, 7 Dec 2026. Branch `slice/098b-joiner-page`, base HEAD `ec338472`, origin/dev `0d420080` (fetched, had not moved, nothing to rebase).
Stack: my own, `alv098b-*` (bench, mariadb 10.8, redis), image `alvoraa-app:dev-52f54cf`, **fresh `test_site`** built the way ci.yml does (erpnext, hrms, alvoraa_portal, alvoraa_goals; `crm` not installed, **not checked** whether any joiner test needs it). Schema came from this branch's code. Removed at the end. Made-up people only.

## Verdict: **FAIL** (three defects block the release; the rest is covered)

## Defects, worst first

| # | Sev | Defect | Proof |
|---|---|---|---|
| D1 | **P1** | **US-15 is not built: AC-106, 107, 108 (half), 109, 111, 112.** The page never says "Sent: {name}. Sending another one replaces it.", never swaps the buttons to "Choose another file" / "Take a new photo", never says "Your earlier file is still held", never says "We could not tell whether this arrived", and shows no contact line under a failed Needed document. A lost signal on a file shows the browser's raw text **"Failed to fetch"** to the joiner. The wave B notes do not mention US-15 at all, so this is silent scope loss, not a recorded decision. | Ran it: `grep -c` of each approved phrase in `www/joining.html` = 0 for all five (they are in 01b and 02). 7 new assertions fail, in `joiner_page_098b_test.js` (block "US-15"). |
| D2 | **P2** | **Aadhaar warning misses "UIDAI".** AC-118 names five spellings; the regex in `portal.js` (`isAadhaarName`) matches four. A tenant with a type called "UIDAI" ticked Must send gets **no warning** in the dialog or on the card. Same regex also matches "Radar", "Cadar..." (false warning, P4). | Ran it: `portal_settings_dialog_310_test.js` section 12, 2 assertions fail for "UIDAI" only; the other four names pass. |
| D3 | **P2** | **On a 360 px phone the "Not sent yet..." message is invisible after muted Send.** Muted Send jumps to the first outstanding box and focuses it; a focused box on a phone collapses the bar, and the CSS (`.bar.typing .alert{display:none}`, joining.html line 101) hides the message. The person sees the page scroll and a one-line bar and is not told what Send did. (A screen reader is told: the live region still gets it.) AC-46 and AC-52 contradict each other as built. | Ran it: real Chrome at a true 360 px (iframe; headless Chrome's own minimum window is 500 px, so a plain `--window-size=360` measures 500) shows only "Still needed (6), to check (5)". New jsdom test fails; with the hide rule removed in a scratch copy it passes (129 vs 128 passing in the file), so it fails for the right reason. |
| D4 | P3 | Sign-in ended **mid-form**: a 403 on save is retried on the 5, 15, 30 s timers like a lost signal (no retry can work), and a 403 on Send says "Nothing is lost - try again in a moment". Typed text stays, so nothing is lost, but the advice is wrong. Spec only covers sign-in ended at open (that works: "gone" panel). Written as a pass-recording line in the test, labelled KNOWN GAP. | Ran it. |
| D5 | P3 | AC-44 bar height: measured 244 px at true 360 px width with 10 items outstanding **and a Needed document** (contact line adds about 50 px); 195 px without a document. AC-44's limit is 195. Inference: the limit was written without the contact line. | Ran it, headless Chrome, iframe 360 px. Spec ambiguity; BA to say which. |
| D6 | P4 | AC-78 says each of the ten is `type="text"`; the address is a `<textarea>` (no type, no inputmode). Harmless; test records it. | Ran it. |
| D7 | P4 | AC-53 "one more save is sent before Send" is not done; Send carries all values itself (`submit_invite(values=...)`). No data is lost. | Read the code (inference). |

## What I ran (all by me, today)

| Command | Result |
|---|---|
| `bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_joiner_098b` (fresh site, then again after the last fix) | **23 run, 23 OK** (18 engineer's + 5 mine) |
| same, `...test_joiner_words_305` / `..._098_pins` / `test_joining_csrf_343` | 2 OK / 8 OK / 5 OK |
| `node scripts/run_dom_tests.js` (host, jsdom) | **45 run, 0 not run, 2 failed** = the two files I added red tests to (D1/D3 in `joiner_page_098b_test.js`: 128 pass, 8 fail; D2 in `portal_settings_dialog_310_test.js`: 88 pass, 2 fail). The other 43 files: all green. Baseline of the settings file before my change: 75 pass, 0 fail. |
| Headless Chrome, true 360 px, 10 fields, 5 documents (3 Needed), stub server | fresh page 3,766 px = **4.97 screens** (758 px per screen); with all rule fields wrong 4,141 px = 5.5 screens. Matches the accepted "about five". |
| **Not run by me:** 078 (55), 079 (92), 098_files (17), 098_roles (20), 098_photo (7), to_employee_082 (33), portal_security_010, the full suite. I did not restate the engineer's numbers as mine. 078/079 were edited by wave B; they are the biggest unchecked area. | |

Known local-only note: `portal_settings_dialog_310_test.js` prints one `SyntaxError: Unexpected token '{'` from a script inside the page on the unchanged code too (checked with `git show HEAD:`); it passes 75/75 regardless. Pre-existing, not wave B.

## Break-checks (named test, break applied in a scratch copy or in-process, never to repo files)

Python (in-process, same harness; controls with no break: 0 failures each):

| Test | Break | Failed with |
|---|---|---|
| sec11_ac130 no value in logs | `_looks_right` logs the value | `'ZQ7MARKER' unexpectedly found in 'joiner draft kept...checking ZQ7MARKER'` |
| ac82 real upload lets Send through | `_sent_types` returns [] | `0 != 1` |
| ac85 must-send but not asked | `_document_types` adds it | `Lists differ: [{'name': 'S079 Appointment letter'...}] != []` |
| ac88 old promise read back | `open_invite` drops `promised` | `KeyError: 'promised'` |
| ac87 name over 40 characters | `help_line` says "bring it on your first day" | `False is not true : We cannot take this document...` |

Page (scratch copy of `joining.html`; 18 breaks, each failed at least the named assertion, none hollow): AC-49 Sending words, AC-49 double press, AC-61/47 lines at once, AC-45 focus, AC-80 value in message, AC-51 lost-signal words, AC-50 server sentence, AC-56 text cleared, AC-57 Try again never re-enabled, AC-52 collapse, AC-88 bring line, AC-77 aria-label, AC-53 save per keystroke, AC-78 autocomplete, AC-39 label, AC-48 contact line, AC-42 heading, AC-37 legend.

Fixture note: `fixtures_079.attach_a_file` builds a `File` row by hand. I did not copy it for the new AC-82 test; that test uploads through `upload_invite_file`, as a phone does. The old test still uses the hand-built file.

## Coverage: wave B ACs, SEC, PRIV, OPS

| Item | Test | State |
|---|---|---|
| AC-35, 36, 38, 40 | 098b page test (existing + mine for 38) | pass |
| AC-37 legend, chip | mine | pass |
| AC-39 labels, AC-70 | mine; `test_the_page_and_the_server_use_the_same_words...` | pass |
| AC-41 | headless Chrome 4.97 screens, by hand | accepted by Surbhi; re-check on dev not done |
| AC-42 (4 headings) | existing 3 + mine "To check (1)" | pass |
| AC-43, 44 (aria, expand) | existing | pass; **pixel limit see D5** |
| AC-45, 47, 48 | mine | pass |
| AC-46 | existing (calls = 0, words) + mine | message wording pass; **visible on phone: FAIL (D3)** |
| AC-49, 50, 51 | mine (held call, refusal, no signal) | pass |
| AC-52 | mine (class only; collapsed height 42 px by Chrome) | pass |
| AC-53, 54, 55, 56, 57, 58, 59, 60 | existing + mine | pass |
| AC-61, 73-80 | mine + existing fixture test (page vs server, 50+ rows) | pass |
| AC-62-72, 124-125 | 098b python (existing) | pass |
| AC-81-86, 88-90 | 098b python + mine (AC-82 real upload, 85, 88, 83 pre-existing) | pass |
| AC-87 | existing (2 refusals) + mine (name over 40) ; file cap in 098_files (not re-run) | pass |
| AC-106-112 | mine, red | **FAIL (D1)** |
| AC-113-115 (browser shrink) | none. jsdom has no canvas/createImageBitmap. | **untested control**; human case H2 |
| AC-116, 117 limits | wave A, not re-run | not run |
| AC-118, 119, 120, 121 | mine (settings file section 12) | 118 FAIL for UIDAI (D2); 119, 120, 121 pass. Wording equals 13.4 word for word, except the footer's bold lead-in is not bold (P4). |
| AC-122 | words_305 | pass |
| AC-123 | `docs/security/questionnaire-answers.md` not read | not checked |
| AC-127, 128, 132 | 098_pins | pass |
| AC-129 (CSRF) | test_joining_csrf_343 | pass |
| AC-130, 131 | mine `sec11_ac130` (draft + refused Send, log stream, Error Log rows, refusal text) | pass; AC-131 static diff check not done |
| SEC-6 | AC-81-86 above | pass |
| SEC-9 | draft saves wrong value, Send refuses (existing) | pass |
| SEC-10 | csrf 343 + 098_pins | pass |
| SEC-11 | sec11_ac130 | pass |
| SEC-12 | 429 test (existing + exact sentence, mine) | pass |
| PRIV-1 | allow-list pin | pass |
| PRIV-5 | mine: warning in amber token, still saves | pass (D2 caveat) |
| PRIV-6 | contact line on Needed document (existing + mine); under a failed upload: **D1** | partial |
| OPS-15, 16, 24 | one save in flight, 429, one upload at a time | pass for saves and 429; upload serialisation has no test (AC-110, D1) |
| OPS-25 | none | untested control (H2) |
| OPS-26 | page 45,881 bytes, no script error (existing) | pass |
| OPS-27 | muted Send makes zero calls | pass |
| OPS-28-30, 31-43 | release-time | not built here |

## Journeys walked at true 360 px

1. Fresh page: notice, one page, bar with "Still needed (10)", first item and "+ 9 more", contact line, muted Send. Screenshot checked: matches design. Pass.
2. Wrong values at Send: lines "Does not look right." in red, boxes red, bar counts. **Message hidden (D3).**
3. Missing mandatory document: bar names it, contact line shows once, Send muted, zero calls. Pass.
4. Old "bring it" row: open shows `promised`, counts for nothing, Send refused naming the document, thank-you shows the legacy line only for such a row. Pass (python and page).
5. 429: exact sentence, one call, no retry timer, Try again dead until the wait timer, text kept. Pass.
6. Signal dropping mid-typing: retries at 5, 15, 30 s, then "Not saved. Your answers are still here...", Try again live, text kept. Pass. A file upload with no signal: **D1**.
7. Sign-in ended: at open, "gone" panel (pass); mid-form: D4.

## Extra cases I added, and why

Python 5, page 80 assertions (56 to 136), settings 11 groups. All map to an AC or control above that had no test. Subtract pass: I removed one planned test (the CSS height of the collapsed bar in jsdom, which has no layout) and kept pixel checks as the Chrome measurements above. I added no helper library; `boot()` got two small options (a held answer and a refused call) in the existing test file.

## Human checklist (what is not automated)

All cases: Result box = Not run. Sign-in labels below were **not read from a running screen**; where a button name is uncertain it says so.

- **H1. Phone length on dev with DTC's real settings (AC-41).** Who: HR Manager for setup, then a made-up joiner. Setup: after Surbhi says push to dev, open `https://dev.alvoraa.co/hrms-employee`, Settings card, tick DTC's fields and documents (ask the System Manager for the list; Q6 answer was "about 12 to 16 fields", the form cannot go above 10). Steps: sign in as the made-up joiner (phone number and password from HR's message), open the form on a real phone, scroll to the foot, count screens. You should see: about five screens, no cut. It is a Fail if: over six screens. Why it matters: Surbhi accepted five.
- **H2. Browser shrink (AC-113 to 115, OPS-25).** Joiner on a real phone. Steps: choose an 8 MB JPEG for a document; then a PDF; then a file the phone cannot open as a picture. You should see: "Sent." each time and no error; HR's copy of the JPEG is far smaller (check size under 1.5 MB on the submission's attachment list; ask the System Manager where). Fail if: an error appears for the unreadable file, or the PDF is changed.
- **H3. AC-126 (Employee saves the second phone `+44 7911 123456`)**: on a dev copy, save an Employee with that value in both phone boxes and write down whether Desk accepts it. Not checked by me.
- **H4. D3 and D1 re-walk after the fix**, on a phone, same steps as journeys 2 and 6.
- **Restore:** none of these change settings except H1's ticks; untick them after.

## Gaps left, labelled

- US-15 not built (dangerous debt, **escalate to `hrms-fullstack-engineer`**; BA to confirm it is still wave B).
- 078, 079 and the other six wave A/B modules not re-run by me (temporary debt: CI runs them).
- AC-123, AC-131 static diff check, AC-133, OPS-28 to 43 release steps: not checked.
- `crm` not installed on my site; CI installs it.
- No full suite (7.75 GB VM).

## Subtract pass on this report

Removed my planned CSS-height jsdom test. Nothing else; each remaining test fails when its behaviour is broken, shown above.

---

# Re-test after fix round 1 (7 Dec 2026)

Code: HEAD `7d8ce593` (+ my one new test), rebased on origin/dev `1ac56954`. Own stack `alv098b-*`, fresh `test_site` (erpnext, hrms, alvoraa_portal, alvoraa_goals), removed at the end.

## Verdict: **PASS WITH GAPS** (D1, D2, D3, D4 closed; D5, D6, D7 are Surbhi's, still open)

| Defect | State | Proof |
|---|---|---|
| D1 US-15 held-file words | **Closed** | My 7 red assertions now pass. Words match 01b/02 word for word: "Sent: {name}. Sending another one replaces it.", "Choose another file", "Take a new photo", "That did not reach us. Your earlier file is still held. Try again in a moment.", "We could not tell whether this arrived. Press the button again. It will replace the file, not add another.", contact line under a failed Needed document. Raw "Failed to fetch" no longer shown. Only difference: the page's refusal text uses a long dash where the spec writes a hyphen (spec section 13 allows it; the test reads it as a hyphen). |
| Stored `joiner-...` name | **Closed, shown to fail** | New test: server replies with `file: "joiner-a1b2c3.pdf"`; the line shows the joiner's own name ("Sent: my-pan.pdf...") and the page HTML never contains `joiner-a1b2c3`. After a reload the name is the document's name ("Your photo" for the photo). Break (show the stored name) fails 2 assertions. |
| D2 UIDAI | **Closed** | All five spellings pass; a type named "Radar" gets no warning (new test). |
| D3 "Not sent yet" at 360 px | **Closed in real Chrome** | Same method as before (true 360 px iframe, headless Chrome with its own profile): the pink box "Not sent yet. 6 still need an answer and 5 do not look right. Nothing has been sent and you are still signed in." now shows under "Still needed (6), to check (5)", and the focused box is still on screen above it. Break (put the hide rule back) fails the AC-46 test. |
| D4 403 | **Closed, and the changed assertion is stronger, not weaker** | The old line asserted the gap (1 retry timer). It now asserts 0 retry timers **and** that the "gone" panel shows, plus a new check at Send. I found one path with no test: a 403 on a file upload. The code handles it, but breaking it passed (hollow). I added a test for it; the break now fails it. |

Open, Surbhi's call: D5 (bar 244 px vs 195 px), D6 (address is a textarea), D7 (no extra save before Send). Not re-measured, not changed.

## Runs (mine, today)

- `joiner_page_098b_test.js` 142 pass, 0 fail (was 128 + 8). `portal_settings_dialog_310_test.js` 91 pass, 0 fail (was 88 + 2).
- `node scripts/run_dom_tests.js`: **45 run, 0 not run, 0 failed.**
- Python on a fresh site: `test_joiner_098b` 23 OK, `test_joiner_words_305` 2 OK, `test_joiner_098_pins` 8 OK, `test_joining_csrf_343` 5 OK.
- Not run by me: 078, 079, 098_files, 098_roles, 098_photo, to_employee_082, portal_security_010, the full suite, and `test_held_day_085` (the engineer edited it for a timestamp flake; not a wave B file, not checked).
- Break-checks on the page, 7 breaks, each fails the named assertion (stored name, 403 at Send, 403 at upload, alert hidden, no-answer words, held-file words, contact line).

## Page size

`joining.html` = 47,955 bytes (`wc -c`). The spec and DevOps text say only "48 KB" (02 AC-139 and section 11, 07 OPS-26); neither gives a byte count. The tests use 48 x 1024 = **49,152**. Margin: 1,197 bytes under 49,152, but **only 45 bytes under 48,000**. Passes either way; if "48 KB" means 48,000, the next wording change breaks it. BA should write the byte number into AC-139. Measured: 47,955 is `wc -c` today. (Not checked: first content time under Fast 3G, still a dev run.)

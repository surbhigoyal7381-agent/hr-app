import json, sys
lang, out, title = sys.argv[1:4]
s = json.load(open(f"{lang}/script.json")); dur = json.load(open(f"{lang}/audio/durations.json"))
voice = "hi-IN-SwaraNeural" if lang == "hi" else "en-IN-NeerjaNeural"
L = [f"# {title}", "", f"Slice ALV-659, Desk: Employee Advance and Additional Salary, button HR > Change monthly amount. Voice: {voice}, rate -6%, pitch +2Hz.",
     "Recorded on the local alv659 stack (site demo659.localhost), company Sample Retail Pvt Ltd, made-up people only.",
     "People: Kavita Rao (HR Manager, in Desk). Ravi Sharma (loan, 30,000 over 6 months, 12% reducing balance, EMI 5,176). Pooja Singh (Loss Recovery, 3,000 a month). Anil Mehta is named only in the note typed in the dialog.", ""]
scene = None
for x in s:
    if x["scene"] != scene: scene = x["scene"]; L += [f"## {scene}", ""]
    L += [f"**{x['id']}** ({dur[x['id']]:.1f}s) | on the side panel: {x['cap']}", "", x["say"], ""]
L += ["## What each spoken claim rests on", "",
 "- Loan figures (30,000, 6 months, EMI 5,176, 12%, Reducing balance, Deduction made Oct 2026 to Mar 2027): the Employee Advance form on screen.",
 "- 'A month counts as paid when it is over', so Oct and Nov are two paid EMIs: advance_loans._loan_row docstring and code; the portal card says the same.",
 "- Still owed, new monthly amount, months, start and end, the 'slip not made yet' sentence, the 'outside Alvora' line: the dialog text on screen.",
 "- Note required: the red star on the field, and advance_change._need_note.",
 "- Green message, new box text, EMI and Months on the form, '2 of 10 paid', the bell line: shown on screen.",

 "- 'New amount above the old one is refused': advance_change._plan (emi > old emi). Same screen message.",
 "- The button stays pale after a refusal: change_monthly_amount.js disables it at the start of each preview and enables it only on success.",
 "", "Lines cut because they could not be proved: who else is told, and what HR does in their own payroll after the change. The video says only what the dialog says."]
open(out, "w", encoding="utf-8").write("\n".join(L) + "\n")

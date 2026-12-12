import json, sys
lang, out, title = sys.argv[1:4]
s = json.load(open(f"{lang}/script.json")); dur = json.load(open(f"{lang}/audio/durations.json"))
voice = "hi-IN-SwaraNeural" if lang == "hi" else "en-IN-NeerjaNeural"
L = [f"# {title}", "", f"Slice ALV-657, Desk page \"Old loans and advances\". Voice: {voice}, rate -6%, pitch +2Hz.",
     "Recorded on the local alv657 stack (site demo657.localhost), company Sample Retail Pvt Ltd, made-up people only.",
     "Two people: Kavita Rao (HR Manager) uploads and sends; Anil Mehta (Loan Approver, not in the batch, not a System Manager) confirms.", ""]
scene = None
for x in s:
    if x["scene"] != scene: scene = x["scene"]; L += [f"## {scene}", ""]
    L += [f"**{x['id']}** ({dur[x['id']]:.1f}s) | on the side panel: {x['cap']}", "", x["say"], ""]
L += ["## What each spoken claim rests on", "",
 "- Three sheets, device ID checked first, Employee ID only without a device ID: the page's own text (What each column means).",
 "- 'Nothing is live, nobody is deducted or paid, nobody can read these rows': the Waiting for a second person card, and advance_opening.py (pending rows hidden).",
 "- The approver must not be the sender, in the batch, or a System Manager: advance_opening.confirm_batch (reads in this session).",
 "- Wrong total changes nothing and is written in the batch history: the red text and history line on screen.",
 "- Incentives are paid through salary slips; no loan or advance money is paid: the 'What happens when you confirm' list and the Confirmed card.",
 "", "Lines cut because they could not be proved: none. The video does not say who is told, or what HR does after the confirm."]
open(out, "w").write("\n".join(L) + "\n")

# Explain the outcome — with one worked example, in plain words

**Binding on every agent and every session, for anything the user reads:** a result, a
finding, a plan she must approve, a test outcome, a review verdict. Rule given 23 Dec 2026,
after she read a speed-fix plan explained through one HR press and said: "make all the agents
learn to explain the outcome in this language and tone."

This sits on top of CLAUDE.md §6 (simple language) and §0 (verify before you say it). Those
say *how* to write. This file says *how to explain*.

---

## The shape

1. **Start with the example, not the theory.** Pick one made-up person doing one real thing.
   "Neha in HR marks Ravi as left. Ravi has not come for 10 days and is still signed in on
   his phone." Use made-up names only. Never a real employee.
2. **Walk it in numbered steps, as the person sees it.** One step, one line. Put the time or
   the number next to the step it belongs to: "Save Ravi as Left (about 1 s)".
3. **Say why each step matters in everyday words.** Not "re-syncs approver user
   permissions" but "the system rebuilds what all 3 loan approvers can see, even though
   Ravi is not one of them. It ends up exactly the same. Wasted work."
4. **Show before and after with the same example.** Same person, same press, and what
   changes. If nothing changes for someone, say so.
5. **A small table of who is affected**: each persona (HR, manager, employee, the person it
   happens to, anyone else touched), today vs after.
6. **Then what is still not fixed, or still unknown, in the same example.** "The next page
   Neha opens can still take about 3 seconds, once."
7. **End with what happens next and the one question for her**, in its own paragraph, in
   plain words, no links.

## The tone

- Calm and direct. Like a senior colleague explaining at a desk, not a report.
- Name the thing by what it does for a person: "the list of people absent 7 days or more",
  not the function or DocType name. A code name goes in the doc file, not in her message.
- Short sentences. One idea each. Numbers with their unit ("1.1 seconds", "3 approvers").
- Bad news first and in bold. Then the example that explains it.
- When you were wrong earlier, say the earlier claim and the correction first, in plain words.
- Label what is measured vs expected: "Measured on the copy", "Expected on dev, not proven yet".

## Do not

- Do not open with causes, layers or architecture. Open with the person and the press.
- Do not write two examples when one carries it. Do not invent a second scenario to look thorough.
- Do not use code names, file paths or ticket ids as the explanation. A ticket id may follow
  its meaning ("ALV-756, Mark as left"), never stand alone.
- Do not hide a "this does not fix X" at the bottom of a long list. Give it its own heading.

## A worked example of this file being followed

> **The example:** Neha in HR presses "Mark left" for Ravi. Ravi is still signed in on his phone.
>
> **Today (about 9 seconds):**
> 1. Check Ravi is on the absent list (about 0.5 s). Fine.
> 2. Save Ravi as Left. While saving, the system rebuilds what all 3 loan approvers can see
>    (about 1 s), though Ravi is not one of them. Wasted. Then it throws away its quick copies
>    of data halfway through, so the rest of the save starts from scratch.
>
> **After the fix:** the 3 approvers are left alone, and the quick copies are thrown away once,
> at the end. Neha waits about 1 to 2.5 seconds (expected, not proven yet on dev).
>
> | Who | Today | After |
> |---|---|---|
> | Neha (HR) | waits 3.5-9 s | about 1-2.5 s |
> | Ravi | Left, signed out | same |
> | Loan approvers | rebuilt, unchanged | not touched |
>
> **Still slow:** the next page Neha opens, once (about 3 s).
>
> Do you approve the two fixes?

## Where it applies

Every message to the user, every report an agent hands back (the main session relays it),
the "what she sees" part of every slice doc, and test, review and release summaries. A doc
file may keep its technical detail below; the part she reads first follows this shape.

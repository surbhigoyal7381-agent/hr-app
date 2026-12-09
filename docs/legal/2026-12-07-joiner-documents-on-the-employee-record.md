# Keeping a joiner's identity document after they are hired

## Six questions, following your rulings of 31 October and 24 November 2026

| | |
|---|---|
| **For** | Alvoraa's external legal reviewer |
| **From** | Alvoraa, for Surbhi (founder, interim compliance owner) |
| **Date** | 7 December 2026 |
| **Status** | **A request for six short answers. Nothing here is settled, and nothing is built.** |
| **What we need back** | An answer to each question in section 3, with a sentence of reasoning. Question 1 is the one that unblocks the work. |
| **Why now** | A feature has been held since 4 November 2026 waiting on this. It is logged as ALV-585 and it cannot start until you answer. |

---

## 1 · What is happening today, in five lines

A person the employer has chosen, but has not yet employed, fills in a form before their
first day. They may upload a photograph of an identity card.

When HR hires them, **the uploaded documents stay on the joining form.** Nothing copies
them to the person's employee record. They are then deleted **45 days after they arrived**,
by your ruling 4 of 31 October.

So an employer verifies a document, hires the person, and six weeks later the document is
gone. They have no copy unless somebody downloaded it by hand.

We are the Processor. The employer is the Data Fiduciary. The feature is switched on at one
customer and five joiners have used it.

## 2 · What we have already decided, so you are not asked to repeat yourself

- **Your ruling 4 is built exactly as given.** Two clocks, not one. A photograph of an
  identity card goes much sooner than the record it came with. The setting is **45 days**
  by default, adjustable between 30 and 60. The candidate record itself runs on 180 days.
- **We did not build the Aadhaar masker.** It was dropped on 2 November 2026. Our guidance
  tells people to download the masked Aadhaar from UIDAI instead. We have written down the
  weakness this leaves: somebody who photographs the plastic card hands us the full number
  and nothing refuses it.
- **We have built nothing that moves a document to an employee record.** The build was
  stopped on 4 November for the two questions below.
- **We are not asking you to count anything.** Who in a given customer can read an employee
  record is our job to measure, and we will. Question 4 asks only for the standard we
  should measure against.

---

## 3 · The six questions

### Question 1 — may the employer keep the identity document once the person is hired? *(This is the one that unblocks the work.)*

Your ruling 4 is written about **a candidate's** identity document. By its own words it may
not reach somebody who has since joined.

Our reasoning, which we would like you to confirm or correct: the screening purpose ends
when the person is hired, and an **employment** purpose begins. Holding the identity
document that HR verified is part of that second purpose. On that reading the 45-day
candidate clock should not be what destroys it.

There is a second argument we think matters. If a former employee later disputes something,
the document HR checked is the evidence that defends the verification. Deleting the only
copy destroys that too.

**What we need:** may the employer keep it on the employment purpose, past the candidate
clock? If not, we will leave the feature unbuilt and tell the customer plainly that they
must download anything they need before 45 days.

### Question 2 — if yes, for how long, and what ends it?

We will build whatever period you give us as a setting, the way we built the other four.
But we need two things to build it: **a period**, and **the event it counts from.**

Two of your earlier answers pull in different directions, and we would rather ask than
guess:

- On **24 November** you set 5 years from the end of the wage month, for the register
  notice.
- In **ruling 4** your own reasoning was that a photograph of an identity card should go
  much sooner than the record it belongs to.

Applying that second reasoning to an employee would give a shorter clock than 5 years. We
do not know which you intend.

**What we need:** a number, and what starts the count — the date of hire, or the end of
employment, or something else.

### Question 3 — may we ship it before the clock exists?

**The honest position: today nothing in our product ever deletes an employee's documents.**
We have searched the whole system. A document can be marked *Expired* when a date passes,
but nothing is deleted. There is no clock, no job, nothing.

So if we build the copy now and the clock later, the document is kept until somebody
deletes it by hand. Your policy of 18 September prohibits indefinite retention in so many
words, and "kept for ever unless a person remembers" seems to us worse than a soft delete,
because nothing even flags it.

Our proposal, if you will allow it: ship the copy, state plainly in the customer's privacy
notice that the document is kept for the employment and deleted by HR by hand, and build
the clock as a named, dated piece of work. We would not describe it to any customer as
automatic, because it would not be.

**What we need:** is that acceptable as an interim, or must the clock exist before the
first document is copied?

### Question 4 — who may see an identity document on an employee record?

This is the question that decides whether we have to build a new permission layer first.

**The facts, which we have verified in our own code.** On a joining form, a document is
reachable only by HR. On an **employee** record it is reachable by anyone the customer has
given read access to that record. We cannot narrow that: the file is served through a gate
that ends at the employee record's own permission, and there is no point at which we can
insert a rule.

There is an uncomfortable detail. The Aadhaar **number**, where it is typed, is restricted
to the HR Manager. A **photograph of the same card** would not be. That is a property of
the system we build on, not a choice we made, and it is why we are asking rather than
building.

**What we need:** must an identity document on an employee record be restricted to HR
specifically? Or is "whoever may lawfully read the personnel record" an acceptable
readership? If it must be HR only, we will build that before anything is copied, and the
work is larger.

### Question 5 — does Aadhaar need a different answer from the rest?

We hold a picture of the card and no number. Because we did not build the masker, that
picture may carry the full twelve digits if the person photographed an old physical card
rather than downloading the masked version.

Copying it to the employee record makes a second unmasked copy, in a place with a wider
readership than the first.

Our own recommendation, which we will follow unless you tell us otherwise: **copy the
ordinary documents first, and leave Aadhaar behind until questions 1 to 4 are answered and
the masking question is settled.**

**What we need:** does Aadhaar need its own rule here, or do your answers above cover it?

### Question 6 — should the candidate's copy be destroyed at the moment of hire?

A technical fact with a legal consequence, and we would rather you heard it from us.

Our system stores a file's contents once and points at it. So a "copy" costs nothing and
creates no second picture on disk — it creates a second **pointer**. The bytes go only when
the last pointer goes.

That gives two honest options:

- **Move.** The joining form's copy is destroyed the moment the employee record gets one.
  One pointer at any time.
- **Copy.** Both exist. The joining form's copy still dies on its 45-day clock. The
  employee's copy lives on whatever clock question 2 gives us.

We lean towards **copy**, because a move has a failure mode we do not like: if it fails
half way, the only copy can be lost. But a copy means that for up to 45 days the same
document sits in two places under two different purposes.

**What we need:** your preference, and whether the 45-day overlap is a problem.

---

## 4 · One more thing, which is not a question

If a person asks for their data to be erased, we will need to know which copy that reaches.
We have not asked it as a question because we think it follows from your answers above. If
it does not, please tell us.

## 5 · What we will do with the answers

| Answer | What we build |
|---|---|
| Question 1 is **no** | Nothing. We tell the customer to download what they need inside 45 days, and we say so on the screen. |
| Question 1 is **yes**, question 3 allows an interim | The copy, with the retention sentence in the customer's notice, and the clock as named follow-on work. |
| Question 3 says the clock first | The clock, then the copy. Longer, and we would want to know so we can tell the customer. |
| Question 4 says HR only | A permission layer before anything is copied. This is the largest of the possible outcomes. |

**Nothing is switched on at any customer on the back of this letter.** Each answer comes
back to Surbhi, and she decides what is built.

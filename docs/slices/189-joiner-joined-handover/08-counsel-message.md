# Message to counsel: the "Joined" hand-over for new joiners

| | |
|---|---|
| **To** | Our employment and data-protection counsel |
| **From** | Surbhi, founder and interim compliance owner, Alvora |
| **Date** | 19 December 2026 (draft, not sent) |
| **What we ask** | A short answer to each question in section 5. Where our default is wrong, please tell us the correct way to build it. |

As before, the employer is the Data Fiduciary and Alvora is the Data Processor. Nothing in this design is live at any customer. We plan to keep it switched off for every customer until you have answered. All people named below are made up.

## 1. Why we are writing

We are changing how a new joiner becomes an employee. Today HR creates the employee record by hand. In the new design, **the joiner's own manager presses "Joined" on their phone on the first day**. That one press creates the employee record, copies the documents across, and tells Payroll, HR and Leadership. The manager also **receives the joiner's temporary password and forwards it on WhatsApp**.

Four parts of this go beyond what you advised before:

| Your earlier advice | What this design changes |
|---|---|
| **Late October 2026** (our records date it 29 and 31 October): a candidate's ID image is kept **30 to 60 days**; a non-joiner's record **180 to 365 days**. Surbhi chose 45 and 180 (her choice, 16 November 2026). | The ID image would be kept until the joining date, which can be **up to 4 months away** (C4). |
| **18 September 2026**: no record may be kept indefinitely; performance records are kept for employment plus 6 months. | The offer letter and interview notes would sit on the employee record **with no deletion date** (C3). |
| **16 and 17 December 2026**: a unique starting password per person, dead after 7 days, replaced by the joiner at first sign-in; a wrong-number send is a breach once discovered; the employer reports (DPDP 72 hours, CERT-In possibly 6 hours, from discovery). | The password now goes to **the manager**, not HR. The manager could sign in first (C1), and may be first to learn of a wrong send (C2). |
| **7 December 2026**: an ID document may stay on the employee record for 5 years after exit; line managers get **zero access** to such documents. | We keep the zero-access rule, and we extend it to the CV, offer letter and interview notes. |

## 2. How it works, with a made-up example

**Anil Kumar** is joining as a Packer in Noida on Tuesday 22 December. His manager is **Sakshi Verma**. The HR person is **Meera Nair**.

1. **Meera (HR)** opens Anil's joiner record. She enters the agreed joining date, the reporting manager, the job title and the branch. She uploads Anil's **CV** and **offer letter** (the offer letter shows his pay). She may add **one file of interview notes**.
2. Meera sends Anil a link to the pre-joining form. **The link works for 7 days.** On the form Anil types his details and may upload ID documents. **New in this design: he must also give his gender and date of birth.**
3. Until 22 December, Sakshi's phone shows **Anil's name, job, branch and date only**. On the day she gets two buttons: **Joined** and **Not here yet**.
4. **Not here yet:** she may type a short reason (up to 100 letters) that only HR sees. Nothing is cancelled. Only HR can set a new date or mark "did not join".
5. **Joined:** the system creates Anil's employee record, with today as his first day, and copies the CV, offer letter, interview notes and Anil's own documents onto it. If Anil never sent his form, it only notes that he arrived, and HR finishes the record.
6. Sakshi's phone then shows **Anil's login and a temporary password, once**. She forwards it on WhatsApp. It works for 7 days, and Anil must choose his own password at first sign-in.
7. **Payroll** (or HR, where the employer has no payroll role) gets a task: "Set up attendance and bank details, Anil Kumar". **Leadership** sees "3 joined this week" and can tap to see names. **Anil** sees a welcome message for 7 days.

All of these are lines on people's home screens. No email, text message or stored notice is sent.

## 3. What personal data moves where, and who sees it

| Data | Who sees it | Who must never see it |
|---|---|---|
| CV, offer letter (with pay), interview notes | HR in the right company and branch | The manager, Leadership, Payroll, colleagues. **Anil himself does not see them** in his own document list either (Surbhi's decision) |
| Gender, date of birth | HR | The manager, Leadership. Anil cannot edit them later himself |
| Name, job, branch, joining date | HR; Anil's manager; Leadership, for people who joined this week | Other managers and staff |
| Temporary password | The manager who pressed Joined, once. We store only a scrambled form of it, which cannot be read back | Everyone else. It never appears in a web address, a log or a notice |
| "Not here yet" reason | HR only | The manager after sending it, Anil, Leadership, Payroll |
| Payroll task | The employer's payroll role, or its HR Managers | Everyone else |

Every press, "Not here yet", new date, "did not join" and "Done" will be recorded with who and when. The reason text will never be put in that record.

## 4. How long we keep it: today and proposed

| Item | Today | Proposed |
|---|---|---|
| Joiner's ID images on the joiner record | Deleted **45 days after upload** | Kept until the joining date (up to 4 months ahead). If he never joins, deleted 45 days **after the joining date** |
| HR's CV, offer letter, interview notes on the joiner record | Do not exist today | Same as the ID images |
| A non-joiner's typed details | Deleted 180 days after the invite closes. Separately, any record nobody acted on is deleted 90 days after it arrived | 180 days unchanged. The 90 days would count from the joining date |
| Copies on the employee record | ID documents: 5 years after exit, as you advised on 7 December. **Today the system only counts records past that date; it does not yet delete them** | CV, offer letter and interview notes: "same as other documents", which in practice means **no deletion date** |
| Gender, date of birth, reason | Do not exist today | Deleted with the joiner record. Gender and date of birth also live on the employee record |
| Record of who pressed what | Kept indefinitely (Surbhi's decision, 19 November 2026) | Unchanged |

## 5. Questions

**C1. The manager receives the temporary password and could sign in as the joiner first.**
- *Facts:* Sakshi gets Anil's password and forwards it on WhatsApp. She could sign in before Anil, choose a new password herself, and keep the account. She could then read what Anil typed: phone, home address, emergency contacts. She still could not see the CV, offer letter or interview notes. HR would see "a password was chosen on [date]" only afterwards. The message can sit in her WhatsApp for 7 days. Surbhi has accepted this risk on the business side, because the password is temporary.
- *Options:* (a) build as above; (b) at first sign-in, also ask for a fact only Anil gave on his form, such as the last 4 digits of his mobile. This is weak, because the manager may know it; (c) HR keeps sending the password, as today.
- *Our default:* (a).
- *Question:* Does the manager holding the password change your 16 December advice? Is (a) acceptable, or what is the correct way?

**C2. When does the "without delay" breach duty start if the manager sends the login to the wrong number?**
- *Facts:* You told us a wrong send is a breach as soon as it is discovered, and that the clock starts when HR discovers it. Now the manager sends the message, so the manager is likely to learn first. Our reading of DPDP Rule 7 (read 19 December 2026 on a public copy, not the Gazette): tell the person and the Board "without delay", and send the Board a fuller report within 72 hours of becoming aware. Sources say most of the Rules apply from 13 May 2027 (not checked against the Gazette). Only HR has the "Sent to wrong number" button, which cancels the password and records what happened.
- *Options:* (a) the manager's screen says "Sent it to the wrong person, or someone else saw it? Tell HR now"; (b) also give the manager the button, so the password is cancelled at once and the discovery time is recorded.
- *Our default:* (a).
- *Question:* Does the employer's clock, and the possible CERT-In 6 hours, start when the manager learns of it, or when HR is told? Should the manager's screen name a time limit, and is (a) enough?

**C3. Offer letter and interview notes on the employee record with no deletion date.**
- *Facts:* Surbhi decided these follow "the same rule as other documents". For an employee who joins, that means no deletion date at all. Your 18 September advice prohibits indefinite retention. Your 7 December advice set 5 years after exit for ID documents. Interview notes are HR's opinion of the candidate, not a statutory record.
- *Options:* (a) as decided, no date; (b) offer letter on the 5-years-after-exit clock; CV and interview notes deleted earlier (for example, employment plus 6 months, like performance records); (c) do not copy the CV and interview notes to the employee record at all, so they are deleted with the joiner record.
- *Our default:* (a).
- *Question:* What period should apply to each of the three, counted from what event?

**C4. Keeping ID documents, CV and offer letter for up to 4 months before joining.**
- *Facts:* Surbhi wants HR to be able to enter a joining date up to 4 months ahead, because that is the longest notice period a candidate may need to serve. So the 45-day clock would count from the joining date, not from upload. Example: Anil uploads his ID image on 20 August, agrees to join on 18 December, then never joins. His image would be deleted around 1 February, about 5 months after upload. Your range was 30 to 60 days.
- *Options:* (a) as proposed; (b) keep the 45 days from upload, so the documents are deleted and the joiner uploads them again nearer the day; (c) keep the documents longer only after a written offer has been accepted, and say so in the privacy notice.
- *Our default:* (a). The setting values do not change; only the starting point moves.
- *Question:* Is (a) lawful? If not, what is the correct period and starting point?

**C5. Leadership sees joiner names without a consent tick.**
- *Facts:* Users with the employer's Leadership role see the name, job, branch and first day of people who joined that week in their own company. No tick is asked. At a branch with one joiner, the branch count points to that one person. We read this as a use "for the purposes of employment" under DPDP s.7(i). That is our reading, not legal advice.
- *Question:* Is s.7(i) a sound basis for this? Does the employer's privacy notice need to say it?

**C6. The "Not here yet" reason box may hold health or family details.**
- *Facts:* It is optional free text, up to 100 letters. The hint says: "Only HR sees this. Please do not write health or family details." A manager may still type "admitted to hospital". It is seen only by HR and deleted with the joiner record. Surbhi has accepted this on the business side.
- *Options:* (a) as designed; (b) fixed choices only, such as "called, coming later" or "no contact", with no free text.
- *Our default:* (a).
- *Question:* Is (a) adequate, or should we use (b)?

**C7. Gender and date of birth are now collected on the pre-joining form.**
- *Facts:* The employee record cannot be created without them. Today the form does not ask for them. We would make both compulsory for every candidate, including those who never join, and delete them with the joiner record (180 days after a non-joiner's invite closes). The gender choices come from the employer's own list.
- *Options:* (a) compulsory on the form; (b) optional on the form, with HR asking for them on the first day.
- *Our default:* (a).
- *Question:* May we ask for these before employment begins, and as compulsory? Does the gender question need a "prefer not to say" choice?

**C8. Two smaller points.**
- *Own documents.* Anil will not see his own CV, offer letter or interview notes in his document list (Surbhi's decision). Does that sit with his right to access his personal data? Our default: hidden.
- *A press by mistake.* A manager could press "Joined" for someone who did not come. An employee record would then exist for a person who never joined. The screen after the press offers "Pressed by mistake? Tell HR", and HR corrects it. Is that enough? Our default: yes.

## 6. Please also tell us

What the employer's privacy notice must add for this design. You told us in October that the notice belongs to the employer and must state the purposes and retention periods.

Thank you. A short answer to each question is enough. Where you say our default is wrong, please describe the correct way to build it.

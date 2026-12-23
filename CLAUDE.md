# Claude Code Instructions — HR App (Alvoraa)

These instructions are mandatory in every session. They override default behavior.

**Write in simple, plain English — see §6. This applies to every message, not just summaries.**

---

## 0. Verify before you say it

**Say only what you have checked. Name the check. Label everything else.** This comes
before every other rule here, because a confident wrong answer closes a question that
silence would have left open — and it becomes a wrong decision before anybody notices.

The full rule, with the seven habits that enforce it and the real failures behind each
one, is `.claude/context/verify-before-you-say-it.md`. It binds every session and every
agent. In short:

1. **Never type an identifier you have not read in the source this session** — a
   fieldname, settings key, DocType, path, branch, container or site. A plausible wrong
   name fails silently and hands back an empty result that reads like an answer.
2. **An empty result is not a finding.** "Not found" means either it is not there or you
   looked in the wrong place. Rule out the second before reporting the first.
3. **Name what you read** — checkout, worktree, branch SHA, site, container. This
   repository has over 140 worktrees and the shared checkout is often months stale.
4. **Scope words are claims.** *every · all · never · only · always · none* each need a
   count or an enumeration. Otherwise write the smaller true sentence.
5. **A green test is not evidence until it has failed for the right reason.** Break it,
   watch that test fail, restore it. Commit first.
6. **Read what a thing actually is before you touch it** — bind mount, symlink, shared
   checkout, somebody else's branch.
7. **Label every claim: proven · inferred · not checked.** "Not checked" is a complete
   and respectable answer.

When you turn out to have been wrong: say the earlier claim and the correction, in that
order, in the first line. Then fix the ticket, the memory file and the context file, so
the wrong version cannot be quoted back later.

---

## 1. Branch discipline

- **Work lands on `dev`, and only `dev` is pushed.** Develop on a short-lived slice branch in your own worktree (`.claude/worktrees/<slice-id>`), then bring it into `dev` without overwriting anyone — rebase, then `git merge --ff-only`. Do not commit to `main` without explicit instruction.
- Before any git operation, confirm which branch and which folder you are in.
- **The development machine is a Mac (zsh).** The checkout is `/Users/mac/hr-app`; data
  that must stay out of the repo lives in `/Users/mac/hrlocal-data`. Write Mac commands,
  not PowerShell: forward slashes, `~` for home, single quotes, heredocs for long text.
  The Docker container names are unchanged (`hrlocal-bench`, `hrlocal-mariadb`, ...).
  Before 18 Nov 2026 this was a Windows PC at `C:/Surbhi-Git/hr-app`, so older notes and
  scripts may still carry Windows paths and PowerShell quoting — translate them.
- **Several sessions share the main checkout `/Users/mac/hr-app` and the local bench.** Never run `git stash`, `git reset --hard`, `git checkout .`, `git restore .`, `git clean`, `git add -A`, `git add .` or `git commit -a` there — they take or destroy other sessions' unsaved work. Stage by path. The full rules are in `.claude/context/parallel-work.md`. (Rule given 2026-09-14.)
- `main` is reserved for deliberate production releases only.
- **Work moves through three stages, and each step forward needs the user to say so explicitly.** (Rule given 2026-09-11.)
  1. **Local** — develop and test on the local instance (the Docker bench `hrlocal-bench`). Commit locally if useful, but **do not push**.
  2. **`dev`** — push to `dev` **only when the user explicitly says to push to dev**. Passing tests is not permission, and neither is "go ahead" said about local work. Changing a dev tenant's data or config (site config, `clear-cache`, records) is a dev-stage action too.
  3. **`main`** — push or merge to `main` **only when the user explicitly says to push to main**, after they have tested on `dev`. This keeps `main` in step with what was proven.
  - When local work is done, report it and stop. Batch related revisions into one considered change before asking to push. On 2026-09-10 six pushes to `dev` in an hour — four of them revisions of one label — made deploys cancel each other and left `dev` two commits behind what had been built.
- **Never open a pull request or push against `main`** without that explicit instruction. Working branches target `dev`. (Rule given 2026-09-08 after a pull request against `main` appeared for a working branch.)
- **Fetch `origin/dev` before you start editing, and again before every commit or push.** More than one session can be working on this repository on the same day. On 2026-09-07 two sessions edited the same file; nothing broke, but only by luck.
- **Rebase, never merge**, when bringing in what others pushed (`git fetch origin dev && git rebase origin/dev`; on the working branch `git pull --rebase`).
- **Say out loud when a pull or rebase brought in someone else's work.** Name the commits and files that came in. Never absorb them quietly. On 2026-09-08 a force-push rewrote a working branch and hid a 30 KB block of obfuscated JavaScript inside three `postcss.config.js` files, plus unrelated font files; it was caught only because the incoming diff was read. Read every incoming diff before building or pushing it.

---

## 2. Mandatory change process — in this exact order

Every change follows these steps in order. Do not skip or reorder them.

**Before writing a single line of code:**

1. **Impact analysis** — cover all four dimensions before opening any file:
   - *Functional*: cross-modular impact (alvoraa_goals, grace_compensation, hrms, erpnext), persona impact (CXO / HR Manager / Employee), HRMS domain impact (leaves, attendance, payroll, appraisals, org structure). Grep all callers of every function being changed.
   - *Non-functional*: evaluate the change against each NFR dimension below and state explicitly whether the change improves, degrades, or is neutral for each one:
     - **Performance** — query count, payload size, render time, N+1 risks, cache hit rate
     - **Security** — permission checks, injection surface, data exposure, `ignore_permissions` scope
     - **Reliability** — error handling, edge cases, graceful degradation, hook side-effects
     - **Scalability** — behaviour under high employee count, multi-company, concurrent requests
     - **Maintainability** — readability, coupling, duplication, testability
     - **Data integrity** — stale data risk, cache invalidation correctness, transaction boundaries
     - **Compliance / privacy** — PII exposure, role-based data scoping

2. **Propose strategy** — present the approach, flag risks and trade-offs, suggest the best engineering path. Apply senior developer judgment: anticipate consequences (e.g. cache invalidation strategy, stale data risk, hook side-effects) without being asked. Do not surface half-solutions that require the user to ask the obvious follow-up question.

3. **Wait for explicit approval** — user reviews the strategy and approves, adjusts, or redirects. "Go ahead with all changes" is approval to implement, not to skip steps 4–7.

**After implementation:**

4. **Run tests** — `bench run-tests --app <app>` for any changed Python module; manually trace all affected UI flows for JS/HTML changes.
5. **Senior architect review** — correctness, edge cases, regressions, security, consistency across all touched files. Re-check each NFR dimension against the actual code written, not just the proposal.
6. **Present findings** — summarise test results, review outcome, NFR assessment before vs. after, confirm readiness.
7. **Wait for deploy approval** — explicit "go ahead" required before any server command.

**The checklist runs BEFORE `git commit`. Committing is part of the deployment pipeline.**

**Fixing a bug and deploying it are two separate steps. "Fix this" is not deploy permission.**

**Senior developer standard:** Anticipate issues before being asked. If a change introduces a caching layer, the invalidation strategy must be defined in the same proposal. If a change touches a shared doctype, cross-module impact must be listed. Do not surface half-solutions that require the user to ask the obvious follow-up question.

Deploy commands that require explicit approval before running:
- `docker cp` (copying files into a container)
- `bench clear-cache` / `bench migrate` / `bench build`
- `nginx -s reload`
- Any `git push` to a remote branch
- Any `scp` or file transfer to the production server

---

## 3. Production environment — do not touch

- **Never modify or delete anything inside `/var/www/html/hr-app`** on the server.
- **Never interrupt, change, or take down the production application** at `https://alvoraa.co/`.
- Production server: see `deploy/server.env` (git-ignored — never commit this file)
- Live domains: `alvoraa.co`, `dev.alvoraa.co`, `minda.alvoraa.co`
- Do not cite `alvoraa.co` as a live URL — it was renamed; current domain is `alvoraa.co`.

---

## 4. Code approach — Frappe-first, no over-engineering

- **All changes must follow the Frappe framework** — use `frappe.get_doc`, `doc.insert`, `doc.submit`, `frappe.get_all`, `frappe.whitelist`, child-table patterns, `frappe.throw`, etc. Never bypass the ORM with raw SQL when an ORM equivalent exists.
- **Reuse Frappe HR and ERPNext doctypes** — before creating any custom field or doctype, check whether Frappe HR or ERPNext already provides it. Examples: `Leave Application`, `Expense Claim`, `Expense Claim Detail`, `Leave Allocation`, `Salary Slip`, `Expense Claim Type`, `Leave Type`, `Employee`, `Shift Type`, `Attendance`. Use these; do not invent parallel structures.
- Organisation-level config belongs in Frappe Global Defaults or HR Settings — not hardcoded logic.
- Before proposing any change, ask: does Frappe HR or ERPNext already handle this? What is the cross-module impact?
- Think from three personas: **CXO** (sees all companies), **HR Manager** (single/multi company), **Employee** (own company only).
- No backwards-compatibility shims, no feature flags, no abstractions beyond what the task requires.
- **Never over-engineer.** Build the smallest thing that fully meets the approved requirement, and nothing else. The full rules — the cost ladder (already there → configuration → customisation → new code → new DocType → new app), the banned list, and the subtract pass — are in `.claude/context/no-over-engineering.md`, and they bind every agent.

---

## 5. Demo scripts — git isolation

- All demo/seed scripts live in the `demo/` folder, which has a `merge=ours` `.gitattributes` driver.
- The `demo/` folder must never land in `main` during a merge. If a new demo script is added on `dev`, add a matching empty stub to `main` in the same session.
- Register the merge driver locally before merging: `git config merge.ours.driver true`.

---

## 6. Write in simple language

Use plain, everyday English. Short sentences. This applies to every reply, every
explanation, and every commit message.

**Do:**

- Say what happened, then what it means, then what to do next.
- Use short sentences. One idea per sentence.
- Explain a technical word the first time it appears, in a few plain words.
  Example: "a ReferenceError — the code asked for something that does not exist".
- Lead with the answer. Put the detail after it.
- Use a small table or a short list when comparing things.
- Say "I do not know" or "I could not check that" when it is true.

**Do not:**

- Do not use jargon when a normal word works. Say "stopped working", not
  "regressed". Say "runs by itself", not "idempotent".
- Do not use long words to sound careful. Say "use", not "utilise".
- Do not write a wall of text. Break it up.
- Do not hide bad news in the middle of a paragraph. Put it first, in bold.
- Do not explain how clever the fix was. Explain what it does.

**Explain every outcome through one worked example** (rule given 23 Dec 2026): one made-up
person doing one real thing, in numbered plain steps, before and after, with a small table of who
is affected. The full shape is `.claude/context/explain-the-outcome.md`, binding on every agent.

**A good test before sending:** could a smart person who does not work on this
codebase follow it? If not, rewrite it.

If something really is complex, say so in one plain sentence, then break it into
steps. Complexity is not a reason for complicated language.

---

## 7. The agent team

Nine specialist agents live in `.claude/agents/`. They inherit everything above — §2's
change process, §3's production rules, §4's Frappe-first approach and §6's plain
language are binding on all of them. **They recommend; the user decides.** No agent
approves work, and none deploys.

| Agent | Owns |
|---|---|
| `hrms-product-manager` | What is worth building and in what order — current state, market demand and Kano priorities; the brief, with competitive analysis and persona enhancements; and the **final review** before the go-ahead — persona needs met, spec followed, uncovered cross-functional / usage-bias / psychology scenarios listed (`/slice-build` step 5c) |
| `hrms-ux-designer` | The opportunities scan behind the brief, and the design with a mandatory clickable prototype for review. Learns from feedback between runs |
| `hrms-business-analyst` | The testable spec — gap analysis, user stories, acceptance criteria, traceability |
| `hrms-security-privacy-engineer` | Security and privacy requirements before the spec, and their verification at review; threat models, CI gates, incident readiness |
| `hrms-devops-engineer` | Performance and security advice at every stage, based on what the change introduces; the release plan. Advises only |
| `hrms-fullstack-engineer` | Impact analysis, strategy, then the code — on the local instance first |
| `hrms-test-automation-engineer` | Automated proof, including permissions and every security, privacy and DevOps requirement |
| `hrms-technofunctional-reviewer` | The senior architect review — step 5 |
| `portal-video-maker` | Short how-to videos of the portal, always in two languages: Hinglish (Microsoft Swara) and English (Microsoft Neerja), recorded on the local bench with made-up people only. Uses the kits in `~/hrlocal-data/video-kit` and `video-kit-en`; runs on Sonnet to keep cost low. **Videos are made only when the user asks for them** (rule given 17 Dec 2026; replaces the 6 Dec rule that every delivery needs both). When asked, always both languages — `/slice-build` step 5b |

Shared context they all read, in `.claude/context/`:

- `verify-before-you-say-it.md` — §0 above in full: the seven habits, the real failures
  behind each one, and the read-back questions before any report goes out
- `explain-the-outcome.md` — §6 in practice: every outcome explained through one made-up
  person doing one real thing, before and after, with a who-is-affected table
- `change-process.md` — §2 above, expanded so every agent applies it the same way
- `frappe-conventions.md` — §1, §3, §4 and §5 above, expanded
- `product-context.md` — who we serve, build status, competitive frame
- `no-over-engineering.md` — §4's "never over-engineer" rule in full: the cost ladder,
  the banned list, what is never a plan, and the mandatory subtract pass
- `nfr-budget.md` — the numbers behind §2's non-functional dimensions
- `security-compliance-baseline.md` — DPDP, CERT-In, ISO, SOC 2, GDPR, EU AI Act
- `compliance-feature-map.md` — the features that make those obligations real
- `definition-of-ready-done.md` · `handoff-contract.md` — the gates and the artifacts
- `ux-learnings.md` — what feedback has taught the UX designer; it reads this first and
  adds to it after every run
- `new-frappe-app-checklist.md` — what each agent must check when a slice installs an
  existing Frappe app, learned from the Frappe Learning walkthrough
- `parallel-work.md` — how the engineer and the test engineer work alongside other
  sessions and developers without clashing or losing anyone's work: own worktree, work
  board, safe git commands, hot-file rules, conflict checks, and what to confirm before
  a push

Work runs through three skills, and **every gate is the user's**:

- `/product-priorities` — current state, pending and new features, market demand and a
  Kano priority order → **you choose what becomes a slice**
- `/slice-start` — UX opportunities scan and DevOps first look → brief → **you approve the
  brief** → design with a clickable prototype → **you agree the design** → security,
  privacy and DevOps requirements → functional spec with user stories
- `/slice-build` — impact analysis with the DevOps view → **you approve the strategy** →
  build locally → tests → review, security review and release readiness together →
  PM final review (personas, spec, uncovered scenarios); feature videos only when you ask →
  **you decide to push to dev**, and later **to main**

Work is organised as slices in `docs/slices/<id>/`. The order and the files are set out
in `.claude/context/handoff-contract.md`.

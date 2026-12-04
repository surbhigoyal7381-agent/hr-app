# 095 Employee loans — PAUSED (4 Dec 2026)

**Surbhi, 4 Dec 2026:** "since the feature of requesting advance is already there let's wait for this feature of loan based on the actual policy of DTC."

Paused before the functional spec. No code written. Restart from step 8 of /slice-start (business analyst) once DTC's real loan policy is in hand — re-check every decision below against it first.

## Done
- 01a UX opportunities scan · 07 DevOps §1-3 (OPS-1..29)
- 01 brief, approved, with founder decisions (approver default owner, now a setting; interest-free; EMI on slip AND Workings report; annual = base × 12; one open loan; first EMI = month after approval)
- 01b design + prototype v2, notifications and approver setting: https://claude.ai/artifact/TF7PngG2hvBykEHub2pMnt (v1 design approved; v2 not yet confirmed)
- 01c security & privacy requirements (SEC/PRIV), incl. Code on Wages s.18 finding

## Open when restarting
- **Counsel (blocks switch-on):** Code on Wages 2019 s.18 (in force 21 Nov 2025, replaced the Payment of Wages Act) allows deduction of advances; loans only for house-building or government-approved purposes; 50% cap. Read from secondary sources, not the official text. Also: consent when approved for less; recovery at exit.
- Founder questions: who may change the approver setting (security: System Manager only); waiting requests on approver change (move vs close); % limit with a manager/role approver; per-company vs per-site setting; email on DTC; WhatsApp; "loan" on lock screen; last-EMI reminder; owner's own loan.
- Likely simpler path to weigh: extend the existing Request Advance (portal requests.html / hr_api.py) with instalments, if DTC's policy is really an advance.

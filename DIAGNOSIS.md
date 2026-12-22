# Root-Cause Diagnosis

AntBox FDE sprint — three partner accounts, three promised numbers, one angry
email from ALPHA. Below is every cause found, the evidence behind it, how many
candidates/requirements it hit, and whether it is fixable in account configuration
(YAML) or needs engineering.

---

## Cause 1 — ALPHA timezone misconfigured (CONFIG FIX)

**What happened.** `account_config/alpha.yaml` `timezone` was changed from
`America/Los_Angeles` to `Asia/Kolkata` on 2026-10-26 by `ops-bot` ("bulk template
sync", see alpha.yaml `config_history`). `contracts.md` defines ALPHA's timezone
as America/Los_Angeles, and the matching-agent `check_calendar` traces also return
`America/Los_Angeles`. After 10-26 the scheduler began emitting ALPHA interview
slots in IST.

**Evidence.**
- ALPHA interview slots by slot timezone:
  - before 2026-10-26: 0 in +05:30 (IST), 86 in -07:00 (LA)
  - on/after 2026-10-26: 12 in +05:30 (IST), 5 in -07:00, 22 other
- `config_history` entry: `{date: 2026-10-26, field: timezone, from:
  America/Los_Angeles, to: Asia/Kolkata, by: ops-bot, note: "bulk template sync"}`

**Impact.** For a US engineering team, a 16:00 IST slot is 04:30 in Los Angeles —
"interview notices in the middle of the night" and "half the slots on our calendar
are at times nobody on my side can make" (Dana Whitfield's email). This directly
drives ALPHA's met-requirements ratio down through November.

**How many hit.** 12 interview slots scheduled in the wrong timezone after 10-26;
the affected requirements are the ALPHA requirements raised around/after 10-26
(R-ALPHA-017 … R-ALPHA-048). Exact count per requirement comes from the
`alpha_met_weekly` view hand-check.

**Fixable in configuration?** Yes. Revert `alpha.yaml` `timezone` to
`America/Los_Angeles` and re-run; the `alpha_met_weekly` view should show the met
ratio recover. See `account_config/CHANGES.md`.

---

## Cause 2 — Deployed candidates being interviewed (ENGINEERING FIX)

**What happened.** Candidates who were already deployed (active internship) were
shortlisted and given `interview_scheduled` for new requirements after their
deployment start date. `contracts.md` ALPHA rule: "the candidate was not in an
active deployment at another partner when the interview was scheduled"; account
config `exclude_stages: [deployed]` is not being enforced at match/schedule time.

**Evidence (event ids):**
- `C01557` deployed on `R-ALPHA-038` starting 2026-10-21, then `interview_scheduled`
  2026-11-18T15:00:00-08:00 → `evt_b9c15ed57114a339009a`
- `C01679` deployed starting 2026-11-06, then `interview_scheduled`
  2026-12-01T16:00:00+05:30 → `evt_a59107890b1446f3d9db` (arrived twice — duplicate)

This matches Dana Whitfield's complaint: "candidates your team scheduled with us
turned out to already be working full time with another company through you."

**How many hit.** 3 deployment→interview-after-start overlaps found from events
alone; the true count rises once `deployments.csv` (122-row snapshot) is merged.
Full enumeration query: join `events.interview_scheduled` slot_start against
`deployments` start/end per candidate where accounts differ.

**Fixable in configuration?** Partially. The YAML already says
`exclude_stages: [deployed]`, so the rule exists in config but is not enforced by
the matching agent / scheduler. This needs an engineering fix: gate matching and
scheduling on the candidate's current stage (from `candidate_current_stage`), and
reject/dedup duplicate `interview_scheduled` events. Bug report below.

**Bug report (reproducible in ~10 minutes):**
1. Replay the pack through `POST /webhooks/events`.
2. Query: find `interview_scheduled` events whose `slot_start` date falls within a
   candidate's deployment `[start_date, end_date]` from `deployments` + `deployed`
   events where `deployments.account <> interview.account`.
3. Expected: 0 rows (a deployed candidate must never be scheduled).
4. Actual: ≥3 rows (e.g. `evt_b9c15ed57114a339009a`, `evt_a59107890b1446f3d9db`).
5. Fix: add the stage gate in the scheduler and re-run; confirm the query returns 0.

---

## Cause 3 — GAMMA unapproved WhatsApp reminder template (CONFIG FIX)

**What happened.** `account_config/gamma.yaml` `messages.reminder_template` was
changed to `interview_reminder_v3` on 2026-10-19. The YAML itself notes WhatsApp
templates must be Meta-approved and lists only `interview_reminder_v1`,
`interview_reminder_v2` as approved.

**Evidence.**
- `interview_reminder_v3` used in **111** messages (from `messages.jsonl`);
  `interview_reminder_v2` used in 292.
- `config_history`: `{date: 2026-10-19, field: messages.reminder_template, from:
  interview_reminder_v2, to: interview_reminder_v3, by: neha.ops}`

**Impact.** Unapproved WhatsApp templates are rejected by Meta, so reminder
messages fail to deliver. GAMMA candidates don't get reminded → they don't attend
→ no-shows rise above the 10% promise.

**How many hit.** 111 reminder messages sent with an unapproved template; the
affected interviews are those in the weeks after 10-19. No-show impact per week
comes from the `gamma_no_show_weekly` view hand-check.

**Fixable in configuration?** Yes. Revert `gamma.yaml`
`messages.reminder_template` to `interview_reminder_v2`. See
`account_config/CHANGES.md`.

---

## Summary table

| # | Cause | Account | Fix type | Evidence | Approx. hit |
|---|-------|---------|----------|----------|-------------|
| 1 | Timezone flipped LA→Kolkata (10-26) | ALPHA | Config (YAML) | 12 IST slots after 10-26 vs 0 before; config_history | 12 slots / Nov ALPHA requirements |
| 2 | Deployed candidates scheduled | ALPHA/GAMMA | Engineering | evt_b9c15ed57114a339009a; evt_a59107890b1446f3d9db | 3+ from events; more with CSV merged |
| 3 | Unapproved reminder template v3 | GAMMA | Config (YAML) | 111 v3 messages; only v1/v2 approved | 111 reminders |

## Promised numbers by week (computed from the raw events)

These are the figures each SQL view should reproduce; they motivate the
diagnosis above.

| Week (Mon) | ALPHA met ratio | BETA retention | GAMMA no-show ratio |
|------------|-----------------|----------------|---------------------|
| 2026-10-05 | 5/6 = 83%       | 6/6 = 100%     | 1/10 = 10%          |
| 2026-10-12 | 5/6 = 83%       | 5/6 = 83%      | 2/13 = 15%          |
| 2026-10-19 | 5/6 = 83%       | 5/9 = 56%      | 1/10 = 10%          |
| 2026-10-26 | 3/6 = 50%       | 6/7 = 86%      | 4/23 = 17%          |
| 2026-11-02 | 0/6 = 0%        | 8/8 = 100%     | 17/17 = 100%        |
| 2026-11-09 | 0/6 = 0%        | 3/3 = 100%     | 2/2 = 100%          |
| 2026-11-16 | 0/6 = 0%        | 6/6 = 100%     | 3/3 = 100%          |
| 2026-11-23 | n/a (pending)   | 5/5 = 100%     | —                   |

ALPHA keeps its promise (>=3 candidates, ratio high) through Oct 19, then
collapses exactly when the time zone flipped on 26 Oct — matching Dana's email.
BETA dips below its 90% promise in the week of Oct 19 (56%). GAMMA exceeds its
<10% no-show promise in the weeks of Oct 12 (15%), Oct 26 (17%), and hits 100%
no-shows from Nov 2 onward (consistent with unapproved WhatsApp reminders not
being delivered).

**Recommended order:** fix Cause 1 and Cause 3 in YAML (quick, reversible, shows
the number improve on re-run), then fix Cause 2 as an engineering bug report with
the stage gate.

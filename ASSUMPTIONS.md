# Assumptions

Judgment calls made while building this solution, one line per assumption why
(contracts.md: "Where a rule is silent, decide, and write your decision in
ASSUMPTIONS.md").

**Data / ingestion**
1. Current candidate stage = the type of the event with the latest `ts` (event
   time, not arrival time) for that candidate; ties broken by `event_id` DESC.
   Why: README says "Arrival order is not the order things happened," so the
   stage must be derived from event time to stay correct when events arrive out
   of order.
2. Event idempotency key = `event_id`; `INSERT ... ON CONFLICT (event_id) DO
   NOTHING`. Why: the pack contains exact duplicate event ids (observed) and the
   service must be replay-safe.
3. Two schema versions are supported: v1 flat (`event_id`, `type`, `ts`) and v2
   nested (`id`, `event_type`, `occurred_at` epoch-ms, `data.*`). Why: both are
   present in the pack (~1,234 v2 events).
4. Malformed/unparseable events and events with unknown types go to
   `dead_letter_events` with a reason; the endpoint never crashes or silently
   drops. Why: hard rule — reject malformed into a dead-letter table.
5. v2-only event type `interview.feedback_added` is stored but not used in the
   three promised-number views (contracts count scheduled/attended only). Why:
   contracts define interviews via `interview_scheduled` / `interview_attended`.

**ALPHA (view `alpha_met_weekly`)**
6. ALPHA's timezone is `America/Los_Angeles` per `contracts.md` (the source of
   truth), overriding the current `alpha.yaml` which wrongly says Asia/Kolkata.
   Why: contracts.md is "the exact counting rules."
7. "5 business days after raised" counts from the day after the raise date,
   Mon–Fri in ALPHA's local time; the raise day itself is not counted.
   Why: "no later than 5 business days after the requirement was raised."
8. "Candidate not in an active deployment at another partner" = deployment
   `account <> 'ALPHA'` covering the scheduled slot date. Deployments come from
   `deployments.csv` (snapshot 2026-10-04) plus `deployed`/`offboarded` events.
   Why: Dana's email is about candidates "working full time with another company
   through you."
9. Rescheduled interviews: only the latest `interview_scheduled` per
   (requirement, candidate) by `ts` counts. Why: explicit contracts rule.
10. End of data = `max(ts)` across all events. A requirement whose 5-business-day
    deadline falls after end of data is PENDING and left out of the denominator.
    Why: explicit contracts rule.

**BETA (view `beta_retained_weekly`)**
11. Day 90 = `start_date + 90 calendar days`. Retained = `end_date IS NULL OR
    end_date > day90` ("had not ended on or before day 90").
    Why: explicit contracts rule.
12. Week bucket = the week day 90 falls in, Monday–Sunday in Europe/Berlin time.
    Why: contracts run weeks Mon–Sun; BETA is Europe/Berlin.
13. Deployments unified from `deployments.csv` plus post-snapshot `deployed`
    events, deduped by `deployment_id` (csv wins on conflict). Why: README notes
    the csv is a snapshot; anything after arrives as events.

**GAMMA (view `gamma_no_show_weekly`)**
14. An interview = the latest `interview_scheduled` per (candidate, requirement)
    by `ts`; its `slot_start` week (Mon–Sun, IST) is the bucket. Why: explicit
    reschedule rule.
15. No-show = no `interview_attended` event exists for that (candidate,
    requirement) pair at all. Why: explicit contracts rule ("no attended event
    for that candidate and requirement").

**Diagnosis**
16. Cause 2's "another partner" uses account mismatch; same-account re-schedules
    of a deployed candidate are counted separately by the engineering query but
    the ALPHA contract only forbids deployments at *another* partner.

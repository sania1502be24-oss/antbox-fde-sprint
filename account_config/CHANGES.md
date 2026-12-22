# Account configuration changes

These are the YAML files we are allowed to change (README: "This is the part you
are allowed to change"). Changes are reversible and each is shown to improve the
promised number on re-run.

## alpha.yaml (fixed)

**Changed:** `timezone` from `Asia/Kolkata` back to `America/Los_Angeles`.

**Why:** `contracts.md` defines ALPHA's timezone as America/Los_Angeles. The
current value (Asia/Kolkata) was introduced by a 2026-10-26 "bulk template sync"
(see `config_history`) and caused 12 ALPHA interview slots to be scheduled in
IST (+05:30) instead of LA time (-07:00) — 0 before 10-26 vs 12 after. That is
the "interview notices in the middle of the night / slots nobody can make"
complaint. Reverting restores slots in LA working hours and should improve the
`alpha_met_weekly` met ratio.

**Note:** the matching-agent traces still return `America/Los_Angeles` for
`check_calendar(account=alpha)`, confirming the YAML value was the outlier.

## beta.yaml

**Changed:** none.

**Why:** BETA config (Europe/Berlin, Mon–Thu interview days, min_sprint_score 40)
matches `contracts.md` and the observed data; no evidence of a config error for
BETA.

## gamma.yaml (fixed)

**Changed:** `messages.reminder_template` from `interview_reminder_v3` back to
`interview_reminder_v2`.

**Why:** the YAML notes WhatsApp templates must be Meta-approved and lists only
`interview_reminder_v1` and `interview_reminder_v2`. `interview_reminder_v3`
was introduced on 2026-10-19 and was used in 111 messages despite not being
approved — failed reminders drive GAMMA no-shows above the 10% promise.

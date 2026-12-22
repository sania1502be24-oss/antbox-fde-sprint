Internal note — for the AntBox team (5 lines)

Facts (same as the partner reply, from the event pack):
- ALPHA time zone was flipped America/Los_Angeles → Asia/Kolkata on 26 Oct; 12
  interview slots were booked in IST after that date (0 before).
- 3 candidates were interviewed while already deployed (evidence:
  evt_b9c15ed57114a339009a, evt_a59107890b1446f3d9db; more once deployments.csv
  is merged).
- GAMMA reminder template interview_reminder_v3 used 111× though only v1/v2 are
  Meta-approved.

What we need from whom:
- Engineering: ship the stage gate that blocks scheduled interviews for deployed
  candidates (bug report ready).
- Ops: confirm the alpha.yaml / gamma.yaml reverts are deployed to staging and
  re-run the weekly views to show the numbers recover.
- FDE (me): send Dana the updated met-ratio by Friday 4 December.

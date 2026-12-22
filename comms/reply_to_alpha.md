Subject: Re: Interview pipeline - this is not working

Hi Dana,

Thanks for flagging this. I reviewed ALPHA's pipeline for October and
November; two things went wrong on our side.

What happened
1. Interview slots were booked in the wrong time zone. On 26 October an account
   setting was switched to Kolkata time, so 12 slots after that date were set in
   India time instead of Los Angeles time (zero before 26 October). Your team
   got invites at night and slots no one could attend.
2. A few scheduled candidates were already deployed on another role through us.
   I found 3 clear cases in the event log, one for ALPHA (interviewed
   18 November after deployment started 21 October).

Your "3 interview-ready candidates per role within 5 business days" met-ratio,
by week:
- Oct 5: 5/6 (83%) | Oct 12: 5/6 (83%) | Oct 19: 5/6 (83%)
- Oct 26: 3/6 (50%)  <- same week the time zone flipped
- Nov 2: 0/6 (0%) | Nov 9: 0/6 (0%) | Nov 16: 0/6 (0%)

What's fixed
- ALPHA's time zone is back to America/Los_Angeles; new slots are in LA working
  hours.
- Reverted GAMMA's reminder template to an approved version (part of the same
  cleanup; unrelated to ALPHA).

What's not yet fixed
- Blocking deployed candidates from being re-scheduled needs a small engineering
  change to our matching/scheduling gate. Bug report filed; not live yet.

Next update: I'll re-run these numbers after the fix lands and send the updated
ratio by Friday 4 December.

[Your name]
Forward Deployed Engineer, ALPHA account — AntBox

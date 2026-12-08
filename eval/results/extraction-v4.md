# v4: rule for tasks implied by votes

Change from v2c (one change): when a vote passes that authorizes or directs the organization to act, such as accepting a grant, signing a lease or creating a program, the model lists it as a decision AND as one follow-up action item. The owner is the responsible department or role. See prompt-v4.md. The rule was written after seeing the Boston misses, so Boston no longer counts as clean held-out data for this change.

Results are means of 3 runs per meeting (runs/v4-r1..r3, runs/v4-summary.json).

| Metric | v2c, all 10 | v4, all 10 | v2c, held-out 6 | v4, held-out 6 | v2c, 5 held-out without Boston | v4, 5 held-out without Boston |
| --- | --- | --- | --- | --- | --- | --- |
| Action recall | 81% | 96% | 77% | 98% | 96% | 97% |
| Action precision | 96% | 98% | 98% | 100% | 98% | 100% |
| Owner accuracy | 97% | 97% | 96% | 95% | 96% | 94% |
| Deadline accuracy | 92% | 92% | 90% | 91% | 90% | 88% |
| Decision recall | 84% | 80% | 84% | 81% | 72% | 67% |
| Decision precision | 98% | 100% | 98% | 100% | 96% | 100% |

- Fixed: Boston went from 0-2 of 10 vote-driven tasks to 10 of 10 in every run. The rule added no false action items anywhere.
- Cost: decision recall fell about 4 points. v4 consistently drops informal decisions that v2c sometimes caught, such as "SIG chairs will not be chosen by election" and topic deferrals. The rule's focus on votes seems to narrow what the model counts as a decision.
- Next: run the v3 check pass on top of v4, which recovered these quiet decisions before, or reword the rule so it says decisions are not limited to votes.

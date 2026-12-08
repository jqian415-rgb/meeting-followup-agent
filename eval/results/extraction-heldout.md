# Held-out test set: 6 meetings never used to write a prompt

Meetings: OpenStack TC 2025-09-16, Ubuntu Technical Board 2025-03-11, Ubuntu MIR triage 2025-03-11, Boston City Council 2021-12-15, Fedora Council 2026-12-02, Fedora CoreOS 2026-12-02. The keys have 44 action items and 36 decisions. Each key was drafted by one Claude session and audited by another (see ../../audit/README.md). Results are means of 3 runs, with the lowest and highest run in brackets.

| Metric | v2c | v3 (check pass) | v2c without Boston | v3 without Boston |
| --- | --- | --- | --- | --- |
| Action recall | 77% (73-80) | 78% (75-82) | 96% | 96% |
| Action precision | 98% (97-100) | 93% (90-97) | 98% | 93% |
| Owner accuracy | 96% (94-100) | 95% (92-100) | 96% | 96% |
| Deadline accuracy | 90% (86-94) | 88% (83-91) | 90% | 90% |
| Decision recall | 84% (81-89) | 94% (92-97) | 72% | 90% |
| Decision precision | 98% (94-100) | 86% (81-92) | 96% | 85% |

All 10 meetings pooled (65 action items, 44 decisions):

| Metric | v2c | v3 |
| --- | --- | --- |
| Action recall | 81% (78-83) | 84% (82-86) |
| Action precision | 96% | 91% (90-93) |
| Owner accuracy | 97% (96-98) | 96% (95-98) |
| Deadline accuracy | 92% (89-94) | 91% (88-93) |
| Decision recall | 84% (82-89) | 95% (93-98) |
| Decision precision | 98% (95-100) | 86% (84-89) |

Findings
- Almost all missed action items are in Boston. The key follows the guide rule that an authorizing vote creates a task: "accept and expend this grant" gives the department a task to administer it. The models list these only as decisions, and found 0 to 2 of 10. The check pass did not fix this. It is a definition gap worth a prompt rule, or a product decision to drop such tasks.
- Outside Boston, action recall is 96% and precision 98%, so v2c generalizes to new meeting types.
- The check pass again raises decision recall (84% to 94%) at a cost of about 12 points of decision precision, and adds no action recall. This matches the single held-out meeting from before.
- Decisions missed most often are quiet ones: deferrals ("not a TB topic for now"), assignments ("review is assigned to didrocks"), and chair swaps.

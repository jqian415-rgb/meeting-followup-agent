# Follow-up tracker (portfolio project #3)

Takes the action items from meeting N and reads meeting N+1's transcript to label each one done / in_progress / slipped / dropped / not_mentioned, with a verbatim supporting quote.

- Pairs (6 groups, 41 items): OpenStack TC 2025-04-29→05-06 and 09-16→09-23; Ubuntu MIR 2025-03-11→03-18; Ubuntu TB 2025-03-11→03-25; Fedora Council 2026-11-18→12-02; Fedora CoreOS 2026-11-25→12-02. Transcripts in transcripts/ (sources in each file's first line).
- Input items: taken from the meeting-pipeline answer keys (pairs 1-4) or newly drafted (pairs 5-6), so this tests the tracker alone.
- Key: keys/pair-*.json, AI-drafted by Claude, then independently AI-audited by a separate Claude session (audit/audit-v1.json; 3 of 3 proposed changes applied). Not hand-checked. Guide: LABELING-GUIDE.md.
- Gold mix: 23 not_mentioned, 9 done, 6 slipped, 3 in_progress, 0 dropped.
- v1 baseline: v1/prompt-v1.md, 3 runs in fresh Sonnet subagents (runs/v1-r*), scored with scripts/score.py.

## v1 baseline (3 runs)
| Metric | r1 | r2 | r3 |
| --- | --- | --- | --- |
| Strict status accuracy | 88% | 90% | 90% |
| Lenient accuracy (key's acceptable alternatives allowed) | 95% | 100% | 100% |
| False "done" | 0 | 0 | 0 |
| not_mentioned precision / recall | 92 / 100 | 92 / 96 | 96 / 96 |
| Evidence quotes found verbatim in transcript | 100% | 100% | 100% |

Only real error (run 1, 2 items): OpenStack 09-16 A1/A3 marked slipped because follow-on work was pushed to next week, although the item itself (start/bump the threads) was done.
Takeaway: with clean input items, status tracking is near ceiling on this set; strict misses sit on items the key itself marks as ambiguous. The harder, more realistic test is end-to-end: feed the tracker the v4 pipeline's own extracted items.

## End-to-end: v4 pipeline extracts the items, then the tracker labels them (3 runs)
Meeting N items come from the v4 pipeline's own runs (meeting-pipeline/runs/v4-r*; Fedora N meetings newly run with v4 into runs/v4x-r*), not from the key. Key items are matched to extracted items with the meeting-pipeline matcher (scripts/score_e2e.py; matches spot-checked). Results in runs/e2e-summary.json.

| Metric | r1 | r2 | r3 |
| --- | --- | --- | --- |
| Key items the pipeline extracted | 95% | 95% | 88% |
| End-to-end correct status, strict | 88% | 88% | 80% |
| End-to-end correct status, lenient | 95% | 95% | 88% |
| Status correct on items that were extracted (lenient) | 100% | 100% | 100% |
| False "done" | 0 | 0 | 0 |
| Extra items not in the key (all labeled not_mentioned) | 7 | 4 | 4 |

- Every end-to-end miss came from extraction, not tracking. Items most often missed: OpenStack's group SIG cleanup push (all 3 runs) and, in run 3, four OpenStack Sep 16 items, including the yaql import, which was done by the next meeting.
- Extra items never produced a false "done". A few recur in all 3 runs (e.g. Ubuntu MIR "review the nghttp3 MIR"), which may be items the meeting-pipeline key missed.
- Takeaway: the tracker step is reliable on this set; the weak link in the chain is extraction recall on informal or group-owned tasks.

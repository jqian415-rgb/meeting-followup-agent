# Follow-up tracker labeling guide (v1.0, 2026-12-07)

Input: the action items from meeting N (taken from the meeting-pipeline answer keys, so the tracker is tested on its own, not on extraction errors) and the full transcript of meeting N+1 (the next meeting of the same group).

For each item, choose one status based ONLY on the N+1 transcript:

| Status | Use when the N+1 transcript... |
| --- | --- |
| done | says the task was completed (e.g. "relayed", "I did follow up", a link to the finished thing, "can be marked complete"). Waiting for someone else's reply after the owner did their part still counts as done. |
| in_progress | shows concrete work started but not finished (a patch sent, initial feedback gathered, a PR opened) and the item is still open. |
| slipped | says the item is not done, with no real progress, but still intended: "carry over", "still working on it" with nothing to show, "no progress", "will check later today". |
| dropped | says the item is abandoned, no longer needed, or handed to someone else. |
| not_mentioned | contains no statement about this item. Do not infer completion from silence or from related topics. |

Rules
1. Evidence must be a verbatim quote (one line, or part of one) from the N+1 transcript, with its timestamp. not_mentioned has no evidence.
2. Match on the task, not just the topic: a meeting that discusses the same subject without saying anything about the task's status is not_mentioned.
3. Where two statuses are both defensible, the key gives one primary status and lists the other under `acceptable`. Scoring reports strict (primary only) and lenient (primary or acceptable) accuracy.
4. A false "done" (calling an item done when the key says it is not done and done is not acceptable) is the costliest error for a PM, so it is reported on its own.

Keys were drafted by Claude before any model output was seen, and are audited by a separate Claude session. They are AI-drafted and AI-audited, not hand-checked.

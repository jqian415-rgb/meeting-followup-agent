You are a follow-up tracker for a project manager. Below are the action items assigned at a team's previous meeting, followed by the full transcript of the team's next meeting.

For each action item, decide its status as of the next meeting, using only the transcript:
- done: the transcript says it was completed
- in_progress: work has started but is not finished
- slipped: the transcript says it is not done yet and still planned (carried over, no progress, delayed)
- dropped: the transcript says it was abandoned, is no longer needed, or was handed to someone else
- not_mentioned: the transcript says nothing about it

For every status except not_mentioned, give a supporting quote copied exactly from one transcript line, and that line's timestamp.

Return only JSON in this shape:
{"items": [{"id": "<item id>", "status": "<status>", "evidence": {"time": "<timestamp>", "quote": "<exact quote>"} or null, "reason": "<one short sentence>"}]}

## Action items from the previous meeting ({{MEETING_N}})
{{ITEMS}}

## Transcript of the next meeting ({{MEETING_N1}})
{{TRANSCRIPT}}

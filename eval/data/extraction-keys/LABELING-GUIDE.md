# Labeling guide (meeting-to-action answer keys)

Label two things: decisions and action items. When in doubt ask: "Would a program manager put this in the tracker or the status report?"

| Label | Definition | Counts | Does not count |
|---|---|---|---|
| Decision | The group settles a question, so the outcome stands until someone reopens it | A vote that passes or fails; "we'll go with option B"; a chair's ruling nobody objects to | A proposal still under debate; one person's opinion; procedural steps such as calling the roll |
| Action item | A concrete task someone will do after the meeting | "I'll send the draft by Friday"; "Staff will report back next month"; a motion that directs someone to act | Work already done; a vague wish ("we should think about that"); a question asked during the meeting and answered there |

- One task, one item. Split "Ana will draft the memo and Raj will review it" into two items.
- Implied tasks count only when the owner is clear. A motion that authorizes the City Manager to sign a lease creates an action item for the City Manager.
- Routine procedure is not a decision. Opening a meeting, the pledge and adjournment are left out. Approving minutes and consent agendas are kept as decisions, because they are formal votes.

Field rules
- Owner: the person or role who will do the task, as the transcript names them. Group owner ("staff") allowed. No owner stated or implied: null + flag missing_owner.
- Deadline: YYYY-MM-DD, worked out from the meeting date for relative dates. "This week" = that week's Friday. No date: null + flag missing_deadline. Tied to an event ("before the next meeting"): keep words in deadline_text, fill the date only if the event date is known.
- Source: timestamp or line plus a short exact quote; pick the clearest statement.
- Decision result: for votes, the motion, mover, seconder and tally; unanimous voice vote with no count: "unanimous (voice)".
- Name errors in caption transcripts: label the person the speaker clearly meant.

Key sections and how they are scored
- decisions / action_items: scored. A model that misses one loses recall.
- borderline: a reasonable call either way; NOT scored (listing or omitting it is neutral). Use for genuinely ambiguous items.
- excluded: things that look like items but are not; a model that lists one is penalized (false positive). Only put an item here if listing it would clearly be wrong.

Format notes
- Owners: use the name or handle as the transcript shows it (IRC/Matrix nickname, or title and surname for councils).
- Source time: the [HH:MM:SS] or [HH:MM] stamp; for transcripts with no timestamps use "item N" (agenda item number).
- Explicit meeting-bot tags (!agreed, !action, #action, #agreed) are strong evidence but not proof: still apply the definitions (a tagged "action" that is already done, or is only a reminder, is not an action item).

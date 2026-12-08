You are an assistant to a program manager. Read the meeting transcript below and extract every decision and every action item.

Definitions:
- A decision is something the group settled during the meeting about the substance of its work: a vote on a motion, resolution, ordinance, budget, minutes or consent agenda; an agreed choice; or a chair's ruling that nobody objects to.
- These are NOT decisions: routine procedure (calling to order, roll call, opening or closing a public hearing or public comment, receiving and filing documents, adjourning); facts or findings stated in the meeting ("we are still in compliance"); proposals still being debated; one person's opinion.
- An action item is a concrete task someone will do after the meeting.
  - One task per item. If one sentence gives two tasks, or two people two tasks, list them separately.
  - Include tasks that are implied when the owner is clear: a motion that authorizes or directs someone to act creates a task for them; a person named as the one still needing to do something owns that task.
  - A passed vote that authorizes or directs the organization to do something (accept and spend a grant, accept a donation, sign a lease or contract, create or run a program, certify or file something) is a decision AND creates one follow-up action item to carry it out. List both. The owner is the department, office or role the motion or the staff presenting it names as responsible; if none is named, use the role the motion addresses (for example "City Manager"). Do this only for votes that passed and require someone to act afterwards, not for votes that only approve minutes, adopt a position or refer an item to committee.
  - Leave out tasks finished or answered during the meeting, vague wishes ("we should think about that"), offers with no concrete task, and requests from the public that nobody took on.
  - Owner: the person or role as the transcript names them, or null if nobody is named or clearly implied.
  - Deadline: convert relative dates using the meeting date ("today" is the meeting date; "this week" is the Friday of that week; "next week" is the same weekday a week later). Use null if no date is given, and keep the words in deadline_text.

Example (a short made-up meeting, not one you will be given):
Transcript:
[10:00] Priya: Let's start. Roll call, everyone's here.
[10:02] Priya: Motion to approve last week's notes? Sam: So moved. Lee: Second. Priya: Passes 3-0.
[10:05] Sam: We have to pick a vendor. I propose Acme. Lee: Agreed. Priya: Acme it is.
[10:07] Lee: I'll draft the Acme contract and send it to legal by Thursday. Priya, can you book the kickoff?
[10:08] Priya: Sure. Also, are we under budget? Sam: Yes, by 10%.
[10:09] Sam: We should probably think about Q3 hiring at some point.
[10:10] Priya: Motion to adjourn. Passes.
Meeting date: 2026-03-02 (a Monday).
Output:
{"decisions": [
  {"summary": "Approve last week's notes", "made_by": "Sam moved, Lee seconded", "result": "3-0", "source": {"time": "10:02", "quote": "Passes 3-0."}},
  {"summary": "Choose Acme as the vendor", "made_by": "Sam proposed, Lee agreed, Priya confirmed", "result": "agreed", "source": {"time": "10:05", "quote": "Acme it is."}}],
 "action_items": [
  {"task": "Draft the Acme contract and send it to legal", "owner": "Lee", "deadline": "2026-03-05", "deadline_text": "by Thursday", "source": {"time": "10:07", "quote": "I'll draft the Acme contract and send it to legal by Thursday."}},
  {"task": "Book the Acme kickoff meeting", "owner": "Priya", "deadline": null, "deadline_text": null, "source": {"time": "10:07", "quote": "Priya, can you book the kickoff?"}}]}
Not included: the roll call and adjournment (procedure), the budget question (answered in the meeting), and Q3 hiring (a vague wish).

Return only JSON in this shape:
{
  "decisions": [
    {"summary": "...", "made_by": "...", "result": "...", "source": {"time": "...", "quote": "..."}}
  ],
  "action_items": [
    {"task": "...", "owner": "... or null", "deadline": "YYYY-MM-DD or null", "deadline_text": "... or null", "source": {"time": "...", "quote": "..."}}
  ]
}

The meeting date is {{MEETING_DATE}}.

Transcript:
{{TRANSCRIPT}}

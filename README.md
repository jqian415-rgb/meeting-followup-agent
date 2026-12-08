# Meeting Follow-up Agent

An AI agent that keeps meeting commitments from getting lost. Give it the record of a team's last meeting; it finds
the next meeting's public log on its own, works out what happened to every action item, drafts reminders for the people
whose items slipped, and writes the agenda for the following meeting.

It is built directly on the [Claude API](https://platform.claude.com/docs) tool-use loop (no agent framework), so every
decision the model makes is a visible tool call in `out/trace.jsonl`.

[中文说明](README.zh-CN.md)

```
$ meeting-agent agenda --prev eval/data/transcripts/openstack-tc-2025-04-29.txt \
                       --index https://meetings.opendev.org/meetings/tc/2025/ --team "OpenStack TC"
[tool] load_meeting(source=eval/data/transcripts/openstack-tc-2025-04-29.txt)
[tool] list_meeting_logs(index_url=https://meetings.opendev.org/meetings/tc/2025/, pattern=\.log\.html$)
[tool] load_meeting(source=https://meetings.opendev.org/meetings/tc/2025/tc.2025-05-06-17.00.log.html)
[tool] extract_action_items(meeting_id=openstack-tc-2025-04-29)
...
```
(The lines above show the shape of a run; the exact sequence is the model's choice.)

## What makes it an agent, not a pipeline

The earlier versions of this project were fixed pipelines: one prompt in, JSON out. Here Claude runs the loop and chooses
what to do next. Four behaviours depend on that:

| Behaviour | How it works |
| --- | --- |
| **Finds the next meeting itself** | Given an index page (a meetbot directory, an IRC log archive), it lists the logs, picks the first one after the previous meeting, loads it and checks that it is the same team's meeting. |
| **Checks its own quotes, and retries** | Every extracted item carries a source quote. The tool verifies each quote verbatim against the transcript (deterministic code, not the model). If any fail, the agent re-runs extraction with feedback naming the failures, up to 3 attempts, and keeps the best one. Items that still fail are marked *unverified* in the agenda. |
| **Distrusts unsupported statuses** | The tracker must quote the next meeting to claim an item is done, slipped or dropped. Evidence that cannot be found verbatim is flagged, and the agent treats that status as unconfirmed. |
| **Decides who needs a nudge** | It drafts one reminder per owner for slipped items, or for items not mentioned that were due. Drafts are saved to `nudges.md`; nothing is ever sent. |

```mermaid
flowchart LR
    U[CLI: previous meeting + index page] --> A((Claude agent loop))
    A -->|load_meeting / list_meeting_logs| F[Public meeting logs]
    A -->|extract_action_items| X[Extraction prompt v4]
    X --> Q{Quotes verbatim?}
    Q -- no: retry with feedback --> X
    Q -- yes --> A
    A -->|track_followups| T[Tracker prompt v1 + evidence check]
    A -->|draft_nudge| N[nudges.md]
    A -->|write_agenda| G[agenda.md]
```

## Outputs

`out/` after a run:

- `agenda.md`: carried-over items with status and evidence, items done since last time, new items, decisions, open questions
- `nudges.md`: reminder drafts, one per owner, with the reason for each
- `extractions.json`, `followups.json`: the structured data behind the agenda, with `quote_verified` / `evidence_verified` flags
- `trace.jsonl`: every model turn and tool call, with timings and token usage

## Quick start

Requires Python 3.10+.

```bash
git clone https://github.com/jqian415-rgb/meeting-followup-agent.git
cd meeting-followup-agent
python -m venv .venv && source .venv/bin/activate
pip install -e .
```

Credentials stay on your machine and are never written to the repo. Either sign in once with the Anthropic CLI
(`ant auth login`), which the SDK picks up automatically, or set an API key from the
[Claude Console](https://platform.claude.com/):

```bash
export ANTHROPIC_API_KEY=sk-ant-...      # or put it in .env, which is git-ignored
```

Run it:

```bash
# Let the agent find the next meeting on its own
meeting-agent agenda --prev eval/data/transcripts/openstack-tc-2025-04-29.txt \
  --index https://meetings.opendev.org/meetings/tc/2025/ --team "OpenStack TC"

# Or give both meetings (local files or URLs)
meeting-agent agenda --prev eval/data/transcripts/ubuntu-mir-2025-03-11.txt \
  --next "https://irclogs.ubuntu.com/2025/03/18/%23ubuntu-meeting.txt" --team "Ubuntu MIR team"

# The single-step tools are also available on their own
meeting-agent extract eval/data/transcripts/fedora-council-2026-12-02.txt
```

Options: `--model` (agent loop) and `--worker-model` (extraction and tracking calls) default to `claude-opus-5-5`;
`--effort low|medium|high|xhigh|max`; `--max-turns`. Requests opt into the API's server-side refusal fallback; pass
`--no-fallbacks` to turn it off.

A run makes roughly 8 to 15 model calls. Most of the input is the two transcripts, sent to the extraction and tracking calls.

## Evaluation

The two prompts the agent uses as tools were developed and measured before the agent existed, on public meeting
records (open-source project IRC/Matrix meetings, city councils, a UK parliamentary committee). Everything is in
[`eval/`](eval/): transcripts, answer keys, labeling guides, scorers, and the recorded model outputs behind every number below.

**Extraction** (10 meetings, 65 action items, 44 decisions; mean of 3 runs, prompt v4):

| Metric | Score |
| --- | --- |
| Action item recall | 96% |
| Action item precision | 98% |
| Owner correct | 97% |
| Deadline correct | 92% |
| Decision recall | 80% |
| Decision precision | 100% |

Six of the ten meetings were held out while the prompt was being written. On those six, v2c → v4 raised action recall
from 77% to 98%; most of that gain came from one city council meeting whose misses motivated the v4 rule, so it is not
clean held-out evidence. Full history (v1 → v4, noise test, held-out split): [`eval/results/`](eval/results/).

**Follow-up tracking** (6 meeting pairs, 41 items; 3 runs):

| Metric | Tracker alone | End to end (items extracted by the model) |
| --- | --- | --- |
| Status correct, lenient | 95–100% | 88–95% |
| Status correct, strict | 88–90% | 80–88% |
| False "done" | 0 | 0 |
| Evidence quotes found verbatim | 100% | — |

Every end-to-end miss came from extraction (an item never extracted), not from tracking. That is why the agent checks
extraction quotes and can retry.

**Read these numbers with care.**
- The answer keys were drafted by Claude and audited by separate Claude sessions; no person has checked every label.
- The scores were measured with Claude Sonnet running the same prompts, before this code existed. The agent defaults to
  Claude Opus 5.5 and adds structured outputs and retries, so its numbers may differ. Re-run them with your own key:

```bash
pip install -e '.[dev]'
python eval/run_eval.py --name my-run          # about 28 model calls
python eval/score_extraction.py eval/runs/my-run/extract
python eval/score_followups.py eval/runs/my-run/track
python eval/score_followups.py eval/runs/my-run/e2e --e2e
```

- The agent loop as a whole (finding the next meeting, retries, nudge choices, agenda quality) does not have a scored
  benchmark yet. The tests in `tests/` check its mechanics with a scripted fake model, without an API key.

## Project layout

```
src/meeting_agent/
  agent.py      the tool-use loop and the agent's instructions
  tools.py      tool schemas + implementations (transcripts stay in a workspace, passed by id)
  llm.py        structured-output worker calls for extraction and tracking
  fetch.py      fetches public logs and index pages, HTML to text
  quotes.py     deterministic verbatim quote check
  prompts/      extract.md (v4) and track.md (v1), the evaluated prompts
eval/           data, keys, scorers, recorded runs and results
tests/          offline tests (pytest)
```

## Design notes

- **Manual loop instead of a framework.** The loop is about 60 lines in `agent.py`. It gives full control over logging, the
  retry budget, and a check that the agent saved an agenda before stopping.
- **Code checks what code can check.** Quote verification is string matching, not another model call, so the agent's
  self-check cannot itself hallucinate.
- **Transcripts never pass through the agent's context.** Tools take a `meeting_id`; only the worker calls read full
  transcripts. The agent sees compact results, which keeps the loop cheap and its context small.
- **Human in the loop for anything outward-facing.** Reminders are drafts.

## Limitations

- Text records only: no audio or video transcription.
- Fetching handles plain-text and HTML logs; PDFs are not parsed yet.
- Extraction misses some informal, group-owned tasks ("we should all look at…"), which is the main source of error end to end.
- Public logs that hold several meetings in one file (such as Ubuntu's daily `#ubuntu-meeting` log) are sent whole to the tracker.

## Data and license

Code: MIT (see [LICENSE](LICENSE)). Meeting transcripts in `eval/data/transcripts/` are public records reproduced for
evaluation; each file's first line names its source, and [`eval/data/SOURCES.md`](eval/data/SOURCES.md) lists the reuse terms.
The Boston City Council transcript comes from MeetingBank and is under CC BY-NC-SA 4.0.

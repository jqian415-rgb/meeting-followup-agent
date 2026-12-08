# Evaluation

- `data/transcripts/`: 16 public meeting transcripts (sources and reuse terms in `data/SOURCES.md`)
- `data/extraction-keys/`: answer keys for decisions and action items in 10 meetings, plus the labeling guide
- `data/followup-keys/`: status keys for 41 action items across 6 consecutive meeting pairs, plus the labeling guide
- `score_extraction.py`, `score_followups.py`: scorers (item matching by word overlap + timestamp; every match is listed)
- `run_eval.py`: re-runs extraction, tracking and end-to-end with your API key into `runs/<name>/`
- `results/`: the write-ups and summary JSON from development, and `recorded-runs/` with the raw model outputs they were computed from

Reproduce a recorded number without an API key:

```bash
python eval/score_extraction.py eval/results/recorded-runs/extract-v4-r1
python eval/score_followups.py eval/results/recorded-runs/track-v1-r1
python eval/score_followups.py eval/results/recorded-runs/e2e-r1 --e2e
```

The development write-ups in `results/` mention file paths from the original workspace (`runs/v4-r1`, etc.); those runs are
the ones in `results/recorded-runs/`.

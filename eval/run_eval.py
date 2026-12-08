"""Re-run the evaluation with your own API key (costs tokens; ~10 extraction + ~12 tracking calls per run).

    python eval/run_eval.py --name my-run            # extraction on 10 meetings, tracker on 6 pairs, end to end
    python eval/score_extraction.py eval/runs/my-run/extract
    python eval/score_followups.py eval/runs/my-run/track
    python eval/score_followups.py eval/runs/my-run/e2e --e2e
"""
import argparse, json, sys
from pathlib import Path

from meeting_agent.llm import DEFAULT_WORKER_MODEL, Worker

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--model", default=DEFAULT_WORKER_MODEL)
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--only", choices=["extract", "track", "e2e"])
    a = ap.parse_args()
    w = Worker(model=a.model, effort=a.effort)
    out = HERE / "runs" / a.name
    tx = lambda mid: (DATA / "transcripts" / f"{mid}.txt").read_text()

    if a.only in (None, "extract"):
        d = out / "extract"; d.mkdir(parents=True, exist_ok=True)
        for kf in sorted((DATA / "extraction-keys").glob("answer-key-*.json")):
            m = json.loads(kf.read_text())["meeting"]
            res = w.extract(tx(m["id"]), m["date"])
            (d / f"{m['id']}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
            print("extract", m["id"], len(res["action_items"]), "items", file=sys.stderr)

    pairs = [json.loads(p.read_text()) for p in sorted((DATA / "followup-keys").glob("pair-*.json"))]
    if a.only in (None, "track"):
        d = out / "track"; d.mkdir(parents=True, exist_ok=True)
        for k in pairs:
            items = [{x: it.get(x) for x in ("id", "task", "owner", "deadline_text", "source_quote")} for it in k["items"]]
            res = w.track(items, k["meeting_n"], k["meeting_n1"], tx(k["meeting_n1"]))
            (d / f"pair-{k['pair']}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
            print("track pair", k["pair"], file=sys.stderr)

    if a.only in (None, "e2e"):
        d = out / "e2e"; d.mkdir(parents=True, exist_ok=True)
        for k in pairs:
            date = k["meeting_n"][-10:]
            ext = w.extract(tx(k["meeting_n"]), date)
            items = [{"id": f"E{i}", "task": x["task"], "owner": x["owner"], "deadline_text": x["deadline_text"],
                      "source_quote": x["source"]["quote"], "source_time": x["source"]["time"]}
                     for i, x in enumerate(ext["action_items"], 1)]
            (d / f"input-{k['pair']}.json").write_text(json.dumps({"items": items}, indent=2, ensure_ascii=False))
            res = w.track(items, k["meeting_n"], k["meeting_n1"], tx(k["meeting_n1"]))
            (d / f"pair-{k['pair']}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
            print("e2e pair", k["pair"], file=sys.stderr)
    print("usage", w.usage, file=sys.stderr)


if __name__ == "__main__":
    main()

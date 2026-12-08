"""Score follow-up tracking against data/followup-keys.

Tracker alone (items given from the key):   python eval/score_followups.py eval/runs/<name>/track
End to end (items extracted by the model):  python eval/score_followups.py eval/runs/<name>/e2e --e2e
"""
import argparse, glob, importlib.util, json, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEYS = HERE / "data" / "followup-keys"
TX = HERE / "data" / "transcripts"
_spec = importlib.util.spec_from_file_location("score_extraction", HERE / "score_extraction.py")
mp = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(mp)
norm = lambda s: re.sub(r"\s+", " ", (s or "")).strip().lower()
pct = lambda a, b: round(100 * a / b) if b else None


def score_tracker(run):
    n = strict = lenient = fd = nm_tp = nm_fp = nm_fn = q_ok = q_n = 0
    rows = []
    for kf in sorted(glob.glob(f"{KEYS}/pair-*.json")):
        key = json.load(open(kf)); pid = key["pair"]
        tx = norm((TX / f"{key['meeting_n1']}.txt").read_text())
        of = f"{run}/pair-{pid}.json"
        pred = {i["id"]: i for i in json.load(open(of))["items"]} if os.path.exists(of) else {}
        for it in key["items"]:
            g = it["gold"]; p = pred.get(it["id"], {"status": "missing", "evidence": None})
            ok = {g["status"], *g["acceptable"]}
            n += 1; strict += p["status"] == g["status"]; lenient += p["status"] in ok
            fd += p["status"] == "done" and "done" not in ok
            gnm, pnm = g["status"] == "not_mentioned", p["status"] == "not_mentioned"
            nm_tp += gnm and pnm; nm_fp += pnm and not gnm; nm_fn += gnm and not pnm
            if p["status"] not in ("not_mentioned", "missing"):
                q_n += 1; q = (p.get("evidence") or {}).get("quote"); q_ok += bool(q) and norm(q) in tx
            if p["status"] not in ok:
                rows.append(f"pair-{pid} {it['id']}: gold {g['status']}, got {p['status']}")
    return {"items": n, "strict_acc": pct(strict, n), "lenient_acc": pct(lenient, n), "false_done": fd,
            "not_mentioned_precision": pct(nm_tp, nm_tp + nm_fp), "not_mentioned_recall": pct(nm_tp, nm_tp + nm_fn),
            "quote_valid": pct(q_ok, q_n)}, rows


def _time_of(quote, tx):
    for line in tx.splitlines():
        if quote and quote[:40] in line:
            m = re.search(r"\d{1,2}:\d{2}(:\d{2})?", line); return m.group(0) if m else None


def score_e2e(run):
    t = dict(key=0, matched=0, strict=0, lenient=0, false_done=0, extra=0, extra_done=0)
    rows = []
    for kf in sorted(glob.glob(f"{KEYS}/pair-*.json")):
        key = json.load(open(kf)); pid = key["pair"]
        txn = (TX / f"{key['meeting_n']}.txt").read_text()
        inp = json.load(open(f"{run}/input-{pid}.json"))["items"]
        pred = {i["id"]: i for i in json.load(open(f"{run}/pair-{pid}.json"))["items"]}
        K = [{"task": it["task"], "source": {"time": _time_of(it["source_quote"], txn)}} for it in key["items"]]
        A = [{"task": it["task"], "source": {"time": it.get("source_time")}} for it in inp]
        matches, used = mp.greedy_match(K, A, "action")
        mk = {i: j for i, j, _ in matches}
        t["key"] += len(K); t["matched"] += len(matches)
        for i, it in enumerate(key["items"]):
            g = it["gold"]; ok = {g["status"], *g["acceptable"]}
            if i not in mk:
                rows.append(f"pair-{pid} {it['id']} not extracted (gold {g['status']})"); continue
            p = pred.get(inp[mk[i]]["id"], {}).get("status", "missing")
            t["strict"] += p == g["status"]; t["lenient"] += p in ok; t["false_done"] += p == "done" and "done" not in ok
            if p not in ok: rows.append(f"pair-{pid} {it['id']}: gold {g['status']}, got {p}")
        for j, a in enumerate(inp):
            if j not in used:
                t["extra"] += 1; t["extra_done"] += pred.get(a["id"], {}).get("status") == "done"
    return {"extraction_recall": pct(t["matched"], t["key"]), "e2e_strict_acc": pct(t["strict"], t["key"]),
            "e2e_lenient_acc": pct(t["lenient"], t["key"]), "status_acc_on_extracted": pct(t["lenient"], t["matched"]),
            "false_done": t["false_done"], "extra_items": t["extra"], "extra_marked_done": t["extra_done"]}, rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("run_dir"); ap.add_argument("--e2e", action="store_true")
    a = ap.parse_args()
    s, rows = (score_e2e if a.e2e else score_tracker)(a.run_dir)
    print(json.dumps(s, indent=2)); print("\n".join("   " + r for r in rows))

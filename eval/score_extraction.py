"""Score extraction outputs against the answer keys (AI-drafted, AI-audited; see data/extraction-keys).

Usage: python eval/score_extraction.py eval/runs/<name>/extract [--report report.md]
Matching is automatic: word overlap between task texts, plus a bonus when both
cite the same time stamp. Every match is listed in the report so a human can
check it. Borderline items in the key are neutral: listing them is neither
rewarded nor penalized. Items the key explicitly excludes count as false positives.
"""
import argparse, json, math, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent / "data" / "extraction-keys"
STOP = set("""a an the to of and or for on in at by with from as is are be will that this it its
their them they we our you your i me my he she his her into about after before any all some
up out next if not no do does did have has had can could would should may might so than then
there here what which who whom how when where why also just very more most such other new""".split())
MATCH_THRESHOLD = 0.3

def words(text):
    out = set()
    for w in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if w in STOP or len(w) < 2:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)]
                break
        out.add(w)
    return out

def norm_time(src):
    t = ((src or {}).get("time") or "").strip()
    m = re.search(r"\d{1,2}:\d{2}(:\d{2})?", t) or re.search(r"Q\d+", t)
    return m.group(0) if m else t

def text_of(item, kind):
    if kind == "action":
        return item.get("task", "")
    return item.get("summary", "")

def similarity(a, b, kind):
    wa, wb = words(text_of(a, kind)), words(text_of(b, kind))
    if not wa or not wb:
        return 0.0
    s = len(wa & wb) / math.sqrt(len(wa) * len(wb))
    ta, tb = norm_time(a.get("source")), norm_time(b.get("source"))
    if ta and tb and (ta == tb or ta in tb or tb in ta):
        s += 0.3
    return s

def greedy_match(key_items, agent_items, kind):
    pairs = []
    for i, k in enumerate(key_items):
        for j, a in enumerate(agent_items):
            s = similarity(k, a, kind)
            if s >= MATCH_THRESHOLD:
                pairs.append((s, i, j))
    pairs.sort(reverse=True)
    used_k, used_a, matches = set(), set(), []
    for s, i, j in pairs:
        if i in used_k or j in used_a:
            continue
        used_k.add(i); used_a.add(j); matches.append((i, j, s))
    return matches, used_a

def owner_ok(key_owner, agent_owner):
    if not key_owner and not agent_owner:
        return True
    if not key_owner or not agent_owner:
        return False
    return bool(words(key_owner) & words(agent_owner))

def deadline_ok(k, a):
    return (k.get("deadline") or None) == (a.get("deadline") or None)

def score_meeting(key, out):
    res, lines = {}, [f"## {key['meeting']['id']}", ""]
    for kind, kkey, akey in (("action", "action_items", "action_items"), ("decision", "decisions", "decisions")):
        key_items = key.get(kkey, [])
        agent_items = out.get(akey, []) or []
        matches, used_a = greedy_match(key_items, agent_items, kind)
        rest = [a for j, a in enumerate(agent_items) if j not in used_a]
        bl = [b for b in key.get("borderline", []) if (b.get("id_hint") == "decision") == (kind == "decision")]
        ex = key.get("excluded", [])
        neutral, fp_excluded, fp_other = [], [], []
        for a in rest:
            if any(similarity({"task": b.get("task"), "summary": b.get("task"), "source": {"time": b.get("time")}}, a, kind) >= MATCH_THRESHOLD for b in bl):
                neutral.append(a)
            elif any(similarity({"task": e.get("task"), "summary": e.get("task"), "source": {"time": e.get("time")}}, a, kind) >= MATCH_THRESHOLD for e in ex):
                fp_excluded.append(a)
            else:
                fp_other.append(a)
        r = {"key": len(key_items), "agent": len(agent_items), "tp": len(matches),
             "fp": len(fp_excluded) + len(fp_other), "neutral": len(neutral)}
        if kind == "action":
            r["owner_ok"] = sum(owner_ok(key_items[i].get("owner"), agent_items[j].get("owner")) for i, j, _ in matches)
            r["deadline_ok"] = sum(deadline_ok(key_items[i], agent_items[j]) for i, j, _ in matches)
        res[kind] = r
        lines.append(f"### {kind.title()}s: {r['tp']} of {r['key']} found, {r['fp']} false positives, {r['neutral']} borderline")
        matched_k = {i for i, _, _ in matches}
        for i, j, s in sorted(matches):
            k, a = key_items[i], agent_items[j]
            extra = ""
            if kind == "action":
                extra = (f" | owner {'OK' if owner_ok(k.get('owner'), a.get('owner')) else 'WRONG'} ({a.get('owner')!r} vs {k.get('owner')!r})"
                         f" | deadline {'OK' if deadline_ok(k, a) else 'WRONG'} ({a.get('deadline')!r} vs {k.get('deadline')!r})")
            lines.append(f"- MATCH {k['id']} (score {s:.2f}): {text_of(a, kind)!r}{extra}")
        for i, k in enumerate(key_items):
            if i not in matched_k:
                lines.append(f"- MISSED {k['id']}: {text_of(k, kind)!r}")
        for a in fp_excluded:
            lines.append(f"- FALSE POSITIVE (key excludes this): {text_of(a, kind)!r}")
        for a in fp_other:
            lines.append(f"- FALSE POSITIVE: {text_of(a, kind)!r}")
        for a in neutral:
            lines.append(f"- BORDERLINE (not scored): {text_of(a, kind)!r}")
        lines.append("")
    return res, lines

def pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "n/a"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("outputs_dir")
    ap.add_argument("--report")
    ap.add_argument("--keys", default=str(ROOT), help="folder holding answer-key-*.json")
    args = ap.parse_args()
    out_dir = pathlib.Path(args.outputs_dir)
    totals = {k: {"key": 0, "agent": 0, "tp": 0, "fp": 0, "neutral": 0, "owner_ok": 0, "deadline_ok": 0} for k in ("action", "decision")}
    report, rows = [], []
    for key_path in sorted(pathlib.Path(args.keys).glob("answer-key-*.json")):
        key = json.loads(key_path.read_text())
        mid = key["meeting"]["id"]
        out_path = out_dir / f"{mid}.json"
        if not out_path.exists():
            print(f"skip {mid}: no output", file=sys.stderr)
            continue
        res, lines = score_meeting(key, json.loads(out_path.read_text()))
        report += lines
        for kind in res:
            for f, v in res[kind].items():
                totals[kind][f] += v
        a, d = res["action"], res["decision"]
        rows.append(f"| {mid} | {a['tp']}/{a['key']} | {a['fp']} | {a['owner_ok']}/{a['tp']} | {a['deadline_ok']}/{a['tp']} | {d['tp']}/{d['key']} | {d['fp']} |")
    a, d = totals["action"], totals["decision"]
    summary = {
        "action_recall": pct(a["tp"], a["key"]),
        "action_precision": pct(a["tp"], a["tp"] + a["fp"]),
        "owner_accuracy": pct(a["owner_ok"], a["tp"]),
        "deadline_accuracy": pct(a["deadline_ok"], a["tp"]),
        "decision_recall": pct(d["tp"], d["key"]),
        "decision_precision": pct(d["tp"], d["tp"] + d["fp"]),
        "counts": totals,
    }
    print(json.dumps(summary, indent=2))
    if args.report:
        head = ["# Score report", "",
                "| Meeting | Actions found | Action FPs | Owner right | Deadline right | Decisions found | Decision FPs |",
                "| --- | --- | --- | --- | --- | --- | --- |"] + rows + [""]
        pathlib.Path(args.report).write_text("\n".join(head + report))

if __name__ == "__main__":
    main()

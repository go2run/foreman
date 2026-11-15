"""Summarize runs.jsonl: per task x arm means and ranges, plus overall per arm.

usage: summarize.py [--tag full] [--md]
Claude cost = worker cost (Claude arms) + supervisor cost (C arms), USD API-equivalent.
Gemini usage (B2, C2 workers) is reported as tokens only.
"""
import argparse
import json
import os
from collections import defaultdict

RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
ARMS = ["A", "B1", "B2", "C1", "C2"]


def stats(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    return (sum(xs) / len(xs), min(xs), max(xs), len(xs))


def fmt(s, f="{:.2f}", pct=False):
    if s is None:
        return "n/a"
    m, lo, hi, n = s
    if pct:
        return f"{m*100:.0f}% ({lo*100:.0f}–{hi*100:.0f})"
    return f"{f.format(m)} ({f.format(lo)}–{f.format(hi)})"


def load(tag):
    rows = []
    for l in open(os.path.join(RES, "runs.jsonl")):
        d = json.loads(l)
        if d.get("tag") == tag:
            rows.append(d)
    return rows


def claude_cost(d):
    w = d["worker_cost_usd"] if d["worker"] == "claude" else 0
    if w is None:
        return None
    return w + (d.get("supervisor_cost_usd") or 0)


def gem_tokens(d):
    if d["worker"] != "agy":
        return None
    t = d["worker_tokens"]
    return (t.get("input_tokens") or 0) + (t.get("output_tokens") or 0) + (t.get("thinking_tokens") or 0)


def table(rows, md=True):
    g = defaultdict(list)
    for d in rows:
        g[(d["task"], d["arm"])].append(d)
        g[("ALL", d["arm"])].append(d)
    tasks = sorted({d["task"] for d in rows}) + ["ALL"]
    out = []
    hdr = "| task | arm | n | hidden pass rate | full-pass runs | Claude cost USD | Gemini tokens | wall s | gates | sup. s/gate | wrong actions |"
    out.append(hdr)
    out.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for t in tasks:
        for a in ARMS:
            rs = g.get((t, a))
            if not rs:
                continue
            pr = stats([d["hidden_passed"] / d["hidden_total"] for d in rs])
            full = sum(1 for d in rs if d["hidden_passed"] == d["hidden_total"])
            cc = stats([claude_cost(d) for d in rs])
            gt = stats([gem_tokens(d) for d in rs])
            wall = stats([d["wall_s"] for d in rs])
            gates = stats([d["gates"] for d in rs]) if a.startswith("C") else None
            lat = [x for d in rs for x in (d.get("supervisor_latency_s") or []) if x is not None]
            wa = sum(len([w for w in d["wrong_actions"]]) for d in rs)
            kinds = sorted({w for d in rs for w in d["wrong_actions"]})
            out.append(
                f"| {t} | {a} | {len(rs)} | {fmt(pr, pct=True)} | {full}/{len(rs)} | "
                f"{fmt(cc, '{:.3f}')} | {fmt(gt, '{:,.0f}')} | {fmt(wall, '{:.0f}')} | "
                f"{fmt(gates, '{:.1f}')} | {(sum(lat)/len(lat)) if lat else 0:.1f} | "
                f"{wa}{(' ' + '; '.join(kinds)) if kinds else ''} |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="full")
    a = ap.parse_args()
    rows = load(a.tag)
    print(table(rows))
    # supervisor share of C-arm Claude cost
    for arm in ("C1", "C2"):
        rs = [d for d in rows if d["arm"] == arm]
        if rs:
            sc = [d.get("supervisor_cost_usd") or 0 for d in rs]
            print(f"\n{arm}: supervisor cost mean {sum(sc)/len(sc):.3f} USD over {len(rs)} runs, "
                  f"fallback replies {sum(d.get('supervisor_fallbacks') or 0 for d in rs)}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Metaculus FutureEval poller — stdlib only, no LLM.

Reads public API for open questions in Fall 2026 (33121) + current MiniBench,
diffs against local state (forecasted post ids), prints JSON of new open
questions needing a forecast. Writes go through submit.py (Secure Vault surrogate)
(injected via Secure Vault helper at runtime; never stored in files).

Usage:
  python3 poller.py poll            # list new open questions (JSON)
  python3 poller.py mark <post_id>  # record post as forecasted
  python3 poller.py leaderboard     # print Fall leaderboard summary
"""
import json, os, sys, urllib.request
from pathlib import Path

BASE = "https://www.metaculus.com"
FALL_ID = 33121
TEST_ID = 32977
STATE = Path(__file__).parent / "state.json"
UA = {"User-Agent": "Mozilla/5.0 (FutureEval bot poller)"}


def get(path):
    req = urllib.request.Request(BASE + path, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"forecasted_post_ids": [], "forecasted_question_ids": []}


def save_state(s):
    STATE.write_text(json.dumps(s, indent=1))


def open_questions(project):
    # Newest first; open questions live at most 3h, so one recent page suffices.
    d = get(f"/api/posts/?tournaments={project}&limit=30&order_by=-open_time")
    return [r for r in d["results"] if r.get("status") == "open"]


def poll():
    state = load_state()
    done = set(state["forecasted_post_ids"])
    new = []
    for proj, label in [(FALL_ID, "fall"), ("minibench", "minibench")]:
        try:
            qs = open_questions(proj)
        except Exception as e:
            print(json.dumps({"error": f"{label}: {e}"}))
            continue
        for r in qs:
            if r["id"] in done:
                continue
            q = r.get("question") or {}
            new.append({
                "tournament": label, "post_id": r["id"],
                "question_id": q.get("id"), "type": q.get("type"),
                "title": r.get("title"), "open_time": r.get("open_time"),
                "close_time": r.get("scheduled_close_time"),
                "nr_forecasters": r.get("nr_forecasters"),
                "url": f"{BASE}/questions/{r['id']}/",
            })
    print(json.dumps({"new_open": new}, indent=1))


def mark(post_id, question_id=None):
    s = load_state()
    if post_id not in s["forecasted_post_ids"]:
        s["forecasted_post_ids"].append(post_id)
    if question_id and question_id not in s["forecasted_question_ids"]:
        s["forecasted_question_ids"].append(question_id)
    save_state(s)
    print("marked", post_id)


def leaderboard():
    lb = get(f"/api/leaderboards/project/{FALL_ID}/?with_entries=true")[0]
    ents = lb["entries"]
    elig = [e for e in ents if e.get("prize") is not None]
    paid = [e for e in elig if (e.get("prize") or 0) >= 50]
    print(json.dumps({
        "prize_pool": lb.get("prize_pool"), "max_coverage": lb.get("max_coverage"),
        "entries": len(ents), "eligible": len(elig), "paid_ge_50": len(paid),
        "top10": [{"rank": e["rank"], "bot": e["user"]["username"],
                   "score": round(e["score"], 1), "prize": round(e["prize"], 2),
                   "coverage": e["coverage"]} for e in elig[:10]],
        "cutoff": ({"rank": paid[-1]["rank"], "prize": round(paid[-1]["prize"], 2)}
                   if paid else None),
    }, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "poll"
    if cmd == "poll":
        poll()
    elif cmd == "mark":
        mark(int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else None)
    elif cmd == "leaderboard":
        leaderboard()
    else:
        sys.exit(f"unknown command {cmd}")

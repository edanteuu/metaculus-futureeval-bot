#!/usr/bin/env python3
"""Submit one FutureEval forecast + private comment, then verify both landed.

Token: Secure Vault surrogate via custom.metaculus connector
(add_surrogate_to_request; bare token in Authorization; never logged).
Input: JSON file with:
  binary:          {"question_id": int, "post_id": int, "type": "binary",
                    "probability": 0.62, "comment": "..."}
  multiple_choice: {"...", "probabilities": {"OptA": 0.5, ...}, "comment": "..."}
  numeric/discrete:{"...", "percentiles": {"5": x, "10": x, ..., "95": x},
                    "range_min": a, "range_max": b, "inbound_count": n|null,
                    "comment": "..."}
Rules enforced: binary clamp [0.03, 0.97]; MC renormalized; CDF 201 pts
(discrete: inbound+1), monotone, per-step <= 0.2, wide tails.
One forecast per question: refuses if state already marks the post.
"""
import json, math, os, sys, urllib.request
from pathlib import Path

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, ensure_allowed_url

BASE = "https://www.metaculus.com"
STATE = Path(__file__).parent / "state.json"
LOG = Path(__file__).parent.parent / "hidden_files" / "forecasts.jsonl"


def call(method, path, payload=None):
    url = BASE + path
    ensure_allowed_url(url, ["www.metaculus.com"])
    req = urllib.request.Request(
        url, method=method,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json",
                 "User-Agent": "Mozilla/5.0 (FutureEval bot)"})
    add_surrogate_to_request(req, "custom.metaculus",
                             allowed_hosts=["www.metaculus.com"])
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
        return r.status, (json.loads(body) if body else {})


def build_cdf(percentiles, lo, hi, n_points=201):
    pts = sorted((float(k) / 100.0, float(v)) for k, v in percentiles.items())
    # widen tails: extrapolate 1% / 99% beyond 5/95 using 5-95 spread
    (p5, v5), (p95, v95) = pts[0], pts[-1]
    spread = max(v95 - v5, 1e-9)
    pts = [(0.01, v5 - 0.35 * spread)] + pts + [(0.99, v95 + 0.35 * spread)]
    cdf = []
    for i in range(n_points):
        x = lo + (hi - lo) * i / (n_points - 1)
        if x <= pts[0][1]:
            c = pts[0][0] * max(0.0, (x - lo) / max(pts[0][1] - lo, 1e-9))
        elif x >= pts[-1][1]:
            c = pts[-1][0] + (1 - pts[-1][0]) * min(1.0, (x - pts[-1][1]) / max(hi - pts[-1][1], 1e-9))
        else:
            for (pa, va), (pb, vb) in zip(pts, pts[1:]):
                if va <= x <= vb:
                    c = pa + (pb - pa) * (x - va) / max(vb - va, 1e-9)
                    break
        cdf.append(min(1.0, max(0.0, c)))
    # monotone + per-step cap 0.2
    for i in range(1, n_points):
        cdf[i] = max(cdf[i], cdf[i - 1])
        if cdf[i] - cdf[i - 1] > 0.2:
            cdf[i] = cdf[i - 1] + 0.2
    cdf[0], cdf[-1] = min(cdf[0], 0.05), 1.0
    return cdf


def standardize(cdf, lower_open, upper_open):
    # docs standardize_cdf: min step, open-bound mass, closed-bound exactness
    n = len(cdf)
    scale_lower_to = 0 if lower_open else cdf[0]
    scale_upper_to = 1.0 if upper_open else cdf[-1]
    mass = max(scale_upper_to - scale_lower_to, 1e-9)
    out = []
    for i, v in enumerate(cdf):
        loc = i / (n - 1)
        r = (v - scale_lower_to) / mass
        if lower_open and upper_open:
            out.append(0.988 * r + 0.01 * loc + 0.001)
        elif lower_open:
            out.append(0.989 * r + 0.01 * loc + 0.001)
        elif upper_open:
            out.append(0.989 * r + 0.01 * loc)
        else:
            out.append(0.99 * r + 0.01 * loc)
    for i in range(1, n):
        out[i] = max(out[i], out[i - 1] + 0.00006)
    if not lower_open:
        out[0] = 0.0
    if not upper_open:
        out[-1] = 1.0
    return [round(min(1.0, max(0.0, v)), 10) for v in out]


def payload_for(spec):
    t = spec["type"]
    if t == "binary":
        p = min(0.97, max(0.03, float(spec["probability"])))
        return {"probability_yes": p}
    if t == "multiple_choice":
        probs = {k: max(0.005, float(v)) for k, v in spec["probabilities"].items()}
        s = sum(probs.values())
        return {"probability_yes_per_category": {k: v / s for k, v in probs.items()}}
    if t in ("numeric", "discrete", "date"):
        _, post = call("GET", f"/api/posts/{spec['post_id']}/")
        q = post.get("question") or {}
        sc = q.get("scaling") or {}
        inbound = q.get("inbound_outcome_count") or spec.get("inbound_count")
        n = (int(inbound) + 1) if inbound else 201
        lo = float(sc.get("range_min") if sc.get("range_min") is not None else spec["range_min"])
        hi = float(sc.get("range_max") if sc.get("range_max") is not None else spec["range_max"])
        cdf = build_cdf(spec["percentiles"], lo, hi, n)
        cdf = standardize(cdf, bool(q.get("open_lower_bound", True)),
                          bool(q.get("open_upper_bound", True)))
        return {"continuous_cdf": cdf}
    sys.exit(f"unsupported type {t}")


def has_forecast(post):
    q = post.get("question") or {}
    mf = q.get("my_forecasts") or {}
    return bool(mf.get("history"))


def main():
    spec = json.loads(Path(sys.argv[1]).read_text())
    state = json.loads(STATE.read_text()) if STATE.exists() else {"forecasted_post_ids": []}
    if spec["post_id"] in state.get("forecasted_post_ids", []):
        # state marks forecast+comment done only after both succeed below;
        # a stale mark with no server forecast must not block submission
        _, chk = call("GET", f"/api/posts/{spec['post_id']}/")
        if has_forecast(chk):
            sys.exit("already forecasted this post — one forecast per question")
    fc = payload_for(spec)
    # if a previous run already landed the forecast, do not resend it
    _, pre = call("GET", f"/api/posts/{spec['post_id']}/")
    if has_forecast(pre):
        print("forecast already on server — skipping POST")
    else:
        status, resp = call("POST", "/api/questions/forecast/",
                            [{"question": spec["question_id"], **fc}])
        print("forecast POST", status)
    # verify server holds our forecast before commenting (dropped-conn guard)
    _, post = call("GET", f"/api/posts/{spec['post_id']}/")
    mine = has_forecast(post)
    print("server my_forecasts present:", mine)
    if not mine:
        sys.exit("forecast not visible on server — NOT commenting; investigate")
    # skip comment if one with an attached forecast already exists
    _, cl = call("GET", "/api/comments/?author=315034&limit=50")
    for c in cl.get("results", []):
        if c.get("on_post") == spec["post_id"] and c.get("included_forecast"):
            print("comment with forecast already exists id", c.get("id"))
            resp = c
            break
    else:
        status, resp = call("POST", "/api/comments/create/?author=315034", {
            "on_post": spec["post_id"], "text": spec["comment"],
            "is_private": True, "included_forecast": True})
        print("comment POST", status, "id", resp.get("id"),
              "included_forecast set:", resp.get("included_forecast") is not None)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(json.dumps({"post_id": spec["post_id"],
                            "question_id": spec["question_id"],
                            "type": spec["type"], "forecast": fc,
                            "comment_id": resp.get("id")}) + "\n")
    os.system(f"{sys.executable} {Path(__file__).parent}/poller.py mark "
              f"{spec['post_id']} {spec['question_id']}")


if __name__ == "__main__":
    main()

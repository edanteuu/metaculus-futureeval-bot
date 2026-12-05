#!/usr/bin/env python3
"""Verify the stored Metaculus bot token with one harmless authenticated GET."""
import json, sys, urllib.request, urllib.error
sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request

req = urllib.request.Request("https://www.metaculus.com/api/users/me/",
    headers={"User-Agent": "Mozilla/5.0 (FutureEval bot)"})
add_surrogate_to_request(req, "custom.metaculus", allowed_hosts=["www.metaculus.com"])
try:
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.loads(r.read())
    print("AUTH OK id:", d.get("id"), "username:", d.get("username"))
except urllib.error.HTTPError as e:
    print("AUTH FAIL HTTP", e.code, e.read()[:300].decode(errors="replace"))

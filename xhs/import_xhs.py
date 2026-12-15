#!/usr/bin/env python3
"""
小红书 · 导入笔记
------------------
Reads xhs/xhs_notes.json (notes collected by hand / by Claude from a logged-in
browser — Xiaohongshu blocks the Apify scrapers on the free plan) and upserts
them into the same Supabase `posts` table with tracker = 'XHS'.

After this, the normal Analyze Posts → Rewrite → Deploy chain picks them up
exactly like IG posts: AI 拆解 + 我的稿 + dashboard.

Safe to re-run: status / transcript / ai_breakdown / my_script are never sent,
so work already done on a note is kept.

Env: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
"""

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

SUPABASE_URL = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
HERE = os.path.dirname(os.path.abspath(__file__))
TRACKER = "XHS"


def sb(path, method="GET", data=None, prefer=None):
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    headers = {"apikey": key, "Content-Type": "application/json"}
    if prefer:
        headers["Prefer"] = prefer
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(f"{SUPABASE_URL}/rest/v1/{path}", data=body,
                                 headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        print(f"  HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')[:400]}")
        raise


def note_url(note_id):
    return f"https://www.xiaohongshu.com/explore/{note_id}"


def main():
    if not SUPABASE_URL or not os.environ.get("SUPABASE_SERVICE_ROLE_KEY"):
        print("ERROR: SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY required")
        sys.exit(1)

    data = json.load(open(os.path.join(HERE, "xhs_notes.json"), encoding="utf-8"))
    today = datetime.now(timezone.utc).date().isoformat()
    followers = {c["name"]: c["followers"] for c in data["competitors"]}

    rows = []
    for n in data["reference_notes"]:
        extra = []
        if n.get("saves") is not None:
            extra.append(f"收藏 {n['saves']}")
        if n.get("note"):
            extra.append(n["note"])
        caption = n["title"] + "\n\n" + n["desc"]
        if extra:
            caption += "\n\n【备注】" + "；".join(extra)
        rows.append({
            "post_id": "xhs_" + n["id"],
            "tracker": TRACKER,
            "competitor": n["who"],
            "caption": caption[:5000],
            "post_type": "对标·视频" if n["video"] else "对标·图文",
            "likes": n["likes"] or 0,
            "comments": n["cmts"] or 0,
            "followers": n.get("fol") or followers.get(n["who"], 0),
            "post_date": n["date"],
            "post_url": note_url(n["id"]),
            "is_video": n["video"],
            "hashtags": "",
            "last_synced": today,
        })
    for n in data["competitor_top_notes"]:
        rows.append({
            "post_id": "xhs_" + n["id"],
            "tracker": TRACKER,
            "competitor": n["who"],
            "caption": n["title"],
            "post_type": "视频" if n["video"] else "图文",
            "likes": n["likes"] or 0,
            "comments": 0,
            "followers": followers.get(n["who"], 0),
            "post_date": None,
            "post_url": note_url(n["id"]),
            "is_video": n["video"],
            "hashtags": "",
            "last_synced": today,
        })

    sb("posts?on_conflict=post_id", method="POST", data=rows,
       prefer="resolution=merge-duplicates,return=minimal")
    print(f"[Upsert] {len(rows)} 小红书 notes written")

    existing = {(r.get("username") or "").lower()
                for r in sb(f"competitors?select=username&tracker=eq.{TRACKER}")}
    new = [{"username": c["name"], "tracker": TRACKER, "active": True,
            "notes": f"小红书 profile: https://www.xiaohongshu.com/user/profile/{c['uid']}"}
           for c in data["competitors"] if c["name"].lower() not in existing]
    if new:
        sb("competitors", method="POST", data=new, prefer="return=minimal")
    print(f"[Competitors] {len(new)} 小红书 competitors added "
          f"({len(existing)} already there)")


if __name__ == "__main__":
    main()

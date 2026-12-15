"""One-off probe: does the haketa Xiaohongshu actor work on this Apify plan?"""
import json, os, sys, time, urllib.request
T = os.environ["APIFY_TOKEN"].strip()
ACT = "haketa~xiaohongshu-rednote-scraper"

def req(url, data=None, method="GET"):
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(url, data=body, method=method,
                               headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=120) as f:
            return json.loads(f.read())
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, e.read().decode()[:800]); raise

def run(inp, label):
    print(f"\n===== {label}")
    d = req(f"https://api.apify.com/v2/acts/{ACT}/runs?token={T}&memory=4096", inp, "POST")["data"]
    rid = d["id"]
    for _ in range(60):
        time.sleep(15)
        st = req(f"https://api.apify.com/v2/actor-runs/{rid}?token={T}")["data"]
        if st["status"] not in ("READY", "RUNNING"):
            break
    print("status:", st["status"], "| usage USD:", st.get("usageTotalUsd"),
          "| charged:", json.dumps(st.get("chargedEventCounts")))
    items = req(f"https://api.apify.com/v2/datasets/{st['defaultDatasetId']}/items?token={T}&clean=true")
    print("items:", len(items))
    kinds = {}
    for it in items:
        kinds.setdefault(it.get("recordType"), []).append(it)
    for k, v in kinds.items():
        print(f"--- recordType={k} count={len(v)} keys={sorted(v[0].keys())}")
        for it in v[:2]:
            s = {kk: (str(vv)[:120]) for kk, vv in it.items()
                 if kk in ("noteId","title","noteType","noteUrl","coverUrl","videoUrl","likedCount",
                           "collectedCount","commentsCount","sharedCount","postedAt","authorName",
                           "authorId","userName","userId","followersCount","description","error","status")}
            print(json.dumps(s, ensure_ascii=False, indent=1))
    if not items:
        log = urllib.request.urlopen(f"https://api.apify.com/v2/actor-runs/{rid}/log?token={T}").read().decode()
        print("LOG TAIL:\n", log[-2500:])

try:
  run({"operation": "userProfiles", "urls": [{"url": "https://xhslink.com/m/3vRLHWsA8T2"}],
     "maxItems": 15, "includeUserNotes": True, "includeDescription": True, "includeMedia": True},
    "profile test")
except Exception as e: print("profile test failed", e)
run({"operation": "noteDetails", "urls": [{"url": "http://xhslink.com/o/AtU4S6ZL51V"}, {"url": "http://xhslink.com/o/2lMvbJSJwsk"}],
     "maxItems": 2, "includeDescription": True, "includeMedia": True}, "note test")

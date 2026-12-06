#!/usr/bin/env python3
"""Fetch one year of r/bjj posts from Arctic Shift.

Window: 2025-12-06 .. 2026-12-06 UTC (one year back from kickoff 2026-12-06).
Output: posts_bjj_1y.jsonl (append-only), state file for resume, log file.
Polite: ~1 req/s, backs off on 429 using X-RateLimit-Reset, retries timeouts
with progressively smaller time chunks.
"""
import datetime as dt
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://arctic-shift.photon-reddit.com/api/posts/search"
DATA = os.environ.get("FLOWROLL_DATA",
                      os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"))
os.makedirs(DATA, exist_ok=True)
OUT = os.path.join(DATA, "posts_bjj_1y.jsonl")
STATE = os.path.join(DATA, "posts_bjj_1y.state.json")
LOG = os.path.join(DATA, "posts_bjj_1y.log")
FIELDS = "id,created_utc,title,author,selftext,url,score,num_comments,link_flair_text,subreddit,post_hint"
AFTER = int(dt.datetime(2025, 12, 6, tzinfo=dt.timezone.utc).timestamp())
BEFORE = int(dt.datetime(2026, 12, 6, tzinfo=dt.timezone.utc).timestamp())
PAGE = 100
SLEEP = 2.0  # ~0.5 req/s, the server asks for politeness
UA = "flowroll-pipeline/0.1 (community BJJ video research; non-commercial)"
SCAN_WINDOW = 60 * 86400  # limit per-page server scan to 60 days


def log(msg):
    line = f"{dt.datetime.now(dt.timezone.utc).isoformat()} {msg}"
    with open(LOG, "a") as f:
        f.write(line + "\n")
    print(line, flush=True)


def fetch(url, tries=6):
    """GET url; retry on 429/422/5xx/timeout. Returns (data, error)."""
    last_err = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r), None
        except urllib.error.HTTPError as e:
            if e.code in (429, 422):
                reset = e.headers.get("X-RateLimit-Reset")
                base_wait = int(reset) + 2 if reset else (90 if e.code == 422 else 30)
                wait = min(base_wait + 30 * attempt, 300)
                last_err = f"HTTP {e.code}"
                log(f"{e.code}; sleeping {wait}s (attempt {attempt + 1})")
                time.sleep(wait)
                continue
            if 500 <= e.code < 600:
                last_err = f"HTTP {e.code}"
                time.sleep(5 * (attempt + 1))
                continue
            body = ""
            try:
                body = e.read().decode()[:200]
            except Exception:
                pass
            return None, f"HTTP {e.code}: {body}"
        except Exception as e:  # timeouts etc.
            last_err = f"{type(e).__name__}: {e}"
            time.sleep(5 * (attempt + 1))
    return None, last_err or "exhausted retries"


def load_state():
    if os.path.exists(STATE):
        with open(STATE) as f:
            return json.load(f)
    return {"cursor": AFTER, "done": False}


def save_state(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f)
    os.replace(tmp, STATE)


def fetch_page(cursor):
    params = {
        "subreddit": "bjj",
        "sort": "asc",
        "limit": str(PAGE),
        "after": str(cursor),
        "before": str(min(BEFORE, cursor + SCAN_WINDOW)),
        "fields": FIELDS,
    }
    url = BASE + "?" + urllib.parse.urlencode(params)
    data, err = fetch(url)
    if err:
        return None, err
    rows = data.get("data") or []
    return rows, None


def main():
    st = load_state()
    if st.get("done"):
        log("already done; nothing to do")
        return
    cursor = st["cursor"]
    seen = set()
    if os.path.exists(OUT):
        with open(OUT) as f:
            for line in f:
                try:
                    seen.add(json.loads(line)["id"])
                except Exception:
                    pass
    log(f"resuming from cursor={cursor} ({dt.datetime.fromtimestamp(cursor, dt.timezone.utc)}), seen={len(seen)}")
    page_fails = 0
    while cursor < BEFORE:
        rows, err = fetch_page(cursor)
        if err:
            page_fails += 1
            log(f"page failed at cursor={cursor}: {err} (page_fails={page_fails})")
            time.sleep(60 * min(page_fails, 5))
            continue
        page_fails = 0
        new = [r for r in rows if r.get("id") not in seen]
        if new:
            with open(OUT, "a") as f:
                for r in new:
                    f.write(json.dumps(r, separators=(",", ":")) + "\n")
                    seen.add(r["id"])
        if not rows:
            # empty page: gap in the archive or server hiccup; step one day
            cursor += 86400
            log(f"empty page at {cursor}; stepping +1 day")
            save_state({"cursor": cursor, "done": False})
            time.sleep(30)
            continue
        last_ts = max(r["created_utc"] for r in rows)
        cursor = max(last_ts + 1, cursor + 1)
        st = {"cursor": cursor, "done": False}
        save_state(st)
        log(f"page ok: +{len(new)} (total {len(seen)}), next cursor={cursor}")
        time.sleep(SLEEP)
    st = {"cursor": cursor, "done": True}
    save_state(st)
    log(f"DONE total={len(seen)} posts")


if __name__ == "__main__":
    os.makedirs(DATA, exist_ok=True)
    main()

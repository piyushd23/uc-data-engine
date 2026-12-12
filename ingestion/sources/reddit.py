# Reddit posts + top comments from Indian city subreddits.
# With REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET (free "script" app at reddit.com/prefs/apps) uses OAuth,
# which works from cloud servers. Without them uses the public .json endpoints (fine from a laptop;
# Reddit often blocks data-centre IPs).
import os, requests
from config import settings as S
from ingestion.common import post

_tok = None


def _base():
    global _tok
    cid, sec = os.getenv("REDDIT_CLIENT_ID"), os.getenv("REDDIT_CLIENT_SECRET")
    if cid and sec:
        if _tok is None:
            r = requests.post("https://www.reddit.com/api/v1/access_token", auth=(cid, sec), data={"grant_type": "client_credentials"},
                              headers={"User-Agent": S.REDDIT_USER_AGENT}, timeout=30)
            r.raise_for_status(); _tok = r.json()["access_token"]
        return "https://oauth.reddit.com", {"Authorization": f"bearer {_tok}", "User-Agent": S.REDDIT_USER_AGENT}
    return "https://www.reddit.com", {"User-Agent": S.REDDIT_USER_AGENT}


def _get(path, params):
    import time
    base, h = _base()
    url = base + path + ("" if path.endswith(".json") or base.startswith("https://oauth") else ".json")
    for i in range(3):
        r = requests.get(url, params={**params, "raw_json": 1}, headers=h, timeout=30)
        if r.status_code == 429: time.sleep(6 * (i + 1)); continue
        r.raise_for_status(); time.sleep(S.REQUEST_PAUSE_S); return r.json()
    raise RuntimeError("Reddit rate-limited")


def parse_listing(j):
    return [c["data"] for c in j.get("data", {}).get("children", []) if c.get("kind") == "t3"]


def parse_comments(j, n):
    out = []
    if isinstance(j, list) and len(j) > 1:
        for c in j[1]["data"]["children"]:
            if c.get("kind") == "t1" and c["data"].get("body") not in (None, "[deleted]", "[removed]"):
                out.append(c["data"])
            if len(out) >= n: break
    return out


def fetch(lim, log):
    out, seen = [], set()
    queries = [(q, True) for q in S.REDDIT_QUERIES_UC] + [(q, False) for q in S.REDDIT_QUERIES_GENERIC]
    for sub in S.REDDIT_SUBREDDITS:
        for q, uc in queries:
            try:
                posts = parse_listing(_get(f"/r/{sub}/search", {"q": q, "restrict_sr": 1, "sort": "relevance", "t": "all", "limit": lim["reddit_posts_per_query"]}))
            except Exception as e:
                log(f"Reddit: r/{sub} '{q}' failed ({str(e)[:60]})"); continue
            for p in posts:
                if p["id"] in seen: continue
                seen.add(p["id"]); link = "https://www.reddit.com" + p.get("permalink", "")
                body = (p.get("title", "") + ". " + (p.get("selftext") or "")).strip()
                out.append(post(p["id"], "reddit", body, url=link, date=p.get("created_utc"), title=p.get("title"),
                                sub_source=f"r/{sub}", author=p.get("author"), query=q))
                if p.get("num_comments", 0) and (uc or post("x", "reddit", body)["is_uc_mention"]):
                    try:
                        for c in parse_comments(_get(f"/r/{sub}/comments/{p['id']}", {"limit": lim["reddit_comments_per_post"], "sort": "top"}), lim["reddit_comments_per_post"]):
                            out.append(post(c["id"], "reddit", c["body"], url=link, date=c.get("created_utc"), title=p.get("title"),
                                            sub_source=f"r/{sub}", author=c.get("author"), query=q))
                    except Exception:
                        pass
            log(f"Reddit: {len(out)} posts and comments (r/{sub})")
    return out

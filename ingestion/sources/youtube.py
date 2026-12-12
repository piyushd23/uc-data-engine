# YouTube comments. With YOUTUBE_API_KEY uses the official Data API v3;
# without a key uses scrapetube (search) + youtube-comment-downloader (comments).
import os
from config import settings as S
from ingestion.common import get, post

API = "https://www.googleapis.com/youtube/v3/"


def _videos_api(key, q, n):
    j = get(API + "search", params={"part": "snippet", "q": q, "type": "video", "maxResults": min(n, 50), "regionCode": "IN", "key": key}, as_json=True)
    return [(i["id"]["videoId"], i["snippet"]["title"]) for i in j.get("items", [])]


def _comments_api(key, vid, n):
    out, tok = [], None
    while len(out) < n:
        j = get(API + "commentThreads", params={"part": "snippet", "videoId": vid, "maxResults": 100, "order": "relevance", "textFormat": "plainText", "pageToken": tok or "", "key": key}, as_json=True)
        for it in j.get("items", []):
            s = it["snippet"]["topLevelComment"]["snippet"]
            out.append((it["id"], s.get("textDisplay"), s.get("publishedAt"), s.get("authorDisplayName")))
        tok = j.get("nextPageToken")
        if not tok: break
    return out[:n]


def _videos_free(q, n):
    import scrapetube
    res = []
    for v in scrapetube.get_search(q, limit=n):
        title = "".join(r.get("text", "") for r in v.get("title", {}).get("runs", []))
        res.append((v["videoId"], title))
    return res


def _comments_free(vid, n):
    from youtube_comment_downloader import SORT_BY_POPULAR, YoutubeCommentDownloader
    out = []
    for c in YoutubeCommentDownloader().get_comments_from_url(f"https://www.youtube.com/watch?v={vid}", sort_by=SORT_BY_POPULAR):
        if c.get("reply"): continue
        out.append((c["cid"], c.get("text"), c.get("time_parsed"), c.get("author")))
        if len(out) >= n: break
    return out


def fetch(lim, log):
    key = os.getenv("YOUTUBE_API_KEY")
    seen, out = set(), []
    per_q = max(1, lim["youtube_videos"] // len(S.YOUTUBE_QUERIES) + 1)
    for q in S.YOUTUBE_QUERIES:
        vids = _videos_api(key, q, per_q) if key else _videos_free(q, per_q)
        for vid, title in vids:
            if vid in seen or len(seen) >= lim["youtube_videos"]: continue
            seen.add(vid)
            try:
                cs = _comments_api(key, vid, lim["youtube_comments_per_video"]) if key else _comments_free(vid, lim["youtube_comments_per_video"])
            except Exception as e:  # comments off, age-gated, etc.
                log(f"YouTube: skipped {vid} ({str(e)[:60]})"); continue
            for cid, text, at, author in cs:
                out.append(post(cid, "youtube", text, date=at, title=title, sub_source=title, author=author, query=q,
                                url=f"https://www.youtube.com/watch?v={vid}"))
            log(f"YouTube: {len(seen)} videos, {len(out)} comments")
    return out

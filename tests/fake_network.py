# tests/fake_network.py
# Offline stand-ins for every site, shaped exactly like the real responses.
# Used by the tests, and by the server when UC_FAKE_NETWORK=1 (demo without internet).
import json
from datetime import datetime, timedelta, timezone

NOW = datetime.now(timezone.utc)
TEXTS = [
    ("Booked AC service, technician was great. Next time I couldn't find him in the app so I called the local mechanic from our society WhatsApp group.", 4),
    ("Worst app. Professional cancelled last minute twice, customer care is a bot. Will never book again, switching to Snabbit.", 1),
    ("I am a regular customer for 3 years, salon at home is always on time and polite. Highly recommended.", 5),
    ("Bathroom deep cleaning was ok but no slots available for two weeks when I wanted to rebook the same lady.", 3),
    ("Water purifier warranty claim rejected, filter stopped working within 10 days. Pathetic support.", 1),
    ("Diwali deep cleaning done by UC team, neat work, will book again before guests come next year.", 5),
    ("Electrician never came, local electrician fixed the switchboard in 20 minutes for half the price.", 1),
    ("Plumber was quick and fixed the leak, but I did not know UC also does AC service until my friend told me.", 4),
]


def _play_reviews(app_id, lang, country, sort, count, continuation_token=None, **k):
    class Tok:  # mimics google_play_scraper's continuation token
        token = None
    rows = [{"reviewId": f"r{i}", "content": t, "score": s, "at": (NOW - timedelta(days=i)).replace(tzinfo=None),
             "reviewCreatedVersion": "7.6.94", "userName": f"user{i}"} for i, (t, s) in enumerate(TEXTS * 5)]
    return rows[:count], Tok()


APPSTORE_FEED = {"feed": {"entry": [{"im:name": {"label": "Urban Company"}}] + [
    {"id": {"label": f"as{i}"}, "title": {"label": "Review"}, "content": {"label": t}, "im:rating": {"label": str(s)},
     "updated": {"label": (NOW - timedelta(days=i)).isoformat()}, "im:version": {"label": "7.25"}, "author": {"name": {"label": f"a{i}"}}}
    for i, (t, s) in enumerate(TEXTS)]}}

TRUSTPILOT_HTML = '<html><script id="__NEXT_DATA__" type="application/json">' + json.dumps({"props": {"pageProps": {"reviews": [
    {"id": f"tp{i}", "title": "Experience", "text": t, "rating": s, "dates": {"publishedDate": NOW.isoformat()}, "consumer": {"displayName": f"c{i}", "countryCode": "IN"}}
    for i, (t, s) in enumerate(TEXTS[:4])]}}}) + "</script></html>"

CC_LIST = '<html>' + "".join(f'<a href="/urban-company-complaint-number-{i}-c35{i:05d}">Complaint {i}</a>' for i in range(4)) + '</html>'
CC_PAGE = '<html><h1>Urban Company - service not done</h1><time datetime="2026-11-30">Nov 30</time><div itemprop="reviewBody">{}</div></html>'

FILING_TEXT = ("Net Transaction Value grew 39% year-on-year. Repeat users contributed about 84% of NTV during the year, reflecting strong retention. "
               "Cohort NTV retention in year one was 88.7% for the Sep'25 cohort. Word of mouth remains the biggest source of new users, with 3.1 million new users.")

REDDIT_LISTING = {"data": {"children": [{"kind": "t3", "data": {"id": f"p{i}", "title": "Urban Company or local guy for AC service?", "selftext": t,
                  "permalink": f"/r/bangalore/comments/p{i}/x/", "created_utc": NOW.timestamp(), "author": f"u{i}", "num_comments": 2}} for i, (t, _) in enumerate(TEXTS[:3])]}}
REDDIT_COMMENTS = [REDDIT_LISTING, {"data": {"children": [{"kind": "t1", "data": {"id": f"c{i}", "body": t, "created_utc": NOW.timestamp(), "author": f"x{i}"}}
                                                           for i, (t, _) in enumerate(TEXTS[3:6])]}}]


class _Resp:
    def __init__(self, text="", content=b"", headers=None): self.text, self.content, self.headers = text, content, headers or {}


def _get(url, params=None, headers=None, tries=3, as_json=False, timeout=30):
    if "itunes.apple.com" in url: return APPSTORE_FEED
    if "trustpilot.com" in url: return _Resp(TRUSTPILOT_HTML if "page=1" in url else "<html></html>")
    if "consumercomplaints.in" in url and "-c35" not in url: return _Resp(CC_LIST)
    if "consumercomplaints.in" in url: return _Resp(CC_PAGE.format(TEXTS[int(url[-2:]) % len(TEXTS)][0]))
    return _Resp("<html><body><p>" + FILING_TEXT + "</p></body></html>", headers={"content-type": "text/html"})


def install():
    import ingestion.sources.google_play as gp, ingestion.sources.app_store as ap, ingestion.sources.trustpilot as tp
    import ingestion.sources.consumer_complaints as cc, ingestion.sources.uc_filings as uf, ingestion.sources.youtube as yt, ingestion.sources.reddit as rd
    gp.reviews = _play_reviews
    for m in (ap, tp, cc, uf): m.get = _get
    uf.doc_text = lambda url: FILING_TEXT
    yt._videos_free = lambda q, n: [(f"vid{abs(hash(q)) % 1000}", f"Video about {q}")]
    yt._comments_free = lambda vid, n: [(f"{vid}_{i}", t, NOW.isoformat(), f"y{i}") for i, (t, _) in enumerate(TEXTS)][:n]
    rd._get = lambda path, params: REDDIT_COMMENTS if "/comments/" in path else REDDIT_LISTING

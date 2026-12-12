# App Store reviews via Apple's public RSS feed (10 pages x 50 = Apple's 500 cap).
from config import settings as S
from ingestion.common import get, load_cached, post

URL = "https://itunes.apple.com/{cc}/rss/customerreviews/page={p}/id={id}/sortby=mostrecent/json"


def parse(feed):
    rows = []
    for e in (feed.get("feed", {}).get("entry") or []):
        if "im:rating" not in e:  # first entry on page 1 is the app itself
            continue
        rows.append(post(e["id"]["label"], "app_store", e["content"]["label"], title=e["title"]["label"],
                         date=e.get("updated", {}).get("label"), rating=int(e["im:rating"]["label"]),
                         sub_source=e.get("im:version", {}).get("label", ""), author=e.get("author", {}).get("name", {}).get("label"),
                         url=f"https://apps.apple.com/{S.APPSTORE_COUNTRY}/app/id{S.APPSTORE_ID}"))
    return rows


def fetch(lim, log):
    existing, seen_ids = load_cached("app_store")
    out = []
    for p in range(1, 11):
        rows = parse(get(URL.format(cc=S.APPSTORE_COUNTRY, p=p, id=S.APPSTORE_ID), as_json=True))
        if not rows: break
        hit_existing = False
        for r in rows:
            if r["id"] in seen_ids:
                hit_existing = True
                continue
            out.append(r)
        log(f"App Store: {len(out)} new" + (f" (+{len(existing)} cached)" if existing else ""))
        if hit_existing or len(out) >= lim["app_store"]: break
    return (out + existing)[:lim["app_store"]] if existing else out

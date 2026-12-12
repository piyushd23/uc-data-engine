# Trustpilot reviews: each public review page embeds its data as JSON in <script id="__NEXT_DATA__">.
import concurrent.futures, json, re
from config import settings as S
from ingestion.common import get, load_cached, post


def parse(html):
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
    if not m: return []
    props = json.loads(m.group(1)).get("props", {}).get("pageProps", {})
    rows = []
    for r in props.get("reviews", []) or []:
        rows.append(post(r.get("id"), "trustpilot", r.get("text"), title=r.get("title"), rating=r.get("rating"),
                         date=(r.get("dates") or {}).get("publishedDate"), author=(r.get("consumer") or {}).get("displayName"),
                         sub_source=(r.get("consumer") or {}).get("countryCode", ""), url=""))
    return rows


def fetch(lim, log):
    existing, seen_ids = load_cached("trustpilot")
    out = []
    max_p = lim["trustpilot_pages"]

    def _page(dom, p):
        url = f"https://www.trustpilot.com/review/{dom}?page={p}&languages=all"
        try:
            rows = parse(get(url).text)
            for r in rows: r["url"] = url
            return rows, None
        except Exception as e:
            return [], str(e)[:60]

    for dom in S.TRUSTPILOT_DOMAINS:
        for start in range(1, max_p + 1, 5):
            pages = list(range(start, min(start + 5, max_p + 1)))
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
                res = list(pool.map(lambda p: _page(dom, p), pages))
            stop = False
            for rows, err in res:
                if err:
                    log(f"Trustpilot: {dom} failed ({err})"); stop = True; break
                if not rows:
                    stop = True; break
                new_rows = [r for r in rows if r["id"] not in seen_ids]
                out += new_rows
                if len(new_rows) < len(rows):
                    stop = True; break
            log(f"Trustpilot: {len(out)} new" + (f" (+{len(existing)} cached)" if existing else ""))
            if stop: break
    return out + existing if existing else out

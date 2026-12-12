# ConsumerComplaints.in: list pages -> each complaint page -> title + body.
# Layout-tolerant: prefers schema.org reviewBody, falls back to the longest text block.
import concurrent.futures, re
from bs4 import BeautifulSoup
from config import settings as S
from ingestion.common import get, load_cached, post

LINK_RX = re.compile(r"https?://www\.consumercomplaints\.in/[a-z0-9-]+-c\d+/?$")


def list_links(html, base="https://www.consumercomplaints.in"):
    soup = BeautifulSoup(html, "html.parser"); links = []
    for a in soup.find_all("a", href=True):
        h = a["href"] if a["href"].startswith("http") else base + a["href"]
        h = h.split("#")[0].split("?")[0]
        if LINK_RX.match(h) and h not in links: links.append(h)
    return links


def parse_complaint(html, url):
    soup = BeautifulSoup(html, "html.parser")
    title = (soup.find("h1").get_text(" ", strip=True) if soup.find("h1") else "")
    body = soup.find(attrs={"itemprop": "reviewBody"}) or soup.find(class_=re.compile("complaint.*(text|body|content)|review.*(text|body)", re.I))
    if body is None:
        blocks = [d for d in soup.find_all(["div", "section", "article"]) if len(d.find_all(["div", "section", "article"])) < 3]
        body = max(blocks, key=lambda d: len(d.get_text(" ", strip=True)), default=None)
    text = body.get_text(" ", strip=True) if body else ""
    date = soup.find("time")
    cid = re.search(r"-c(\d+)", url)
    return post(cid.group(1) if cid else url, "consumer_complaints", text[:3000], title=title, rating=1,
                date=(date.get("datetime") if date and date.get("datetime") else (date.get_text(strip=True) if date else "")), url=url)


def fetch(lim, log):
    existing, seen_ids = load_cached("consumer_complaints")
    out, links = [], []
    for p in range(1, lim["consumer_complaints_pages"] + 1):
        url = S.CONSUMER_COMPLAINTS_URL + ("" if p == 1 else f"?page={p}")
        try:
            page_links = list_links(get(url).text)
        except Exception as e:
            log(f"ConsumerComplaints: page {p} failed ({str(e)[:60]})"); break
        if not page_links: break
        hit_existing = False
        for l in page_links:
            cid = re.search(r"-c(\d+)", l)
            rid = f"co_{cid.group(1) if cid else l}"
            if rid in seen_ids:
                hit_existing = True
                continue
            if l not in links: links.append(l)
        if hit_existing: break

    def _one(l):
        try:
            r = parse_complaint(get(l).text, l)
            return r if len(r["text"].split()) >= 5 else None
        except Exception:
            return None

    if links:
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            for r in pool.map(_one, links):
                if r: out.append(r)
    log(f"ConsumerComplaints: {len(out)} new" + (f" (+{len(existing)} cached)" if existing else ""))
    return out + existing if existing else out

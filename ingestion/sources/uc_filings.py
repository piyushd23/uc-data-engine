# Urban Company shareholder letters / call transcripts / IR pages -> sentences about
# repeat, retention, cohorts, frequency. These become the engine's "company facts", not customer voice.
import concurrent.futures, io, json, re
from pathlib import Path
from bs4 import BeautifulSoup
from config import settings as S
from ingestion.common import get

KEY = re.compile(S.FILING_KEYWORDS, re.I)


def sentences(text):
    text = re.sub(r"\s+", " ", text)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z₹0-9\"(])", text) if 40 <= len(s.strip()) <= 400]


def extract(text, name, url):
    facts = []
    for s in sentences(text):
        if KEY.search(s) and re.search(r"\d", s):
            facts.append({"fact": s, "source": name, "url": url})
    return facts


def doc_text(url):
    r = get(url, headers={"Referer": "https://www.nseindia.com/"}, timeout=60)
    if url.lower().endswith(".pdf") or r.headers.get("content-type", "").startswith("application/pdf"):
        import pdfplumber
        with pdfplumber.open(io.BytesIO(r.content)) as pdf:
            return "\n".join((p.extract_text() or "") for p in pdf.pages)
    return BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)


def fetch(lim, log):
    cache = Path(__file__).resolve().parent.parent.parent / "data/processed/public_facts.json"
    if cache.exists():
        try:
            cached = json.loads(cache.read_text())
            if cached:
                log(f"UC filings: {len(cached)} cached facts (instant)")
                return cached
        except Exception:
            pass

    def _one(item):
        name, url = item
        try:
            f = extract(doc_text(url), name, url)
            log(f"UC filings: {name} -> {len(f)} facts")
            return f
        except Exception as e:
            log(f"UC filings: {name} failed ({str(e)[:60]})")
            return []

    facts = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for f in pool.map(_one, S.UC_FILINGS[: lim["uc_filings"]]):
            facts += f
    seen, uniq = set(), []
    for f in facts:
        k = f["fact"][:90].lower()
        if k not in seen: seen.add(k); uniq.append(f)
    return uniq

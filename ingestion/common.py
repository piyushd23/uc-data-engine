# ingestion/common.py
# One schema for every source, plus a polite HTTP session.
import hashlib, re, time
from datetime import datetime, timedelta, timezone
import requests
from config import settings as S

COLUMNS = ["id", "source", "sub_source", "url", "date", "rating", "title", "text", "author_hash", "query", "is_uc_mention"]
UC_RX = re.compile(r"urban ?company|urban ?clap|\buc\b|insta ?help|native (ro|m1|m2|purifier)", re.I)


def post(id, source, text, url="", date=None, rating=None, title="", sub_source="", author="", query=""):
    """Build one row in the shared schema."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return {
        "id": f"{source[:2]}_{id}", "source": source, "sub_source": sub_source, "url": url,
        "date": iso(date), "rating": rating, "title": title or "", "text": text,
        "author_hash": hashlib.sha1(str(author).encode()).hexdigest()[:12] if author else "",
        "query": query, "is_uc_mention": bool(UC_RX.search(f"{title} {text}")),
    }


def iso(d):
    if d is None or d == "": return ""
    if isinstance(d, (int, float)): return datetime.fromtimestamp(d, tz=timezone.utc).isoformat()
    if isinstance(d, datetime): return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).isoformat()
    return str(d)


def cutoff(months):
    return datetime.now(timezone.utc) - timedelta(days=30 * months)


_session = None
def session():
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({"User-Agent": S.USER_AGENT, "Accept-Language": "en-IN,en;q=0.9"})
    return _session


def get(url, params=None, headers=None, tries=3, as_json=False, timeout=30):
    """GET with retry and back-off. Raises after the last try."""
    last = None
    for i in range(tries):
        try:
            r = session().get(url, params=params, headers=headers, timeout=timeout)
            if r.status_code == 429:
                time.sleep(5 * (i + 1)); continue
            r.raise_for_status()
            time.sleep(S.REQUEST_PAUSE_S)
            return r.json() if as_json else r
        except Exception as e:  # noqa
            last = e; time.sleep(2 * (i + 1))
    raise RuntimeError(f"GET failed {url}: {last}")


def load_cached(source):
    """Return (cached_rows, seen_ids) from data/raw/{source}.csv if present."""
    from pathlib import Path
    import pandas as pd
    csv_p = Path(__file__).resolve().parent.parent / f"data/raw/{source}.csv"
    if not csv_p.exists():
        return [], set()
    try:
        rows = pd.read_csv(csv_p).to_dict("records")
        return rows, {str(r["id"]) for r in rows if r.get("id")}
    except Exception:
        return [], set()

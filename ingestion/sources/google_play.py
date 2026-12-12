# Play Store reviews via the open-source google-play-scraper (no key, no login).
import json
from datetime import timezone
from pathlib import Path
import pandas as pd
from google_play_scraper import Sort, reviews
from config import settings as S
from ingestion.common import cutoff, post

ROOT = Path(__file__).resolve().parent.parent.parent


def _load_existing(want):
    csv_p = ROOT / "data/raw/google_play.csv"
    log_p = ROOT / "data/raw/collection_log.json"
    if not csv_p.exists():
        return [], set()
    try:
        prev_full = log_p.exists() and json.loads(log_p.read_text()).get("size") == "full"
        df = pd.read_csv(csv_p)
        if not prev_full and len(df) < want:
            return [], set()
        rows = df.to_dict("records")
        return rows, {str(r["id"]) for r in rows if r.get("id")}
    except Exception:
        return [], set()


def fetch(lim, log):
    want, out, token = lim["google_play"], [], None
    stop = cutoff(S.MONTHS_BACK)
    existing, seen_ids = _load_existing(want)
    while len(out) < want:
        batch, token = reviews(S.PLAY_APP_ID, lang=S.PLAY_LANG, country=S.PLAY_COUNTRY, sort=Sort.NEWEST,
                               count=min(200, want - len(out)), continuation_token=token)
        if not batch: break
        hit_existing = False
        for r in batch:
            rid = f"go_{r['reviewId']}"
            if rid in seen_ids:
                hit_existing = True
                break
            at = r["at"].replace(tzinfo=timezone.utc) if r.get("at") else None
            if at and at < stop: token = None; break
            out.append(post(r["reviewId"], "google_play", r.get("content"), date=at, rating=r.get("score"),
                            sub_source=r.get("reviewCreatedVersion") or "", author=r.get("userName"),
                            url=f"https://play.google.com/store/apps/details?id={S.PLAY_APP_ID}"))
        log(f"Play Store: {len(out)} new reviews" + (f" (+{len(existing)} cached)" if existing else ""))
        if hit_existing or token is None or getattr(token, "token", None) is None: break
    if existing:
        out = (out + existing)[:want]
    return out

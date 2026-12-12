# ingestion/run_ingestion.py
# Fetch every source live, clean, and write data/raw/*.csv + collection_log.json.
#   python -m ingestion.run_ingestion                 # click-size run, all sources
#   python -m ingestion.run_ingestion --size full     # deep run (Play Store 20k)
#   python -m ingestion.run_ingestion --sources google_play app_store
import argparse, concurrent.futures, importlib, json, threading, time
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
from config import settings as S
from ingestion.common import COLUMNS

ROOT = Path(__file__).resolve().parent.parent
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"
SOURCES = ["google_play", "app_store", "youtube", "reddit", "trustpilot", "consumer_complaints", "uc_filings"]


def clean(df):
    funnel = [["Collected (all sources)", int(len(df))]]
    df = df[df.text.astype(str).str.split().str.len() >= S.MIN_WORDS]
    funnel.append([f"After removing < {S.MIN_WORDS} words", int(len(df))])
    df = df.assign(_k=df.text.str.lower().str.replace(r"\W+", " ", regex=True).str.strip())
    df = df.drop_duplicates("id").drop_duplicates(["source", "_k"]).drop(columns="_k")
    funnel.append(["After removing duplicates", int(len(df))])
    return df, funnel


def run(sources=None, size="click", log=print, on_progress=None):
    sources = sources or SOURCES
    lim = S.LIMITS[size]
    RAW.mkdir(parents=True, exist_ok=True); PROC.mkdir(parents=True, exist_ok=True)
    rows, per, errors, t0 = [], {}, {}, time.time()
    log_lock = threading.Lock()

    def _safe_log(msg):
        with log_lock:
            log(msg)

    def _fetch_one(s):
        _safe_log(f"Fetching {s} …")
        if on_progress: on_progress(s, "fetching", 0)
        try:
            got = importlib.import_module(f"ingestion.sources.{s}").fetch(lim, _safe_log)
            if on_progress: on_progress(s, "done", len(got))
            return s, got, None
        except Exception as e:
            if on_progress: on_progress(s, "error", 0)
            return s, None, str(e)[:200]

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(sources))) as pool:
        results = list(pool.map(_fetch_one, sources))

    for s, got, err in results:
        if err is not None:
            errors[s] = err; per[s] = 0; log(f"{s}: FAILED - {err[:120]}"); continue
        if s == "uc_filings":
            json.dump(got, open(PROC / "public_facts.json", "w"), ensure_ascii=False, indent=1)
            per[s] = len(got); log(f"UC filings: {len(got)} facts saved"); continue
        per[s] = len(got)
        if got:
            pd.DataFrame(got, columns=COLUMNS).to_csv(RAW / f"{s}.csv", index=False)
        rows += got
        log(f"{s}: {len(got)} rows")
    # keep earlier data for sources that failed this time, so one blocked site does not wipe the corpus
    for s in sources:
        if s != "uc_filings" and per.get(s, 0) == 0 and (RAW / f"{s}.csv").exists():
            old = pd.read_csv(RAW / f"{s}.csv"); rows += old.to_dict("records"); log(f"{s}: kept {len(old)} rows from the last successful fetch")
    if not rows:
        raise RuntimeError("No source returned data. Check network access: " + json.dumps(errors))
    df, funnel = clean(pd.DataFrame(rows, columns=COLUMNS))
    df.to_csv(RAW / "all_raw.csv", index=False)
    meta = {"collected_at": datetime.now(timezone.utc).isoformat(), "size": size, "months_back": S.MONTHS_BACK,
            "per_source_raw": per, "errors": errors, "funnel": funnel, "seconds": round(time.time() - t0)}
    json.dump(meta, open(RAW / "collection_log.json", "w"), indent=2)
    log(f"Saved {len(df)} clean posts in {meta['seconds']}s")
    return meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", nargs="*", default=None, choices=SOURCES)
    ap.add_argument("--size", default="click", choices=["click", "full"])
    a = ap.parse_args()
    run(a.sources, a.size)

# python -m pytest tests -q   (runs offline: every site is replaced by tests/fake_network.py)
import json
from pathlib import Path
import pandas as pd
from tests import fake_network


def test_parsers_shape():
    from ingestion.sources import app_store, trustpilot, consumer_complaints, uc_filings, reddit
    rows = app_store.parse(fake_network.APPSTORE_FEED)
    assert len(rows) == len(fake_network.TEXTS) and rows[0]["source"] == "app_store" and rows[0]["rating"] in range(1, 6)
    tp = trustpilot.parse(fake_network.TRUSTPILOT_HTML)
    assert len(tp) == 4 and tp[0]["text"]
    links = consumer_complaints.list_links(fake_network.CC_LIST)
    assert len(links) == 4
    c = consumer_complaints.parse_complaint(fake_network.CC_PAGE.format("Electrician never came and support did not respond."), links[0])
    assert "Electrician" in c["text"] and c["title"]
    f = uc_filings.extract(fake_network.FILING_TEXT, "Letter", "https://x")
    assert any("84%" in x["fact"] for x in f)
    assert len(reddit.parse_listing(fake_network.REDDIT_LISTING)) == 3
    assert len(reddit.parse_comments(fake_network.REDDIT_COMMENTS, 10)) == 3


def test_end_to_end(tmp_path, monkeypatch):
    fake_network.install()
    from ingestion import run_ingestion
    from pipeline import build
    monkeypatch.setattr(run_ingestion, "RAW", tmp_path / "raw"); monkeypatch.setattr(run_ingestion, "PROC", tmp_path / "proc")
    meta = run_ingestion.run(size="click", log=lambda m: None)
    assert all(meta["per_source_raw"][s] > 0 for s in run_ingestion.SOURCES), meta
    df = pd.read_csv(tmp_path / "raw/all_raw.csv")
    assert set(df.source) >= {"google_play", "app_store", "youtube", "reddit", "trustpilot", "consumer_complaints"}
    proc = tmp_path / "proc"; (proc / "seed_facts.json").write_text("[]")
    monkeypatch.setattr(build, "RAW", tmp_path / "raw"); monkeypatch.setattr(build, "PROC", proc); monkeypatch.setattr(build, "OUT", tmp_path / "data.json")
    monkeypatch.setattr(build, "ROOT", tmp_path)
    out = build.run(log=lambda m: None, deep_n=0)
    assert out["funnel"]["total"] == len(df) and out["opportunities"] and out["public_facts"]
    assert json.loads((tmp_path / "data.json").read_text())["n_sources"] >= 6

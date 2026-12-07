from pathlib import Path

import pandas as pd
import pytest

from scripts.verify_publication import check_tables


def test_published_tables_match_tracked_scan_data():
    root = Path(__file__).resolve().parents[1]
    exports = root / "data/exports"
    metrics = pd.read_csv(exports / "all_events_metrics.csv")
    stats = pd.read_csv(exports / "stats_summary.csv")
    paper = (root / "docs/paper_draft.md").read_text(encoding="utf8")
    check_tables(paper, metrics, stats)
    stats.loc[0, "peak_lag_minutes"] += 10
    with pytest.raises(ValueError, match="Lag table"):
        check_tables(paper, metrics, stats)

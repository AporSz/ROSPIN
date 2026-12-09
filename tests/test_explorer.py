"""Offline unit tests for Figure 7 and the interactive HTML Secondary Dosimeter Explorer."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from src.visualization.make_explorer import (
    build_explorer_html,
    main,
    save_deep_night_and_contrasts_figure,
)


def test_explorer_cli_runs_cleanly_without_swpc_parquets(tmp_path):
    root = Path(__file__).resolve().parents[1]
    fig_out = tmp_path / "figure_7.png"
    html_out = tmp_path / "dosimeter_explorer.html"

    rc = main([
        "--exports-dir", str(root / "data" / "exports"),
        "--config", str(root / "config" / "config.yaml"),
        "--g16-flux", str(tmp_path / "missing_g16.parquet"),
        "--g18-flux", str(tmp_path / "missing_g18.parquet"),
        "--figure-output", str(fig_out),
        "--html-output", str(html_out),
    ])
    assert rc == 0
    assert fig_out.is_file() and fig_out.stat().st_size > 20_000
    assert html_out.is_file() and html_out.stat().st_size > 20_000

    html = html_out.read_text(encoding="utf-8")
    # Zero external CDN script or stylesheet dependencies (only standard SVG XMLNS URI allowed)
    assert "https://" not in html
    assert not re.search(r'<script[^>]+src=|<link[^>]+href="https?://', html, re.IGNORECASE)
    match = re.search(
        r'<script id="explorer-data" type="application/json">(.*?)</script>',
        html,
        flags=re.DOTALL,
    )
    assert match is not None
    payload = json.loads(match.group(1).replace("<\\/", "</"))
    assert payload["events"] == ["baseline", "control_flare", "event_1", "event_2", "event_3"]
    assert len(payload["enhanced_stats"]) == 240
    assert len(payload["contrasts"]) == 126
    assert len(payload["sgps_comparison"]) == 24

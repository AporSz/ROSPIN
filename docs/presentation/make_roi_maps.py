"""Generate two ROI maps for the presentation.

1. roi_pacific_wide.png  -- zoomed-out Pacific with a rectangle around the ROI.
2. roi_closeup.png        -- just the ROI area.

The ROI is the locked equatorial Pacific box from config/config.yaml:
    latitude  [-5, 5], longitude [-110, -100].
"""

from __future__ import annotations

from pathlib import Path

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

LAT_MIN, LAT_MAX = -5.0, 5.0
LON_MIN, LON_MAX = -110.0, -100.0

OUT_DIR = Path(__file__).resolve().parent


def _land_ocean(ax) -> None:
    ax.add_feature(cfeature.OCEAN, facecolor="#afc8e0")
    ax.add_feature(cfeature.LAND, facecolor="#d9cdb3")
    ax.coastlines(resolution="110m", linewidth=0.6)


def make_wide() -> Path:
    fig = plt.figure(figsize=(10, 6))
    ax = fig.add_subplot(1, 1, 1, projection=ccrs.PlateCarree())
    ax.set_extent([-180, -60, -55, 55], crs=ccrs.PlateCarree())
    _land_ocean(ax)
    ax.add_patch(
        Rectangle(
            (LON_MIN, LAT_MIN),
            LON_MAX - LON_MIN,
            LAT_MAX - LAT_MIN,
            linewidth=2.0,
            edgecolor="#d55e00",
            facecolor="none",
            transform=ccrs.PlateCarree(),
            zorder=5,
        )
    )
    out = OUT_DIR / "roi_pacific_wide.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def make_closeup() -> Path:
    fig = plt.figure(figsize=(6, 6))
    ax = fig.add_subplot(1, 1, 1, projection=ccrs.PlateCarree())
    ax.set_extent([LON_MIN, LON_MAX, LAT_MIN, LAT_MAX], crs=ccrs.PlateCarree())
    _land_ocean(ax)
    out = OUT_DIR / "roi_closeup.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def main(argv: list[str] | None = None) -> int:
    print("wrote", make_wide())
    print("wrote", make_closeup())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

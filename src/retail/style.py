"""Ortak grafik stili: notebook (matplotlib) ve dashboard (Plotly) aynı renkleri kullanır."""
from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[2]
IMAGES = ROOT / "images"

BLUE = "#257de0"      # ana seri
ORANGE = "#f47230"    # vurgu (tatil, seçili öğe)
AQUA = "#00b894"
GRAY = "#9c9c9c"      # bağlam / "diğer"
RED = "#ec4647"       # düşüş
INK = "#191919"
INK_2 = "#666666"
GRID = "#e6e6e6"
SERIES = [BLUE, ORANGE, AQUA, "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", RED]
SEQUENTIAL = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

MONTHS_TR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def use_style() -> None:
    mpl.rcParams.update(
        {
            "figure.figsize": (10, 4.5),
            "figure.dpi": 110,
            "savefig.dpi": 150,
            "savefig.bbox": "tight",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": GRAY,
            "axes.labelcolor": INK_2,
            "axes.titlesize": 13,
            "axes.titleweight": "semibold",
            "axes.titlelocation": "left",
            "axes.titlecolor": INK,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "axes.prop_cycle": mpl.cycler(color=SERIES),
            "lines.linewidth": 2,
            "xtick.color": INK_2,
            "ytick.color": INK_2,
            "legend.frameon": False,
            "font.size": 10.5,
        }
    )


def money(x: float, _pos=None) -> str:
    """$ değerlerini kısa yazar: 1.2M, 350K."""
    a = abs(x)
    if a >= 1e9:
        return f"${x / 1e9:.1f}B"
    if a >= 1e6:
        return f"${x / 1e6:.0f}M" if a >= 1e7 else f"${x / 1e6:.1f}M"
    if a >= 1e3:
        return f"${x / 1e3:.0f}K"
    return f"${x:.0f}"


money_fmt = FuncFormatter(money)
pct_fmt = FuncFormatter(lambda x, _p: f"{x:.0%}")


def save(fig: plt.Figure, name: str) -> Path:
    IMAGES.mkdir(exist_ok=True)
    path = IMAGES / f"{name}.png"
    fig.savefig(path, facecolor="white")
    return path

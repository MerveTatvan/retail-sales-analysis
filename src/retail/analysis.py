"""Dört iş sorusunun analiz fonksiyonları.

Notebook'lar ve Streamlit dashboard aynı fonksiyonları kullanır; böylece
iki yerde gösterilen sayılar her zaman aynıdır.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.seasonal import seasonal_decompose

ROOT = Path(__file__).resolve().parents[2]
SQL_PATH = ROOT / "sql" / "analiz_sorgulari.sql"

FACTORS = {
    "temperature_c": "Sıcaklık (°C)",
    "fuel_price": "Yakıt fiyatı ($/galon)",
    "cpi": "TÜFE (CPI)",
    "unemployment": "İşsizlik (%)",
}
# Not: indirim (MarkDown) verisi Kasım 2011'de başladığı için geçen yıla göre
# kıyaslanamaz; ayrı ele alınır (markdown_effect).


# --------------------------------------------------------------------------- SQL
@lru_cache(maxsize=1)
def _queries() -> dict[str, str]:
    text = SQL_PATH.read_text(encoding="utf-8")
    parts = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.MULTILINE)
    return {name: body.strip() for name, body in zip(parts[1::2], parts[2::2])}


def run_sql(name: str, sales: pd.DataFrame) -> pd.DataFrame:
    """sql/analiz_sorgulari.sql içindeki adlandırılmış sorguyu `sales` tablosu üzerinde çalıştırır."""
    con = duckdb.connect()
    con.register("sales", sales)
    try:
        return con.execute(_queries()[name]).df()
    finally:
        con.close()


# ------------------------------------------------------------------ S1: trendler
def weekly_totals(sales: pd.DataFrame) -> pd.DataFrame:
    w = (
        sales.groupby("Date", as_index=False)
        .agg(sales=("Weekly_Sales", "sum"), Holiday=("Holiday", "first"))
        .sort_values("Date")
    )
    w["rolling_4w"] = w["sales"].rolling(4).mean()
    w["Year"] = w["Date"].dt.year
    w["Week"] = w["Date"].dt.isocalendar().week.astype(int)
    return w


def monthly_totals(sales: pd.DataFrame) -> pd.DataFrame:
    """Ay × yıl toplamları. Aylar farklı sayıda hafta (4 veya 5 Cuma) içerdiği için
    haftalık ortalama da verilir; aylar arası kıyasta bu ortalama kullanılmalıdır."""
    m = (
        sales.groupby(["Year", "Month"])
        .agg(sales=("Weekly_Sales", "sum"), weeks=("Date", "nunique"))
        .reset_index()
    )
    m["avg_weekly_sales"] = m["sales"] / m["weeks"]
    return m


def decompose_weekly(sales: pd.DataFrame) -> pd.DataFrame:
    """Haftalık toplam satışı trend + mevsimsellik + kalıntı olarak ayırır (52 haftalık dönem)."""
    w = weekly_totals(sales).set_index("Date")["sales"]
    res = seasonal_decompose(w, model="additive", period=52)
    return pd.DataFrame(
        {"observed": res.observed, "trend": res.trend, "seasonal": res.seasonal, "resid": res.resid}
    ).reset_index()


def yearly_summary(sales: pd.DataFrame) -> pd.DataFrame:
    return run_sql("yearly_summary", sales)


# ---------------------------------------------------------- S2: en iyi / en kötü
def store_ranking(sales: pd.DataFrame) -> pd.DataFrame:
    return run_sql("store_ranking", sales)


def dept_ranking(sales: pd.DataFrame) -> pd.DataFrame:
    return run_sql("dept_ranking", sales)


def type_summary(sales: pd.DataFrame) -> pd.DataFrame:
    return run_sql("type_summary", sales)


# --------------------------------------------------------- S3: departman katkısı
def dept_contribution(sales: pd.DataFrame) -> pd.DataFrame:
    return run_sql("dept_contribution", sales)


def depts_for_share(contribution: pd.DataFrame, share: float = 0.80) -> int:
    """Satışın `share` kadarını kaç departmanın getirdiği."""
    return int((contribution["cum_share"] < share).sum() + 1)


def dept_holiday_share(sales: pd.DataFrame) -> pd.DataFrame:
    return run_sql("dept_holiday_share", sales)


# ------------------------------------------------------ S4: düşüş etkenleri
def store_week_panel(sales: pd.DataFrame, drop_threshold: float = 0.10) -> pd.DataFrame:
    """Mağaza × hafta paneli ve iki düşüş tanımı.

    - drop_vs_trend: satış, mağazanın önceki 8 haftalık ortalamasının %10'undan fazla altında
    - drop_vs_last_year: satış, geçen yılın aynı ISO haftasının %10'undan fazla altında
      (mevsimselliği dışarıda bırakır; yalnızca 2011–2012 haftaları için hesaplanabilir)
    """
    p = run_sql("store_week", sales).sort_values(["Store", "Date"]).reset_index(drop=True)
    g = p.groupby("Store")["sales"]
    p["trend_8w"] = g.transform(lambda s: s.shift(1).rolling(8).mean())
    p["pct_vs_trend"] = p["sales"] / p["trend_8w"] - 1

    last_year = p[["Store", "Year", "Week", "sales", *FACTORS]].copy()
    last_year["Year"] += 1
    p = p.merge(last_year, on=["Store", "Year", "Week"], how="left", suffixes=("", "_ly"))
    p["pct_vs_last_year"] = p["sales"] / p["sales_ly"] - 1
    for f in FACTORS:
        p[f"{f}_chg"] = p[f] - p[f"{f}_ly"]

    p["drop_vs_trend"] = p["pct_vs_trend"] < -drop_threshold
    p["drop_vs_last_year"] = p["pct_vs_last_year"] < -drop_threshold
    p["is_holiday"] = p["Holiday"] != ""
    return p


def drop_month_profile(panel: pd.DataFrame) -> pd.DataFrame:
    """Düşüş haftalarının aylara göre oranı (mevsimsel düşüşleri görünür kılar)."""
    v = panel.dropna(subset=["pct_vs_trend"])
    return (
        v.groupby("Month")
        .agg(weeks=("drop_vs_trend", "size"), drop_rate=("drop_vs_trend", "mean"))
        .reset_index()
    )


def drop_factor_profile(panel: pd.DataFrame, flag: str = "drop_vs_last_year") -> pd.DataFrame:
    """Düşüş haftaları ile diğer haftalarda etkenlerin geçen yıla göre değişimi.

    Seviye yerine geçen yıla göre değişim kullanılır: aksi halde mağazalar arası
    farklar (ör. bir şehrin hep daha sıcak olması) sonuca karışır.
    """
    v = panel.dropna(subset=["pct_vs_last_year"])
    rows = []
    for f, label in FACTORS.items():
        col = f"{f}_chg"
        d, n = v.loc[v[flag], col], v.loc[~v[flag], col]
        pooled_sd = v[col].std()
        rows.append(
            {
                "factor": label,
                "drop_weeks_mean_change": d.mean(),
                "other_weeks_mean_change": n.mean(),
                "difference": d.mean() - n.mean(),
                "std_difference": (d.mean() - n.mean()) / pooled_sd if pooled_sd else np.nan,
            }
        )
    return pd.DataFrame(rows).sort_values("std_difference", key=np.abs, ascending=False)


def factor_correlations(panel: pd.DataFrame) -> pd.DataFrame:
    """Satışın geçen yıla göre değişimi ile etkenlerin geçen yıla göre değişimi arasındaki korelasyon."""
    v = panel.dropna(subset=["pct_vs_last_year"])
    cols = {"pct_vs_last_year": "Satış değişimi (YoY %)"} | {f"{f}_chg": l for f, l in FACTORS.items()}
    return v[list(cols)].rename(columns=cols).corr()


def factor_regression(panel: pd.DataFrame):
    """Standartlaştırılmış OLS: satışın YoY değişimini etkenlerin YoY değişimiyle açıklar.

    Amaç tahmin değil, hangi etkenin ne kadar ilişkili olduğunu görmektir.
    Mağaza sabit etkileri eklenir; standart hatalar mağazaya göre kümelenir.
    """
    v = panel.dropna(subset=["pct_vs_last_year", *[f"{f}_chg" for f in FACTORS]]).copy()
    v = v[np.isfinite(v["pct_vs_last_year"])]
    # Uç değerleri (iade ağırlıklı haftalar vb.) %1–%99 aralığına kırp
    lo, hi = v["pct_vs_last_year"].quantile([0.01, 0.99])
    y = v["pct_vs_last_year"].clip(lo, hi) * 100
    X = v[[f"{f}_chg" for f in FACTORS]]
    X = (X - X.mean()) / X.std()
    X.columns = list(FACTORS.values())
    X["Tatil haftası"] = v["is_holiday"].astype(float)
    X = X.join(pd.get_dummies(v["Store"], prefix="store", drop_first=True, dtype=float))
    X = sm.add_constant(X)
    if v["Store"].nunique() >= 5:
        model = sm.OLS(y, X).fit(cov_type="cluster", cov_kwds={"groups": v["Store"]})
    else:  # çok az mağaza seçiliyse kümeleme yapılamaz; dirençli (HC1) hata kullanılır
        model = sm.OLS(y, X).fit(cov_type="HC1")
    keep = [*FACTORS.values(), "Tatil haftası"]
    table = pd.DataFrame(
        {
            "coef_pct_points": model.params[keep],
            "ci_low": model.conf_int().loc[keep, 0],
            "ci_high": model.conf_int().loc[keep, 1],
            "p_value": model.pvalues[keep],
        }
    ).sort_values("coef_pct_points", key=np.abs, ascending=False)
    return model, table


def markdown_effect(panel: pd.DataFrame) -> pd.DataFrame:
    """İndirim verisinin olduğu dönemde (Kasım 2011 sonrası), indirim yoğunluğuna göre
    satışın 8 haftalık trende göre sapması. Tatil haftaları ayrı tutulur."""
    v = panel[panel["has_markdown_data"]].dropna(subset=["pct_vs_trend"]).copy()
    v["markdown_level"] = pd.qcut(
        v["markdown"].rank(method="first"), 4, labels=["Q1 (en düşük)", "Q2", "Q3", "Q4 (en yüksek)"]
    )
    return (
        v.groupby(["is_holiday", "markdown_level"], observed=True)
        .agg(weeks=("sales", "size"), avg_markdown=("markdown", "mean"),
             avg_pct_vs_trend=("pct_vs_trend", "mean"), drop_rate=("drop_vs_trend", "mean"))
        .reset_index()
    )

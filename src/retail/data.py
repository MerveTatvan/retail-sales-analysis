"""Veri hazırlama: ham Kaggle dosyalarını tek bir analiz tablosunda birleştirir.

Çıktı: data/processed/sales.parquet (mağaza × departman × hafta, bir satır)
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
SALES_PATH = PROCESSED / "sales.parquet"

MARKDOWN_COLS = [f"MarkDown{i}" for i in range(1, 6)]

# Kaggle yarışma sayfasında verilen tatil haftaları (haftanın Cuma tarihi)
HOLIDAYS = {
    "Super Bowl": ["2010-02-12", "2011-02-11", "2012-02-10"],
    "Labor Day": ["2010-09-10", "2011-09-09", "2012-09-07"],
    "Thanksgiving": ["2010-11-26", "2011-11-25", "2012-11-23"],
    "Christmas": ["2010-12-31", "2011-12-30", "2012-12-28"],
}


def _holiday_lookup() -> dict[pd.Timestamp, str]:
    return {pd.Timestamp(d): name for name, dates in HOLIDAYS.items() for d in dates}


def load_raw(raw_dir: Path = RAW) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    missing = [f for f in ("train.csv", "features.csv", "stores.csv") if not (raw_dir / f).exists()]
    if missing:
        raise FileNotFoundError(
            f"{raw_dir} içinde eksik dosya: {', '.join(missing)}. "
            "README'deki 'Get the data' adımına bakın."
        )
    train = pd.read_csv(raw_dir / "train.csv", parse_dates=["Date"])
    features = pd.read_csv(raw_dir / "features.csv", parse_dates=["Date"])
    stores = pd.read_csv(raw_dir / "stores.csv")
    return train, features, stores


def build_sales_table(train: pd.DataFrame, features: pd.DataFrame, stores: pd.DataFrame) -> pd.DataFrame:
    """Üç dosyayı birleştirir ve analizde kullanılan sütunları türetir."""
    df = (
        train.merge(features.drop(columns="IsHoliday"), on=["Store", "Date"], how="left")
        .merge(stores, on="Store", how="left")
    )

    # Tarih özellikleri
    df["Year"] = df["Date"].dt.year
    df["Month"] = df["Date"].dt.month
    df["Week"] = df["Date"].dt.isocalendar().week.astype(int)
    df["Quarter"] = df["Date"].dt.quarter
    df["YearMonth"] = df["Date"].dt.to_period("M").dt.to_timestamp()

    # Tatil etiketi
    df["Holiday"] = df["Date"].map(_holiday_lookup()).fillna("")

    # İndirimler: boş = o hafta indirim kaydı yok → 0; ayrıca bayrak
    df["HasMarkDownData"] = df[MARKDOWN_COLS].notna().any(axis=1)
    df[MARKDOWN_COLS] = df[MARKDOWN_COLS].fillna(0.0)
    df["TotalMarkDown"] = df[MARKDOWN_COLS].sum(axis=1)

    # Negatif satışlar iade olarak işaretlenir (analizden çıkarılmaz, toplamlarda yer alır)
    df["IsReturn"] = df["Weekly_Sales"] < 0

    # Alan: Size kare fit cinsindendir; metrekareye çevrilmiş hali de tutulur
    df["Size_m2"] = df["Size"] * 0.092903
    # Sıcaklık Fahrenheit → Celsius
    df["Temperature_C"] = (df["Temperature"] - 32) * 5 / 9

    return df.sort_values(["Store", "Dept", "Date"]).reset_index(drop=True)


def prepare(raw_dir: Path = RAW, out_path: Path = SALES_PATH) -> pd.DataFrame:
    df = build_sales_table(*load_raw(raw_dir))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False)
    return df


def load_sales(path: Path = SALES_PATH) -> pd.DataFrame:
    """İşlenmiş tabloyu okur; yoksa önce üretir."""
    if not path.exists():
        return prepare(out_path=path)
    return pd.read_parquet(path)


if __name__ == "__main__":
    out = prepare()
    print(f"{len(out):,} satır yazıldı → {SALES_PATH.relative_to(ROOT)}")

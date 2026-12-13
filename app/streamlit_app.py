"""Perakende satış analizi dashboard'u.

Çalıştırma:  streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retail import analysis as a  # noqa: E402
from retail import style as sty  # noqa: E402
from retail.data import load_sales  # noqa: E402

st.set_page_config(page_title="Perakende Satış Analizi", layout="wide")

FONT = dict(family="Inter, -apple-system, Helvetica, Arial, sans-serif", size=13, color=sty.INK)


def tidy(fig: go.Figure, height: int = 380, money_y: bool = True) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=50, b=10), font=FONT,
        plot_bgcolor="white", paper_bgcolor="white", hovermode="closest",
        legend=dict(orientation="h", yanchor="top", y=-0.12, x=0, title=None),
        title=dict(x=0, font=dict(size=15)),
    )
    fig.update_xaxes(showgrid=False, linecolor=sty.GRAY)
    fig.update_yaxes(gridcolor=sty.GRID, zeroline=False)
    if money_y:
        fig.update_yaxes(tickprefix="$", tickformat="~s")
    return fig


def money(x: float) -> str:
    return sty.money(x)


# ----------------------------------------------------------------------------- veri
@st.cache_data(show_spinner="Veri yükleniyor…")
def get_sales() -> pd.DataFrame:
    return load_sales()


@st.cache_data
def get_panel(stores: tuple[int, ...]) -> pd.DataFrame:
    s = get_sales()
    return a.store_week_panel(s[s.Store.isin(stores)])


try:
    sales_all = get_sales()
except FileNotFoundError as e:
    st.error(str(e))
    st.stop()

# -------------------------------------------------------------------------- filtreler
st.sidebar.header("Filtreler")
types = st.sidebar.multiselect("Mağaza tipi", ["A", "B", "C"], default=["A", "B", "C"])
store_options = sorted(sales_all.loc[sales_all.Type.isin(types), "Store"].unique())
stores = st.sidebar.multiselect("Mağaza", store_options, placeholder="Tümü")
years = st.sidebar.multiselect("Yıl", [2010, 2011, 2012], default=[2010, 2011, 2012])
st.sidebar.caption(
    "Veri: Walmart Recruiting – Store Sales Forecasting (Kaggle). "
    "45 mağaza, 81 departman, Şubat 2010 – Ekim 2012."
)

sel_stores = tuple(stores) if stores else tuple(store_options)
if not sel_stores or not years:
    st.warning("En az bir mağaza tipi ve bir yıl seçin.")
    st.stop()
sales = sales_all[sales_all.Store.isin(sel_stores) & sales_all.Year.isin(years)]

st.title("Perakende Satış Analizi")
st.caption(f"{len(sel_stores)} mağaza · {', '.join(map(str, sorted(years)))}")

tab1, tab2, tab3 = st.tabs(["Genel bakış", "Performans ve departmanlar", "Düşüş analizi"])

# ---------------------------------------------------------------- 1. genel bakış
with tab1:
    w = a.weekly_totals(sales)
    ys = a.yearly_summary(sales_all[sales_all.Store.isin(sel_stores)])
    last = ys.dropna(subset=["yoy_growth"]).tail(1)
    hol = sales[sales.Holiday != ""]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam satış", money(sales.Weekly_Sales.sum()))
    c2.metric("Ortalama haftalık satış", money(w.sales.mean()))
    if len(last):
        c3.metric(f"Büyüme {int(last.Year.iloc[0]) - 1}→{int(last.Year.iloc[0])}",
                  f"{last.yoy_growth.iloc[0]:+.1%}", help="Aynı haftalar (Şubat–Ekim) karşılaştırılır.")
    c4.metric("Tatil haftalarının payı", f"{hol.Weekly_Sales.sum() / sales.Weekly_Sales.sum():.1%}",
              help="Super Bowl, Labor Day, Thanksgiving, Christmas haftaları.")

    fig = go.Figure()
    fig.add_scatter(x=w.Date, y=w.sales, name="Haftalık satış", line=dict(color=sty.BLUE, width=2),
                    hovertemplate="%{x|%d.%m.%Y}<br>%{y:$,.0f}<extra></extra>")
    fig.add_scatter(x=w.Date, y=w.rolling_4w, name="4 haftalık ortalama",
                    line=dict(color=sty.INK_2, width=1.5, dash="dash"), hoverinfo="skip")
    h = w[w.Holiday != ""]
    fig.add_scatter(x=h.Date, y=h.sales, mode="markers", name="Tatil haftası",
                    marker=dict(color=sty.ORANGE, size=9, line=dict(color="white", width=2)),
                    text=h.Holiday, hovertemplate="%{text}<br>%{x|%d.%m.%Y}<br>%{y:$,.0f}<extra></extra>")
    fig = tidy(fig.update_layout(title="Haftalık toplam satış"), 420)
    fig.update_xaxes(tickformat="%m.%Y")
    st.plotly_chart(fig, width="stretch")

    left, right = st.columns([3, 2])
    m = a.monthly_totals(sales)
    m["Ay"] = m.Month.map(lambda i: sty.MONTHS_TR[i - 1])
    pivot = m.pivot(index="Year", columns="Ay", values="avg_weekly_sales")[
        [x for x in sty.MONTHS_TR if x in set(m.Ay)]]
    heat = px.imshow(pivot / 1e6, color_continuous_scale=sty.SEQUENTIAL, aspect="auto", text_auto=".1f",
                     labels=dict(color="M$", x="", y=""))
    heat.update_yaxes(tickvals=list(pivot.index), ticktext=[str(y) for y in pivot.index])
    left.plotly_chart(tidy(heat.update_layout(title="Ay içindeki ortalama haftalık satış (milyon $)"),
                           300, money_y=False), width="stretch")
    right.markdown(
        "**Okuma notu**\n\n"
        "- Satış yıl boyunca yatay; hareketin tamamı Kasım–Aralık'ta.\n"
        "- Zirve, Noel'den **önceki** hafta. Veri setindeki 'Christmas' etiketi 31 Aralık haftasıdır ve düşüktür.\n"
        "- Ocak, yılın en zayıf ayı.\n\n"
        "**Öneri:** stok ve personel planı Thanksgiving–Noel arasındaki 5 haftaya göre yapılmalı."
    )

# -------------------------------------------------- 2. performans ve departmanlar
with tab2:
    sr = a.store_ranking(sales_all[sales_all.Store.isin(sel_stores)])
    metric_label = {
        "total_sales": "Toplam satış",
        "weekly_sales_per_m2": "m² başına haftalık satış",
        "growth_2011_2012": "Büyüme 2011→2012",
    }
    metric = st.radio("Sıralama ölçütü", list(metric_label), format_func=metric_label.get, horizontal=True)
    n = min(10, len(sr))
    top = sr.nlargest(n, metric)
    bottom = sr.nsmallest(n, metric)
    fmt = "%{x:.1%}" if metric == "growth_2011_2012" else "%{x:$,.0f}"

    def ranking_bar(d: pd.DataFrame, title: str, color: str) -> go.Figure:
        d = d.sort_values(metric)
        f = go.Figure(go.Bar(x=d[metric], y="Mağaza " + d.Store.astype(str), orientation="h",
                             marker_color=color, customdata=d.Type,
                             hovertemplate="%{y} (Tip %{customdata})<br>" + fmt + "<extra></extra>"))
        f = tidy(f.update_layout(title=title), 360, money_y=False)
        f.update_xaxes(tickformat=".0%" if metric == "growth_2011_2012" else "$~s", gridcolor=sty.GRID)
        f.update_yaxes(gridcolor="rgba(0,0,0,0)")
        return f

    c1, c2 = st.columns(2)
    c1.plotly_chart(ranking_bar(top, f"En iyi {n}", sty.BLUE), width="stretch")
    c2.plotly_chart(ranking_bar(bottom, f"En zayıf {n}", sty.GRAY), width="stretch")

    st.subheader("Departman katkısı")
    contrib = a.dept_contribution(sales)
    n80 = a.depts_for_share(contrib)
    st.markdown(f"**{len(contrib)} departmandan {n80} tanesi satışın %80'ini getiriyor.**")
    t30 = contrib.head(30).copy()
    t30["Dept"] = t30.Dept.astype(str)
    c1, c2 = st.columns(2)
    bars = go.Figure(go.Bar(x=t30.Dept, y=t30.share,
                            marker_color=[sty.BLUE if c == "A" else sty.GRAY for c in t30.abc_class],
                            hovertemplate="Departman %{x}<br>Pay %{y:.1%}<extra></extra>"))
    bars = tidy(bars.update_layout(title="Departman payı (ilk 30, gri = A sınıfı dışı)"), 340, money_y=False)
    bars.update_yaxes(tickformat=".0%"); bars.update_xaxes(type="category")
    c1.plotly_chart(bars, width="stretch")
    cum = go.Figure(go.Scatter(x=t30.Dept, y=t30.cum_share, mode="lines+markers",
                               line=dict(color=sty.BLUE, width=2),
                               hovertemplate="İlk %{pointNumber} + 1 departman<br>%{y:.1%}<extra></extra>"))
    cum.add_hline(y=0.8, line_dash="dash", line_color=sty.ORANGE, annotation_text="%80")
    cum = tidy(cum.update_layout(title="Kümülatif pay"), 340, money_y=False)
    cum.update_yaxes(tickformat=".0%", range=[0, 1]); cum.update_xaxes(type="category")
    c2.plotly_chart(cum, width="stretch")

    with st.expander("Tablolar"):
        st.dataframe(sr, width="stretch", hide_index=True)
        st.dataframe(contrib, width="stretch", hide_index=True)

# ------------------------------------------------------------------ 3. düşüş analizi
with tab3:
    panel_all = get_panel(sel_stores)
    panel = panel_all[panel_all.Year.isin(years)]
    v = panel.dropna(subset=["pct_vs_last_year"])

    c1, c2, c3 = st.columns(3)
    c1.metric("Trende göre düşüş haftası", f"{panel.drop_vs_trend.mean():.1%}",
              help="Satış, önceki 8 haftalık ortalamanın %10'undan fazla altında.")
    c2.metric("Geçen yıla göre düşüş haftası", f"{v.drop_vs_last_year.mean():.1%}" if len(v) else "–",
              help="Satış, geçen yılın aynı haftasının %10'undan fazla altında (2011–2012).")
    c3.metric("Ocak'taki düşüş oranı",
              f"{panel.loc[panel.Month == 1, 'drop_vs_trend'].mean():.0%}" if (panel.Month == 1).any() else "–")

    mp = a.drop_month_profile(panel)
    mp["Ay"] = mp.Month.map(lambda i: sty.MONTHS_TR[i - 1])
    f = go.Figure(go.Bar(x=mp.Ay, y=mp.drop_rate,
                         marker_color=[sty.RED if r > 0.15 else sty.GRAY for r in mp.drop_rate],
                         hovertemplate="%{x}: %{y:.0%}<extra></extra>"))
    f = tidy(f.update_layout(title="Trende göre düşüş yaşayan mağaza-hafta oranı, aylara göre"), 320, money_y=False)
    f.update_yaxes(tickformat=".0%")
    st.plotly_chart(f, width="stretch")

    if len(v) > 50 and v.drop_vs_last_year.sum() >= 10:
        c1, c2 = st.columns(2)
        prof = a.drop_factor_profile(panel).sort_values("std_difference")
        fp = go.Figure(go.Bar(x=prof.std_difference, y=prof.factor, orientation="h",
                              marker_color=[sty.RED if abs(x) >= 0.1 else sty.GRAY for x in prof.std_difference],
                              customdata=prof[["drop_weeks_mean_change", "other_weeks_mean_change"]],
                              hovertemplate="%{y}<br>Düşüş haftaları: %{customdata[0]:+.2f}"
                                            "<br>Diğer haftalar: %{customdata[1]:+.2f}<extra></extra>"))
        fp = tidy(fp.update_layout(title="Düşüş haftalarında etkenlerin geçen yıla göre değişimi"),
                  320, money_y=False)
        fp.update_xaxes(title="Fark (standart sapma)", gridcolor=sty.GRID, zeroline=True,
                        zerolinecolor=sty.INK_2)
        c1.plotly_chart(fp, width="stretch")

        _, coefs = a.factor_regression(panel)
        coefs = coefs.sort_values("coef_pct_points")
        fr = go.Figure(go.Scatter(
            x=coefs.coef_pct_points, y=coefs.index, mode="markers",
            marker=dict(color=sty.BLUE, size=10),
            error_x=dict(type="data", symmetric=False, color=sty.GRAY,
                         array=coefs.ci_high - coefs.coef_pct_points,
                         arrayminus=coefs.coef_pct_points - coefs.ci_low),
            customdata=coefs.p_value,
            hovertemplate="%{y}<br>%{x:+.2f} puan<br>p = %{customdata:.3f}<extra></extra>"))
        fr = tidy(fr.update_layout(title="Regresyon: satışın YoY değişimine etki (yüzde puan)"),
                  320, money_y=False)
        fr.update_xaxes(gridcolor=sty.GRID, zeroline=True, zerolinecolor=sty.INK_2)
        c2.plotly_chart(fr, width="stretch")
    else:
        st.info("Geçen yıla göre karşılaştırma için 2011 ve 2012'yi seçin ya da daha fazla mağaza ekleyin.")

    st.markdown(
        "**Okuma notu:** Düşüşlerin çoğu takvimden kaynaklanır (Ocak, tatil sonrası). Mevsimsellikten "
        "arındırılmış düşüşlerde yakıt fiyatı artışı ve soğuk hava öne çıkar; ancak etkiler küçüktür ve "
        "**ilişki nedensellik değildir**."
    )

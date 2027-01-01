import json
import math
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
import plotly.graph_objects as go


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "alpha_data"
REPORT = ROOT / "reports" / "alpha_oos_report.json"

st.set_page_config(
    page_title="ASTRE QUANT PRO",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded"
)

lang = st.sidebar.radio(
    "Language / اللغة",
    ["العربية", "English"]
)

ar = lang == "العربية"


def tr(arabic, english):
    return arabic if ar else english


direction = "rtl" if ar else "ltr"

st.markdown(
    f"""
    <style>
    .stApp {{
        background: #050b14;
        color: #e2e8f0;
    }}
    [data-testid="stSidebar"] {{
        background: #091524;
    }}
    [data-testid="stMainBlockContainer"] {{
        direction: {direction};
    }}
    h1, h2, h3 {{
        color: #22d3ee !important;
    }}
    [data-testid="stMetric"] {{
        background: #0c1929;
        border: 1px solid #164e63;
        border-radius: 14px;
        padding: 16px;
    }}
    [data-testid="stMetricValue"] {{
        color: #67e8f9;
    }}
    </style>
    """,
    unsafe_allow_html=True
)


def load_report(uploaded=None):
    try:
        if uploaded is not None:
            report = json.load(uploaded)
        elif REPORT.exists():
            report = json.loads(
                REPORT.read_text(encoding="utf-8")
            )
        else:
            return {}

        if not isinstance(report, dict):
            return {}

        if report.get("mode") != "out_of_sample_paper":
            return {}

        if report.get("live_trading") is not False:
            return {}

        return report

    except (OSError, ValueError, TypeError):
        return {}


def number(value, digits=2):
    try:
        value = float(value)
        if math.isfinite(value):
            return f"{value:,.{digits}f}"
    except (ValueError, TypeError):
        pass
    return "—"


def load_market():
    records = []

    for path in sorted(DATA.glob("*.csv")):
        try:
            df = pd.read_csv(path)

            required = [
                "timestamp",
                "price",
                "volume",
                "liquidity",
                "change24h"
            ]

            if not all(c in df.columns for c in required):
                continue

            df = df[required].apply(
                pd.to_numeric, errors="coerce"
            )

            df = df.replace(
                [float("inf"), float("-inf")],
                float("nan")
            ).dropna()

            df = df[
                (df["price"] > 0)
                & (df["timestamp"] >= 0)
                & (df["volume"] >= 0)
                & (df["liquidity"] >= 0)
            ]

            df = df.sort_values("timestamp")

            if df.empty:
                continue

            last = df.iloc[-1]

            records.append({
                "asset": path.stem,
                "price": float(last["price"]),
                "change": float(last["change24h"]),
                "volume": float(last["volume"]),
                "liquidity": float(last["liquidity"]),
                "timestamp": float(last["timestamp"]),
                "samples": len(df)
            })

        except (OSError, ValueError, TypeError):
            continue

    return pd.DataFrame(records)


st.sidebar.title("ASTRE QUANT PRO")

st.sidebar.caption(
    tr("مركز المراقبة الكمي", "Quant Monitoring Center")
)

st.sidebar.success(
    tr("وضع المراقبة فقط", "READ-ONLY MODE")
)

uploaded = st.sidebar.file_uploader(
    tr("رفع تقرير OOS", "Upload OOS report"),
    type=["json"]
)

if st.sidebar.button(
    tr("تحديث البيانات", "Refresh data")
):
    st.rerun()


report = load_report(uploaded)
market = load_market()

st.title("ASTRE QUANT PRO")

st.caption(
    "QUANTITATIVE TRADING INTELLIGENCE | V1.0"
)

st.info(
    tr(
        "التداول الحقيقي معطل — واجهة مراقبة فقط",
        "LIVE TRADING DISABLED — READ ONLY"
    )
)

if not report:
    st.warning(
        tr(
            "تقرير OOS غير متوفر. ارفعه من القائمة الجانبية.",
            "OOS report unavailable. Upload it from the sidebar."
        )
    )

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    tr("رأس المال التجريبي", "Paper Equity"),
    number(report.get("final_equity"), 4)
)

c2.metric(
    tr("صافي الربح بالدولار", "Net PnL USD"),
    number(report.get("net_pnl"), 4)
)

c3.metric(
    tr("العملات المختبرة", "Tested Assets"),
    number(report.get("assets_tested"), 0)
)

c4.metric(
    tr("الصفقات المغلقة", "Closed Trades"),
    number(report.get("closed_trades"), 0)
)

st.divider()

left, right = st.columns([2, 1])

with left:

    st.subheader(
        tr("رادار السوق", "MARKET RADAR")
    )

    if not market.empty:

        angles = [
            i * 360 / len(market)
            for i in range(len(market))
        ]

        colors = [
            "#22c55e" if x > 0
            else "#ef4444" if x < 0
            else "#eab308"
            for x in market["change"]
        ]

        fig = go.Figure()

        fig.add_trace(
            go.Scatterpolar(
                r=[1] * len(market),
                theta=angles,
                mode="markers+text",
                text=market["asset"],
                textposition="top center",
                marker=dict(
                    size=13,
                    color=colors
                ),
                customdata=market[
                    ["price", "change"]
                ].values,
                hovertemplate=(
                    "%{text}<br>"
                    "Price: %{customdata[0]}<br>"
                    "24h: %{customdata[1]:.2f}%"
                    "<extra></extra>"
                )
            )
        )

        fig.add_trace(
            go.Scatterpolar(
                r=[0],
                theta=[0],
                mode="markers+text",
                text=["ASTRE"],
                textposition="middle center",
                marker=dict(
                    size=65,
                    color="#164e63"
                ),
                hoverinfo="skip"
            )
        )

        fig.update_layout(
            paper_bgcolor="#050b14",
            plot_bgcolor="#050b14",
            font=dict(color="#67e8f9"),
            showlegend=False,
            height=500,
            margin=dict(l=40, r=40, t=40, b=40),
            polar=dict(
                bgcolor="#091524",
                radialaxis=dict(
                    range=[0, 1.25],
                    showticklabels=False,
                    gridcolor="#164e63"
                ),
                angularaxis=dict(
                    showticklabels=False,
                    gridcolor="#164e63"
                )
            )
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.caption(
            tr(
                "الألوان تمثل تغير السعر خلال 24 ساعة وليست إشارات تداول.",
                "Colors represent 24h price changes, not trading signals."
            )
        )

    else:
        st.info(
            tr(
                "لا توجد بيانات سوق متاحة",
                "No market data available"
            )
        )


with right:

    st.subheader(
        tr("حالة النظام", "SYSTEM STATUS")
    )

    st.metric(
        tr("الاستراتيجية", "Strategy"),
        "V5.1"
    )

    st.metric(
        tr("معامل الربحية", "Profit Factor"),
        number(report.get("profit_factor"), 4)
    )

    st.metric(
        tr("نسبة نجاح الصفقات", "Win Rate"),
        number(report.get("win_rate_pct")) + "%"
    )

    st.metric(
        tr("الفجوات الزمنية", "Time Gaps"),
        number(report.get("time_gaps"), 0)
    )

    st.metric(
        tr("العينات التاريخية", "Historical Samples"),
        number(
            market["samples"].sum()
            if not market.empty else None,
            0
        )
    )

st.divider()

st.subheader(
    tr("الاختبار المستقل", "OOS VALIDATION")
)

checks = report.get("validation_checks", {})

if not isinstance(checks, dict):
    checks = {}

conditions = [
    (
        "minimum_30_days",
        "إكمال 30 يومًا",
        "Minimum 30 days"
    ),
    (
        "minimum_100_closed_trades",
        "إغلاق 100 صفقة",
        "Minimum 100 closed trades"
    ),
    (
        "positive_net_pnl",
        "صافي أرباح إيجابي",
        "Positive net PnL"
    ),
    (
        "positive_expectancy",
        "متوسط عائد إيجابي",
        "Positive expectancy"
    ),
    (
        "profit_factor_above_1_2",
        "معامل ربحية أعلى من 1.2",
        "Profit factor above 1.2"
    ),
    (
        "all_frozen_assets_present",
        "تغطية جميع العملات المثبتة",
        "All frozen assets present"
    )
]

passed = sum(
    checks.get(key) is True
    for key, _, _ in conditions
)

st.progress(passed / len(conditions))

st.write(
    tr("الشروط المجتازة", "Passed checks"),
    f"{passed} / {len(conditions)}"
)

for key, arabic, english in conditions:

    value = checks.get(key)

    if value is True:
        st.success(tr(arabic, english))
    elif value is False:
        st.warning(tr(arabic, english))
    else:
        st.caption(
            tr(arabic, english) + " — "
            + tr("غير متوفر", "Unavailable")
        )

st.divider()

st.subheader(
    tr("مراقبة العملات", "MARKET MONITOR")
)

if not market.empty:

    table = market.copy()

    table["timestamp"] = pd.to_datetime(
        table["timestamp"],
        unit="s",
        utc=True,
        errors="coerce"
    )

    table = table.sort_values(
        "volume",
        ascending=False
    )

    if ar:
        table = table.rename(columns={
            "asset": "العملة",
            "price": "السعر",
            "change": "التغير 24 ساعة %",
            "volume": "حجم التداول",
            "liquidity": "السيولة",
            "timestamp": "وقت العينة UTC",
            "samples": "العينات"
        })

    st.dataframe(
        table,
        use_container_width=True,
        hide_index=True
    )

else:
    st.info(
        tr(
            "ملفات البيانات غير متوفرة",
            "Market data files unavailable"
        )
    )

st.divider()

st.caption(
    tr("وقت تحميل الواجهة", "Dashboard loaded at")
    + ": "
    + datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )
)

st.caption(
    "ASTRE QUANT PRO | DASHBOARD V1.0"
)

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
BASELINE = ROOT / "alpha_oos_baseline.json"

st.set_page_config(
    page_title="ASTRE QUANT PRO V2",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded"
)

lang = st.sidebar.radio(
    "Language / اللغة",
    ["العربية", "English"]
)

ar = lang == "العربية"


def tr(a, b):
    return a if ar else b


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
        background: linear-gradient(
            145deg, #102438, #091524
        );
        border: 1px solid #164e63;
        border-radius: 16px;
        padding: 16px;
        box-shadow: 0 0 12px #0891b21a;
    }}
    [data-testid="stMetricValue"] {{
        color: #67e8f9;
        font-size: 26px;
    }}
    .stButton button {{
        border: 1px solid #0891b2;
        border-radius: 10px;
        background: #0c1929;
        color: #67e8f9;
    }}
    </style>
    """,
    unsafe_allow_html=True
)


def read_json(path):
    try:
        value = json.loads(
            path.read_text(encoding="utf-8")
        )
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def load_report():
    report = read_json(REPORT)

    if report.get("mode") != "out_of_sample_paper":
        return {}

    if report.get("live_trading") is not False:
        return {}

    if report.get("strategy") != "v51_intelligent":
        return {}

    return report


def num(value, digits=2):
    try:
        value = float(value)
        if math.isfinite(value):
            return f"{value:,.{digits}f}"
    except (ValueError, TypeError, OverflowError):
        pass
    return "—"


def percent(value):
    result = num(value)
    return result + "%" if result != "—" else result


def get_value(report, *keys):
    for key in keys:
        if key in report:
            return report[key]
    return None


def utc_time(value):
    try:
        return datetime.fromtimestamp(
            float(value), timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S UTC")
    except (ValueError, TypeError, OSError, OverflowError):
        return "—"


@st.cache_data(ttl=60, show_spinner=False)
def load_market(data_path, baseline_path):
    records = []

    baseline = read_json(Path(baseline_path))
    assets = baseline.get("assets", [])

    frozen = {
        a for a in assets if isinstance(a, str)
    } if isinstance(assets, list) else set()

    required = [
        "timestamp",
        "price",
        "volume",
        "liquidity",
        "change24h"
    ]

    for path in sorted(Path(data_path).glob("*.csv")):

        if frozen and path.stem not in frozen:
            continue

        try:
            df = pd.read_csv(
                path, usecols=required
            )

            df = df.apply(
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

            df = df.sort_values(
                "timestamp"
            ).drop_duplicates(
                "timestamp", keep="last"
            )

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


def market_radar(market):

    fig = go.Figure()

    if not market.empty:

        count = len(market)

        angles = [
            i * 360 / count
            for i in range(count)
        ]

        colors = [
            "#22c55e" if x > 0
            else "#ef4444" if x < 0
            else "#eab308"
            for x in market["change"]
        ]

        fig.add_trace(
            go.Scatterpolar(
                r=[1] * count,
                theta=angles,
                mode="markers",
                text=market["asset"],
                marker=dict(
                    size=13,
                    color=colors,
                    line=dict(
                        color="#67e8f9",
                        width=0.6
                    )
                ),
                customdata=market[
                    ["price", "change"]
                ].values,
                hovertemplate=(
                    "%{text}<br>"
                    "USD: %{customdata[0]}<br>"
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
            textfont=dict(
                size=16,
                color="#67e8f9"
            ),
            marker=dict(
                size=85,
                color="#082f49",
                line=dict(
                    color="#22d3ee",
                    width=2
                )
            ),
            hoverinfo="skip"
        )
    )

    fig.update_layout(
        paper_bgcolor="#050b14",
        plot_bgcolor="#050b14",
        font=dict(color="#67e8f9"),
        height=460,
        showlegend=False,
        margin=dict(l=25, r=25, t=25, b=25),
        polar=dict(
            bgcolor="#091524",
            radialaxis=dict(
                range=[0, 1.25],
                dtick=0.2,
                showticklabels=False,
                gridcolor="#164e63"
            ),
            angularaxis=dict(
                showticklabels=False,
                dtick=30,
                gridcolor="#164e63"
            )
        )
    )

    return fig


st.sidebar.title("🌐 ASTRE QUANT PRO")

st.sidebar.caption(
    "QUANT INTELLIGENCE V2.0"
)

st.sidebar.success(
    tr("وضع المراقبة فقط", "READ ONLY")
)

st.sidebar.info(
    tr(
        "التداول الحقيقي معطل",
        "LIVE TRADING DISABLED"
    )
)

page = st.sidebar.radio(
    tr("مراكز التحكم", "CONTROL CENTERS"),
    [
        tr("الرئيسية", "Overview"),
        tr("الأداء المالي", "Performance"),
        tr("الصفقات", "Trades"),
        tr("إدارة المخاطر", "Risk Control"),
        tr("الاستراتيجيات", "Strategies"),
        tr("الاختبار المستقل", "OOS Validation"),
        tr("مراقبة النظام", "System Monitor")
    ]
)

auto = st.sidebar.checkbox(
    tr("التحديث التلقائي", "Auto refresh"),
    value=True
)

if st.sidebar.button(
    tr("تحديث الآن", "Refresh now")
):
    load_market.clear()
    st.rerun()

st.title("ASTRE QUANT PRO")

st.caption(
    "V2.0 | QUANTITATIVE INTELLIGENCE"
)

st.info(
    tr(
        "بيئة اختبار ومراقبة — لا تنفذ أوامر حقيقية",
        "PAPER MONITORING — NO REAL ORDERS"
    )
)


@st.fragment(run_every=60 if auto else None)
def dashboard():

    report = load_report()
    market = load_market(str(DATA), str(BASELINE))
    baseline = read_json(BASELINE)

    if not report:
        st.warning(
            tr(
                "تقرير الاختبار غير متوفر أو غير صالح",
                "OOS report missing or invalid"
            )
        )

    equity = report.get("final_equity")
    pnl = report.get("net_pnl")
    tested = report.get("assets_tested")
    frozen = report.get("assets_frozen")
    closed = report.get("closed_trades")

    wins = get_value(
        report, "wins", "winning_trades"
    )

    losses = get_value(
        report, "losses", "losing_trades"
    )

    opened = get_value(
        report, "open_positions", "open_trades"
    )

    days = get_value(
        report, "duration_days", "test_duration_days"
    )

    c1, c2 = st.columns(2)
    c3, c4 = st.columns(2)

    c1.metric(
        tr("رأس المال التجريبي USD", "Paper Equity USD"),
        num(equity, 4)
    )

    c2.metric(
        tr("صافي الربح USD", "Net PnL USD"),
        num(pnl, 6)
    )

    c3.metric(
        tr("الأصول المختبرة", "Tested Assets"),
        num(tested, 0) + " / " + num(frozen, 0)
    )

    c4.metric(
        tr("الصفقات المغلقة", "Closed Trades"),
        num(closed, 0)
    )

    st.divider()

    if page == tr("الرئيسية", "Overview"):

        st.subheader(
            tr("🌐 رادار السوق المركزي", "🌐 Market Radar")
        )

        if not market.empty:
            st.plotly_chart(
                market_radar(market),
                use_container_width=True
            )

            st.caption(
                tr(
                    "الألوان تمثل تغير السعر خلال 24 ساعة، وليست إشارات تداول.",
                    "Colors show 24h price changes, not trading signals."
                )
            )

            selected = st.selectbox(
                tr("اختر العملة", "Select asset"),
                market["asset"].tolist()
            )

            row = market[
                market["asset"] == selected
            ].iloc[0]

            a, b = st.columns(2)

            a.metric(
                tr("السعر USD", "Price USD"),
                num(row["price"], 8)
            )

            b.metric(
                tr("التغير 24 ساعة", "24h Change"),
                percent(row["change"])
            )

            st.caption(
                tr("وقت العينة", "Sample time")
                + ": "
                + utc_time(row["timestamp"])
            )

        else:
            st.warning(
                tr(
                    "بيانات السوق غير متوفرة",
                    "Market data unavailable"
                )
            )

        a, b = st.columns(2)

        a.metric(
            tr("معامل الربحية", "Profit Factor"),
            num(report.get("profit_factor"), 4)
        )

        b.metric(
            tr("نسبة النجاح", "Win Rate"),
            percent(report.get("win_rate_pct"))
        )

    elif page == tr("الأداء المالي", "Performance"):

        st.subheader(
            tr("📈 مركز الأداء المالي", "📈 Performance")
        )

        a, b = st.columns(2)

        a.metric(
            tr("العائد %", "Return %"),
            percent(report.get("return_pct"))
        )

        b.metric(
            tr("متوسط عائد الصفقة", "Expectancy"),
            num(report.get("expectancy"), 6)
        )

        a.metric(
            tr("معامل الربحية", "Profit Factor"),
            num(report.get("profit_factor"), 4)
        )

        b.metric(
            tr("الربح المحقق", "Realized PnL"),
            num(
                get_value(
                    report,
                    "realized_pnl",
                    "realized_profit"
                ),
                6
            )
        )

        st.caption(
            tr(
                "منحنى رأس المال سيظهر بعد توفير سجل تاريخي فعلي.",
                "Equity curve requires actual historical equity records."
            )
        )

    elif page == tr("الصفقات", "Trades"):

        st.subheader(
            tr("⚡ مركز الصفقات", "⚡ Trade Center")
        )

        a, b, c = st.columns(3)

        a.metric(
            tr("الرابحة", "Wins"),
            num(wins, 0)
        )

        b.metric(
            tr("الخاسرة", "Losses"),
            num(losses, 0)
        )

        c.metric(
            tr("المفتوحة", "Open"),
            num(opened, 0)
        )

        st.metric(
            tr("نسبة النجاح", "Win Rate"),
            percent(report.get("win_rate_pct"))
        )

        st.caption(
            tr(
                "هذه نتائج الاختبار المستقل وليست صفقات حقيقية.",
                "These are OOS results, not real trades."
            )
        )

    elif page == tr("إدارة المخاطر", "Risk Control"):

        st.subheader(
            tr("🛡️ إدارة المخاطر", "🛡️ Risk Control")
        )

        settings = baseline.get("settings", {})

        if not isinstance(settings, dict):
            settings = {}

        def setting_pct(key):
            try:
                return percent(
                    float(settings[key]) * 100
                )
            except (KeyError, ValueError, TypeError):
                return "—"

        a, b = st.columns(2)

        a.metric(
            tr("حجم المركز", "Position Size"),
            setting_pct("position_pct")
        )

        b.metric(
            tr("رسوم التداول", "Trading Fee"),
            setting_pct("fee")
        )

        a.metric(
            tr("الانزلاق السعري", "Slippage"),
            setting_pct("slip")
        )

        b.metric(
            tr(
                "أقصى تراجع لأصل منفرد",
                "Worst Asset Drawdown"
            ),
            percent(
                report.get("worst_asset_drawdown_pct")
            )
        )

        st.info(
            tr(
                "إعدادات الاختبار للعرض فقط ولا يمكن تعديلها من الواجهة.",
                "Frozen test settings are read-only."
            )
        )

    elif page == tr("الاستراتيجيات", "Strategies"):

        st.subheader(
            tr("🧠 مركز الاستراتيجيات", "🧠 Strategies")
        )

        st.markdown("### V5.1 INTELLIGENT")

        st.caption("BINANCE ALPHA")

        st.warning(
            tr(
                "استراتيجية مرشحة تحت الاختبار المستقل",
                "Candidate strategy under OOS evaluation"
            )
        )

        st.divider()

        st.markdown("### V4 PAPER ENGINE")

        st.caption("COINBASE")

        st.info(
            tr(
                "محرك محاكاة منفصل — غير متصل بهذه الواجهة حاليًا.",
                "Separate simulation engine — not connected here."
            )
        )

    elif page == tr(
        "الاختبار المستقل", "OOS Validation"
    ):

        st.subheader(
            tr("🧪 الاختبار المستقل", "🧪 OOS Validation")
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
                "صافي ربح إيجابي",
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
                "تغطية جميع الأصول",
                "All frozen assets present"
            )
        ]

        passed = sum(
            checks.get(key) is True
            for key, _, _ in conditions
        )

        st.metric(
            tr("الشروط المجتازة", "Passed Checks"),
            f"{passed} / 6"
        )

        st.progress(passed / 6)

        st.metric(
            tr("مدة الاختبار بالأيام", "Test Days"),
            num(days, 3) + " / 30"
        )

        try:
            duration = float(days)

            if math.isfinite(duration):
                st.progress(
                    min(1.0, max(0.0, duration / 30))
                )
        except (ValueError, TypeError):
            pass

        for key, arabic, english in conditions:

            value = checks.get(key)

            if value is True:
                st.success(tr(arabic, english))
            elif value is False:
                st.warning(tr(arabic, english))
            else:
                st.caption(
                    tr(arabic, english)
                    + " — "
                    + tr("غير متوفر", "Unavailable")
                )

    else:

        st.subheader(
            tr("🖥️ مراقبة النظام", "🖥️ System Monitor")
        )

        a, b = st.columns(2)

        a.metric(
            tr("عينات الاختبار", "OOS Samples"),
            num(report.get("samples"), 0)
        )

        b.metric(
            tr("الفجوات الزمنية", "Time Gaps"),
            num(report.get("time_gaps"), 0)
        )

        a.metric(
            tr("ملفات الأصول الصالحة", "Valid Asset Files"),
            len(market)
        )

        b.metric(
            tr("العينات التاريخية", "Historical Samples"),
            num(
                market["samples"].sum()
                if not market.empty else None,
                0
            )
        )

        st.caption(
            tr("مصدر التقرير", "Report source")
            + ": reports/alpha_oos_report.json"
        )

        if not market.empty:
            st.write(
                tr("أحدث عينة سوق", "Newest market sample")
                + ": "
                + utc_time(market["timestamp"].max())
            )

        st.info(
            tr(
                "التحديث يقرأ الملفات المحلية ولا يزامن GitHub تلقائيًا.",
                "Refresh reads local files; GitHub sync is separate."
            )
        )

    st.divider()

    with st.expander(
        tr("جدول مراقبة العملات", "Market Monitor")
    ):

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
                    "لا توجد بيانات",
                    "No data available"
                )
            )

    st.caption(
        tr("وقت قراءة الواجهة", "Dashboard read time")
        + ": "
        + datetime.now(timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        )
    )

    st.caption(
        "ASTRE QUANT PRO | DASHBOARD V2.0"
    )


dashboard()

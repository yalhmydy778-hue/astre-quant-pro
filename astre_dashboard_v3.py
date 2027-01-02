import json
import math
import html
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from astre_signal_center import scan_signals
from astre_position_monitor import monitor_positions
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "alpha_data"
REPORT = ROOT / "reports" / "alpha_oos_report.json"
BASELINE = ROOT / "alpha_oos_baseline.json"

st.set_page_config(
    page_title="ASTRE QUANT PRO V3",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
.stApp {
    background: #050d1c;
    color: #eaf2ff;
}
[data-testid="stHeader"] {
    background: #050d1c;
}
[data-testid="stSidebar"] {
    background: #091426;
    border-right: 1px solid #203b59;
}
[data-testid="stSidebar"] * {
    color: #eaf2ff !important;
}
.stApp p, .stApp label, .stApp h1,
.stApp h2, .stApp h3 {
    color: #eaf2ff !important;
}
[data-testid="stMetric"] {
    background: linear-gradient(145deg,#10243d,#091426);
    border: 1px solid #244765;
    border-radius: 12px;
    padding: 14px;
}
[data-testid="stMetricLabel"] * {
    color: #c1d5ed !important;
}
[data-testid="stMetricValue"] {
    color: #26d9f5 !important;
    font-size: 23px;
}
.block-container {
    padding: 1.5rem 1rem 2rem;
    max-width: 1800px;
}
.astre-title {
    color: #24d6f5;
    font-size: 32px;
    font-weight: 800;
    letter-spacing: 2px;
}
.astre-panel {
    background: #0b192d;
    border: 1px solid #244765;
    border-radius: 12px;
    padding: 15px;
    margin-bottom: 10px;
    color: #eaf2ff;
}
.stButton button {
    background: #123657;
    color: white;
    border: 1px solid #245b83;
}
</style>
""", unsafe_allow_html=True)


def read_json(path):
    try:
        value = json.loads(
            path.read_text(encoding="utf-8")
        )
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def number(value, digits=2):
    try:
        value = float(value)
        if math.isfinite(value):
            return f"{value:,.{digits}f}"
    except (ValueError, TypeError):
        pass
    return "—"


@st.cache_data(ttl=60, show_spinner=False)
def load_market(data_path, baseline_path):
    baseline = read_json(Path(baseline_path))
    assets = baseline.get("assets", [])

    if not isinstance(assets, list):
        return pd.DataFrame()

    frozen = {
        a for a in assets if isinstance(a, str)
    }

    if not frozen:
        return pd.DataFrame()

    records = []

    for path in sorted(Path(data_path).glob("*.csv")):
        if path.stem not in frozen:
            continue

        try:
            df = pd.read_csv(
                path,
                usecols=[
                    "timestamp",
                    "price",
                    "volume",
                    "liquidity",
                    "change24h"
                ]
            )

            for col in df.columns:
                df[col] = pd.to_numeric(
                    df[col], errors="coerce"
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

            if df.empty:
                continue

            row = df.sort_values(
                "timestamp"
            ).iloc[-1].to_dict()

            row["asset"] = path.stem
            records.append(row)

        except (OSError, ValueError, KeyError):
            continue

    return pd.DataFrame(records)


with st.sidebar:
    st.markdown(
        '<div class="astre-title">◈ ASTRE</div>',
        unsafe_allow_html=True
    )

    language = st.radio(
        "Language / اللغة",
        ["العربية", "English"]
    )

    ar = language == "العربية"

    def tr(a, e):
        return a if ar else e

    st.caption("QUANT PRO V3.0")

    pages = [
        tr("لوحة التحكم", "Dashboard"),
        tr("رادار السوق", "Market Radar"),
        tr("الإشارات", "Signals"),
        tr("الصفقات", "Trades"),
        tr("إدارة المخاطر", "Risk Management"),
        tr("الاستراتيجيات", "Strategies"),
        tr("الاختبار المستقل", "Validation"),
        tr("جودة البيانات", "Data Quality"),
        tr("الإعدادات", "Settings")
    ]

    page = st.radio(
        tr("القائمة الرئيسية", "Navigation"),
        pages
    )

    st.divider()

    st.success(
        tr("وضع المراقبة التجريبية",
           "Paper monitoring mode")
    )

    st.warning(
        tr("التداول الحقيقي معطل",
           "Live trading disabled")
    )

    auto = st.checkbox(
        tr("تحديث تلقائي", "Auto refresh"),
        value=True
    )

    if st.button(tr("تحديث البيانات", "Refresh")):
        st.cache_data.clear()
        st.rerun()


def panel(title, content):
    st.markdown(
        '<div class="astre-panel">'
        f'<b>{html.escape(str(title))}</b>'
        f'<p>{html.escape(str(content))}</p>'
        '</div>',
        unsafe_allow_html=True
    )


def radar(market):
    fig = go.Figure()

    for radius in [0.35, 0.65, 1.0]:
        fig.add_shape(
            type="circle",
            x0=-radius,
            y0=-radius,
            x1=radius,
            y1=radius,
            line=dict(
                color="#1679b0",
                width=2
            )
        )

    fig.add_trace(go.Scatter(
        x=[0],
        y=[0],
        mode="markers+text",
        text=["ASTRE"],
        textposition="middle center",
        marker=dict(
            size=85,
            color="#123d62",
            line=dict(
                color="#20dcff",
                width=3
            )
        ),
        textfont=dict(
            color="#32dfff",
            size=16
        ),
        hoverinfo="skip"
    ))

    if not market.empty:
        selected = market.sort_values(
            "volume", ascending=False
        ).head(8)

        for i, (_, row) in enumerate(
            selected.iterrows()
        ):
            angle = (
                math.pi / 2
                - 2 * math.pi * i / len(selected)
            )

            x = math.cos(angle)
            y = math.sin(angle)
            change = float(row["change24h"])

            color = (
                "#00dc98" if change > 0
                else "#ff526b" if change < 0
                else "#f4c542"
            )

            label = (
                f"{html.escape(str(row['asset']))}"
                f"<br>${number(row['price'], 6)}"
                f"<br>{change:+.2f}%"
            )

            fig.add_annotation(
                x=x,
                y=y,
                text=label,
                showarrow=False,
                bgcolor="#0d2037",
                bordercolor=color,
                borderwidth=1,
                borderpad=5,
                font=dict(
                    color=color,
                    size=11
                )
            )

    fig.update_layout(
        height=390,
        paper_bgcolor="#0b192d",
        plot_bgcolor="#0b192d",
        margin=dict(l=5,r=5,t=5,b=5),
        showlegend=False,
        xaxis=dict(
            visible=False,
            range=[-1.55,1.55]
        ),
        yaxis=dict(
            visible=False,
            range=[-1.45,1.45],
            scaleanchor="x"
        )
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displayModeBar": False}
    )


def market_table(market):
    if market.empty:
        st.warning(
            tr("بيانات السوق غير متوفرة",
               "Market data unavailable")
        )
    else:
        st.dataframe(
            market[
                [
                    "asset",
                    "price",
                    "change24h",
                    "volume",
                    "liquidity"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

def equity_curve(report):
    st.subheader(tr(
        "منحنى رأس المال المحقق",
        "Realized Equity Curve"
    ))

    trades = report.get("trade_log", [])

    if not isinstance(trades, list) or not trades:
        st.info(tr(
            "بانتظار الصفقات المغلقة",
            "Waiting for closed trades"
        ))
        return

    try:
        capital = float(report["initial_capital"])
        cutoff = float(report["cutoff_timestamp"])

        if not math.isfinite(capital) or capital <= 0:
            raise ValueError("Invalid capital")

        if not math.isfinite(cutoff):
            raise ValueError("Invalid cutoff")

        records = []

        for trade in trades:
            timestamp = float(trade["exit_time"])
            pnl = float(trade["pnl"])

            if not all(map(math.isfinite, [timestamp, pnl])):
                raise ValueError("Invalid trade data")

            if timestamp <= cutoff:
                raise ValueError("Invalid trade time")

            records.append({
                "timestamp": timestamp,
                "pnl": pnl
            })

        df = pd.DataFrame(records)

        df = df.groupby(
            "timestamp", as_index=False
        )["pnl"].sum()

        df = df.sort_values("timestamp")

        df["equity"] = capital + df["pnl"].cumsum()

        start = pd.DataFrame([{
            "timestamp": cutoff,
            "pnl": 0.0,
            "equity": capital
        }])

        df = pd.concat(
            [start, df],
            ignore_index=True
        )

        df["time"] = pd.to_datetime(
            df["timestamp"],
            unit="s",
            utc=True
        ).dt.tz_convert("Asia/Riyadh")

        final = float(df["equity"].iloc[-1])
        profit = final - capital
        return_pct = 100 * profit / capital

        color = (
            "#00dc98" if profit >= 0
            else "#ff526b"
        )

        st.metric(
            tr("رأس المال المحقق", "Realized Equity"),
            f"${final:,.6f}",
            f"{return_pct:+.6f}%"
        )

        fig = go.Figure()

        fig.add_trace(go.Scatter(
            x=df["time"],
            y=df["equity"],
            mode="lines",
            line=dict(
                color=color,
                width=3,
                shape="hv"
            ),
            name=tr("رأس المال", "Equity"),
            hovertemplate=(
                "%{x}<br>$%{y:.6f}<extra></extra>"
            )
        ))

        fig.add_hline(
            y=capital,
            line_dash="dot",
            line_color="#64748b"
        )

        fig.update_layout(
            height=310,
            paper_bgcolor="#0b192d",
            plot_bgcolor="#0b192d",
            font=dict(color="#eaf2ff"),
            margin=dict(l=10, r=10, t=15, b=10),
            showlegend=False,
            hovermode="x unified",
            xaxis=dict(
                gridcolor="#203b59",
                title=tr("توقيت السعودية", "Saudi Time")
            ),
            yaxis=dict(
                gridcolor="#203b59",
                tickprefix="$",
                tickformat=",.4f",
                autorange=True
            )
        )

        st.plotly_chart(
            fig,
            use_container_width=True,
            config={"displayModeBar": False}
        )

        st.caption(tr(
            "الأرباح والخسائر المحققة فقط من الاختبار التجريبي",
            "Realized paper backtest P&L only"
        ))

    except (KeyError, ValueError, TypeError, OverflowError):
        st.warning(tr(
            "تعذر قراءة بيانات منحنى الأداء",
            "Unable to read equity curve data"
        ))
def show_open_positions():

    st.subheader(tr(
        "المراكز المفتوحة",
        "Open Positions"
    ))

    try:
        result = monitor_positions(
            data_path=DATA,
            baseline_path=BASELINE,
        )

        if result["live_trading"] is not False:
            raise ValueError("Unsafe trading mode")

        col1, col2 = st.columns(2)

        col1.metric(
            tr("المراكز المفتوحة", "Open Positions"),
            result["open_positions"],
        )

        col2.metric(
            tr("الربح غير المحقق", "Unrealized P&L"),
            f"${result['total_unrealized_pnl']:,.6f}",
        )

        st.caption(tr(
            "مراقبة تجريبية فقط - التداول الحقيقي معطل",
            "Paper monitoring only - Live trading disabled"
        ))

        if result["missing_assets"]:
            st.warning(tr(
                "بيانات بعض الأصول غير متوفرة",
                "Some asset data is unavailable"
            ))

        if not result["positions"]:
            st.info(tr(
                "لا توجد مراكز مفتوحة في البيانات المتاحة",
                "No open positions in available data"
            ))
            return

        records = []

        for position in result["positions"]:

            records.append({
                tr("الأصل", "Asset"):
                    position["asset"],

                tr("الحالة", "Status"):
                    tr("مفتوح", "OPEN"),

                tr("سعر السوق", "Market Price"):
                    position["market_price"],

                tr("الربح غير المحقق", "Unrealized P&L"):
                    position["unrealized_pnl"],

                tr("الإشارة المعلقة", "Pending Signal"):
                    position["pending_signal"] or "-",

                tr("آخر عينة", "Last Sample"):
                    pd.to_datetime(
                        position["timestamp"],
                        unit="s",
                        utc=True,
                    ).tz_convert(
                        "Asia/Riyadh"
                    ).strftime("%Y-%m-%d %H:%M:%S"),
            })

        st.dataframe(
            pd.DataFrame(records),
            use_container_width=True,
            hide_index=True,
        )

        st.caption(tr(
            "سعر الدخول والكمية غير متاحين حاليًا",
            "Entry price and quantity currently unavailable"
        ))

    except Exception:
        st.error(tr(
            "تعذر تحميل بيانات المراكز المفتوحة",
            "Unable to load open positions"
        ))


def validation(report):
    checks = report.get("validation_checks", {})

    if not isinstance(checks, dict) or not checks:
        st.info(
            tr("تفاصيل الشروط غير متوفرة",
               "Validation checks unavailable")
        )
        return

    for name, value in checks.items():
        if value is True:
            st.success(str(name))
        elif value is False:
            st.warning(str(name))
        else:
            st.info(str(name))


@st.fragment(run_every=60 if auto else None)
def dashboard():
    report = read_json(REPORT)
    baseline = read_json(BASELINE)

    market = load_market(
        str(DATA), str(BASELINE)
    )

    st.markdown(
        '<div class="astre-title">'
        '◈ ASTRE QUANT PRO'
        '</div>',
        unsafe_allow_html=True
    )

    st.caption(
        "V3.0 | AI QUANTITATIVE TRADING SYSTEM"
    )

    if not report:
        st.warning(
            tr("تقرير الاختبار غير متوفر",
               "Validation report unavailable")
        )

    if page == pages[0]:
        cols = st.columns(4)

        cols[0].metric(
            tr("رأس المال الحالي", "Equity"),
            number(report.get("final_equity"), 4)
        )

        cols[1].metric(
            tr("صافي الربح", "Net P&L"),
            number(report.get("net_pnl"), 6)
        )

        cols[2].metric(
            tr("الصفقات المغلقة", "Closed Trades"),
            number(report.get("closed_trades"), 0)
        )

        cols[3].metric(
            tr("معدل النجاح", "Win Rate %"),
            number(report.get("win_rate_pct"), 2)
        )

        cols = st.columns(4)

        cols[0].metric(
            tr("الأصول المختبرة", "Assets Tested"),
            number(report.get("assets_tested"), 0)
        )

        cols[1].metric(
            tr("معامل الربح", "Profit Factor"),
            number(report.get("profit_factor"), 4)
        )

        cols[2].metric(
            tr("المراكز المفتوحة", "Open Positions"),
            number(report.get("open_positions"), 0)
        )

        cols[3].metric(
            tr("مدة الاختبار بالأيام", "Test Days"),
            number(report.get("duration_days"), 3)
        )

        left, right = st.columns([1.15, 1])

        with left:
            st.subheader(
                tr("رادار السوق", "ASTRE Radar")
            )
            radar(market)

        with right:
            st.subheader("ASTRE Analysis")

            if not market.empty:
                up = int(
                    (market["change24h"] > 0).sum()
                )
                down = int(
                    (market["change24h"] < 0).sum()
                )
                strength = up / len(market)

                panel(
                    tr("نسبة الأصول الصاعدة",
                       "Rising Assets"),
                    f"{strength * 100:.1f}%"
                )

                st.progress(strength)

                a, b = st.columns(2)
                a.metric(tr("صاعدة", "Rising"), up)
                b.metric(tr("هابطة", "Falling"), down)

            panel(
                tr("محرك الاستراتيجية", "Strategy"),
                report.get("strategy", "—")
            )

            panel(
                tr("حالة التنفيذ", "Execution"),
                tr("مراقبة فقط", "Monitoring only")
            )
        equity_curve(report)
        show_open_positions()
        left, right = st.columns(2)

        with left:
            st.subheader(
                tr("حالة الاختبار المستقل",
                   "Validation Status")
            )
            validation(report)

        with right:
            st.subheader(
                tr("حالة البيانات", "Data Status")
            )
            st.metric(
                tr("الأصول المتوفرة", "Available Assets"),
                len(market)
            )
            st.metric(
                tr("العينات", "Samples"),
                number(report.get("samples"), 0)
            )
            st.info(
                tr("التداول الحقيقي غير مفعل",
                   "Live execution disabled")
            )

        st.subheader(
            tr("مراقبة العملات", "Market Watch")
        )
        market_table(market)
        st.divider()

        st.subheader(tr(
            "مركز الإشارات الذكي",
            "Intelligent Signal Center"
        ))

        try:
            result = scan_signals(
                data_path=DATA,
                baseline_path=BASELINE
            )

            a, b, c = st.columns(3)

            a.metric(
                tr("الأصول المراقبة", "Monitored Assets"),
                result["assets_total"]
            )

            b.metric(
                tr("فرص الشراء", "Buy Candidates"),
                result["buy_candidates"]
            )

            c.metric(
                tr("الانتظار", "Waiting"),
                result["waiting"]
            )

            st.dataframe(
                pd.DataFrame(result["signals"]),
                use_container_width=True,
                hide_index=True
            )

        except Exception:
            st.warning(tr(
                "تعذر تحميل الإشارات",
                "Signals unavailable"
            ))

        st.divider()

        st.subheader(tr(
            "مراقبة المخاطر",
            "Risk Monitoring"
        ))

        a, b, c = st.columns(3)

        a.metric(
            tr("أسوأ تراجع لأصل %", "Worst Asset Drawdown %"),
            number(report.get("worst_asset_drawdown_pct"), 4)
        )

        b.metric(
            tr("متوسط عائد الصفقة", "Expectancy"),
            number(report.get("expectancy"), 6)
        )

        c.metric(
            tr("معامل الربح", "Profit Factor"),
            number(report.get("profit_factor"), 4)
        )

        st.warning(tr(
            "التداول الحقيقي معطل",
            "Live Trading Disabled"
        ))

        st.divider()

        st.subheader(tr(
            "سجل الصفقات المغلقة",
            "Closed Trade History"
        ))

        trades = report.get("trade_log", [])

        if isinstance(trades, list) and trades:
            st.dataframe(
                pd.DataFrame(trades),
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info(tr(
                "لا توجد صفقات متوفرة",
                "No trades available"
            ))

        st.divider()

        st.subheader(tr(
            "حداثة بيانات السوق",
            "Market Data Freshness"
        ))

        if not market.empty:
            latest = datetime.fromtimestamp(
                float(market["timestamp"].max()),
                timezone.utc
            )

            age = (
                datetime.now(timezone.utc) - latest
            ).total_seconds() / 60

            st.metric(
                tr("عمر أحدث عينة بالدقائق", "Latest Sample Age (min)"),
                f"{age:.1f}"
            )

            st.caption(
                latest.strftime("%Y-%m-%d %H:%M:%S UTC")
            )

            if 0 <= age <= 30:
                st.success(tr(
                    "أحدث عينة ضمن الفترة المتوقعة",
                    "Latest sample within expected interval"
                ))
            else:
                st.warning(tr(
                    "تحقق من حداثة البيانات",
                    "Check market data freshness"
                ))

        else:
            st.warning(tr(
                "بيانات السوق غير متوفرة",
                "Market data unavailable"
            ))
    elif page == pages[1]:
        radar(market)
        market_table(market)

    elif page == pages[2]:
        st.subheader(
            tr("مركز الإشارات الذكي", "Intelligent Signal Center")
        )

        st.info(
            tr("إشارات للمراقبة فقط - التنفيذ معطل",
               "Monitoring signals only - Execution disabled")
        )

        try:
            result = scan_signals(
                data_path=DATA,
                baseline_path=BASELINE
            )

            a, b, c = st.columns(3)

            a.metric(
                tr("الأصول المراقبة", "Assets Monitored"),
                result["assets_total"]
            )

            b.metric(
                tr("فرص شراء مرشحة", "Buy Candidates"),
                result["buy_candidates"]
            )

            c.metric(
                tr("انتظار", "Waiting"),
                result["waiting"]
            )

            records = []

            for s in result["signals"]:
                records.append({
                    tr("الأصل", "Asset"):
                        s["asset"],
                    tr("الإشارة", "Signal"):
                        s["decision"],
                    tr("الدرجة", "Score"):
                        s.get("score"),
                    tr("السبب", "Reason"):
                        s.get("reason"),
                    tr("التأكيدات", "Confirmations"):
                        s.get("confirmations"),
                    tr("السعر", "Price"):
                        s.get("price"),
                    tr("الزخم", "Momentum"):
                        s.get("momentum"),
                    tr("السيولة", "Liquidity"):
                        s.get("liquidity"),
                    tr("التقلب", "Volatility"):
                        s.get("volatility"),
                    tr("عمر البيانات بالثواني", "Data Age (s)"):
                        s.get("data_age_seconds"),
                    tr("الفلاتر المرفوضة", "Failed Filters"):
                        ", ".join(s.get("failed_filters", []))
                })

            st.dataframe(
                pd.DataFrame(records),
                use_container_width=True,
                hide_index=True
            )

            with st.expander(
                tr("تفاصيل تحليل المحرك", "Engine Analysis Details")
            ):
                st.json(result)

        except Exception as exc:
            st.error(
                tr("تعذر تحميل الإشارات",
                   "Unable to load signals")
            )
            st.caption(str(exc))

        market_table(market)

    elif page == pages[3]:
        st.subheader(tr("سجل الصفقات", "Trade History"))

        st.info(tr(
            "صفقات الاختبار التجريبي فقط",
            "Paper backtest trades only"
        ))

        a, b, c, d = st.columns(4)

        a.metric(
            tr("الصفقات المغلقة", "Closed Trades"),
            number(report.get("closed_trades"), 0)
        )

        b.metric(
            tr("الصفقات الرابحة", "Winning Trades"),
            number(report.get("winning_trades"), 0)
        )

        c.metric(
            tr("الصفقات الخاسرة", "Losing Trades"),
            number(report.get("losing_trades"), 0)
        )

        d.metric(
            tr("الربح المحقق", "Realized P&L"),
            number(report.get("realized_pnl"), 6)
        )

        trades = report.get("trade_log", [])

        if isinstance(trades, list) and trades:

            df = pd.DataFrame(trades)

            for col in ["entry_time", "exit_time"]:
                df[col] = pd.to_datetime(
                    df[col],
                    unit="s",
                    utc=True,
                    errors="coerce"
                ).dt.tz_convert("Asia/Riyadh")

                df[col] = df[col].dt.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )

            reasons = {
                "trend_reversal": tr(
                    "انعكاس الاتجاه", "Trend Reversal"
                ),
                "adaptive_stop_loss": tr(
                    "وقف الخسارة الذكي", "Adaptive Stop Loss"
                ),
                "trailing_profit": tr(
                    "حماية الأرباح", "Trailing Profit"
                ),
                "take_profit": tr(
                    "جني الأرباح", "Take Profit"
                )
            }

            df["exit_reason"] = df["exit_reason"].apply(
                lambda x: reasons.get(x, x)
            )

            columns = {
                "asset": tr("العملة", "Asset"),
                "entry_time": tr("وقت الدخول", "Entry Time"),
                "exit_time": tr("وقت الخروج", "Exit Time"),
                "entry_price": tr("سعر الشراء", "Entry Price"),
                "exit_price": tr("سعر البيع", "Exit Price"),
                "entry_score": tr("درجة الدخول", "Entry Score"),
                "pnl": tr("الربح والخسارة $", "P&L $"),
                "return_pct": tr("العائد %", "Return %"),
                "exit_reason": tr("سبب الإغلاق", "Exit Reason")
            }

            df = df[list(columns)].rename(columns=columns)

            def pnl_color(value):
                if value > 0:
                    return "color: #00dc98"
                if value < 0:
                    return "color: #ff526b"
                return "color: #f4c542"

            styled = df.style.map(
                pnl_color,
                subset=[
                    tr("الربح والخسارة $", "P&L $"),
                    tr("العائد %", "Return %")
                ]
            )

            st.dataframe(
                styled,
                use_container_width=True,
                hide_index=True
            )

        else:
            st.info(tr(
                "لا يوجد سجل صفقات متوفر",
                "No trade history available"
            ))

    elif page == pages[4]:
        st.subheader("ASTRE RISK CENTER")

        st.info(tr(
        "مراقبة المخاطر التجريبية فقط",
            "Paper Trading Risk Monitoring Only"
        ))
    
        settings = baseline.get("settings", {})
    
        c1, c2 = st.columns(2)
    
        with c1:
            st.metric(
                tr("أسوأ تراجع لأصل %", "Worst Asset Drawdown %"),
                number(report.get("worst_asset_drawdown_pct"), 4)
            )
    
        with c2:
            st.metric(
                tr("المراكز المفتوحة", "Open Positions"),
                report.get("open_positions", "N/A")
            )
    
        st.divider()
    
        st.subheader(tr(
            "إعدادات الحماية",
            "Protection Settings"
        ))
    
        risk_rows = []
    
        for key, ar, en, scale, unit in [
            ("position_pct", "حجم الصفقة من مخصص الأصل", "Asset Position Size", 100, "%"),
            ("fee", "رسوم التداول", "Trading Fee", 100, "%"),
            ("slip", "الانزلاق السعري", "Slippage", 100, "%"),
            ("score_min", "قوة الإشارة المطلوبة", "Minimum Signal Score", 1, ""),
            ("confirmations_required", "تأكيدات الدخول", "Entry Confirmations", 1, ""),
            ("cooldown_seconds", "الانتظار بعد الخسارة", "Loss Cooldown", 1/60, "min"),
            ("window_seconds", "نافذة التحليل", "Analysis Window", 1/60, "min"),
            ("max_gap_seconds", "أقصى فجوة للبيانات", "Maximum Data Gap", 1/60, "min"),
        ]:
            value = settings.get(key)
    
            risk_rows.append({
                tr("المؤشر", "Indicator"): tr(ar, en),
                tr("القيمة", "Value"): (
                    f"{value * scale:g} {unit}"
                    if isinstance(value, (int, float))
                    else "N/A"
                )
            })
    
        st.dataframe(
            pd.DataFrame(risk_rows),
            hide_index=True
        )
    
        st.divider()
    
        show_open_positions()
    
        st.warning(tr(
            "التداول الحقيقي غير معتمد. الاختبار المستقل مستمر.",
            "Live trading is not approved. Validation continues."
        ))
    
        with st.expander(tr(
            "الإعدادات التقنية",
            "Technical Settings"
        )):
            st.json(settings)

    elif page == pages[5]:
        st.subheader("ASTRE STRATEGY CENTER")

        panel(
            tr("الاستراتيجية المرشحة", "Candidate Strategy"),
            report.get("strategy", "V5.1")
        )

        st.info(tr(
            "الاستراتيجية قيد الاختبار المستقل",
            "Strategy Under Independent Validation"
        ))

        c1, c2 = st.columns(2)

        with c1:
            st.metric(
                tr("الصفقات المغلقة", "Closed Trades"),
                number(report.get("closed_trades"), 0)
            )
            st.metric(
                tr("معامل الربح", "Profit Factor"),
                number(report.get("profit_factor"), 4)
            )

        with c2:
            st.metric(
                tr("معدل النجاح %", "Win Rate %"),
                number(report.get("win_rate_pct"), 2)
            )
            st.metric(
                tr("صافي الربح", "Net Profit"),
                number(report.get("net_pnl"), 6)
            )

        st.divider()

        st.subheader(tr(
            "تقدم الاختبار المستقل",
            "Independent Validation Progress"
        ))

        days = float(report.get("duration_days") or 0)
        trades = int(report.get("closed_trades") or 0)

        st.caption(tr(
            f"مدة الاختبار: {days:.3f} من 30 يومًا",
            f"Duration: {days:.3f} / 30 days"
        ))

        st.progress(min(1.0, max(0.0, days / 30)))

        st.caption(tr(
            f"الصفقات المغلقة: {trades} من 100",
            f"Closed trades: {trades} / 100"
        ))

        st.progress(min(1.0, max(0.0, trades / 100)))

        st.divider()

        validation(report)

        st.warning(tr(
            "التداول الحقيقي غير معتمد",
            "Live Trading Not Approved"
        ))

        with st.expander(tr(
            "إعدادات الاستراتيجية",
            "Strategy Settings"
        )):
            st.json(baseline.get("settings", {}))

    elif page == pages[6]:
        st.subheader("ASTRE VALIDATION CENTER")

        st.info(tr(
            "الاختبار المستقل للاستراتيجية V5.1",
            "V5.1 Independent Validation"
        ))

        days = float(report.get("duration_days") or 0)
        trades = int(report.get("closed_trades") or 0)

        c1, c2 = st.columns(2)

        with c1:
            st.metric(
                tr("أيام الاختبار", "Testing Days"),
                f"{days:.2f} / 30"
            )
            st.progress(min(1.0, max(0.0, days / 30)))
            st.caption(
                tr("الأيام المتبقية", "Remaining Days")
                + f": {max(0, 30 - days):.2f}"
            )

        with c2:
            st.metric(
                tr("الصفقات المغلقة", "Closed Trades"),
                f"{trades} / 100"
            )
            st.progress(min(1.0, max(0.0, trades / 100)))
            st.caption(
                tr("الصفقات المتبقية", "Remaining Trades")
                + f": {max(0, 100 - trades)}"
            )

        st.divider()

        st.subheader(tr(
            "شروط الاعتماد",
            "Validation Requirements"
        ))

        checks = report.get("validation_checks", {})
        labels = {
            "minimum_30_days": tr(
                "اكتمال 30 يومًا",
                "Minimum 30 Days"
            ),
            "minimum_100_closed_trades": tr(
                "إغلاق 100 صفقة",
                "Minimum 100 Closed Trades"
            ),
            "positive_net_pnl": tr(
                "صافي ربح إيجابي",
                "Positive Net Profit"
            ),
            "positive_expectancy": tr(
                "متوسط عائد إيجابي للصفقة",
                "Positive Expectancy"
            ),
            "profit_factor_above_1_2": tr(
                "معامل ربح أكبر من 1.2",
                "Profit Factor Above 1.2"
            ),
            "all_frozen_assets_present": tr(
                "توفر جميع الأصول المحددة",
                "All Frozen Assets Present"
            )
        }

        passed = sum(
            checks.get(key) is True
            for key in labels
        )

        st.metric(
            tr("الشروط المجتازة", "Passed Requirements"),
            f"{passed} / 6"
        )

        st.progress(passed / 6)

        for key, label in labels.items():
            if checks.get(key) is True:
                st.success(label)
            elif checks.get(key) is False:
                st.warning(label)
            else:
                st.info(label + tr(
                    " - غير متوفر",
                    " - Unavailable"
                ))

        st.divider()

        st.warning(tr(
            "التداول الحقيقي غير معتمد",
            "Live Trading Not Approved"
        ))

        with st.expander(tr(
            "التقرير التقني الكامل",
            "Full Technical Report"
        )):
            st.json(report)

    elif page == pages[7]:
        st.subheader("ASTRE DATA QUALITY CENTER")
    
        st.info(tr(
            "مراقبة جودة البيانات وتغطية السوق",
            "Data Quality and Market Coverage"
        ))
    
        frozen = int(report.get("assets_frozen") or 0)
        tested = int(report.get("assets_tested") or 0)
        samples = report.get("samples")
        missing = report.get("missing_assets")
        coverage = tested / frozen if frozen > 0 else 0
    
        c1, c2 = st.columns(2)
    
        with c1:
            panel(
                tr("الأصول المختبرة", "Tested Assets"),
                f"{tested} / {frozen}"
            )
    
        with c2:
            panel(
                tr("عينات البيانات", "Data Samples"),
                samples if samples is not None else "N/A"
            )
    
        st.divider()
    
        st.subheader(tr(
            "تغطية الأصول في الاختبار",
            "Validation Asset Coverage"
        ))
    
        if frozen > 0:
            st.metric(
                tr("نسبة التغطية", "Coverage"),
                f"{coverage * 100:.2f}%"
            )
            st.progress(min(1.0, max(0.0, coverage)))
        else:
            st.warning(tr(
                "بيانات التغطية غير متوفرة",
                "Coverage Data Unavailable"
            ))
    
        if missing == [] and frozen > 0 and tested == frozen:
            st.success(tr(
                "جميع الأصول المحددة متوفرة",
                "All Frozen Assets Present"
            ))
        elif missing:
            st.warning(tr(
                "توجد أصول ناقصة",
                "Missing Assets Detected"
            ))
            st.write(missing)
        else:
            st.info(tr(
                "حالة الأصول غير مؤكدة",
                "Asset Status Unconfirmed"
            ))
    
        st.divider()
    
        st.subheader(tr(
            "حداثة بيانات السوق",
            "Market Data Freshness"
        ))
    
        if not market.empty:
            try:
                latest = datetime.fromtimestamp(
                    float(market["timestamp"].max()),
                    timezone.utc
                )
    
                age = (
                    datetime.now(timezone.utc) - latest
                ).total_seconds() / 60
    
                st.metric(
                    tr("عمر آخر عينة بالدقائق", "Latest Sample Age (min)"),
                    f"{age:.1f}"
                )
    
                st.caption(
                    latest.strftime("%Y-%m-%d %H:%M:%S UTC")
                )
    
                if age < 0:
                    st.warning(tr(
                        "تحقق من توقيت البيانات",
                        "Check Data Timestamp"
                    ))
                elif age > 30:
                    st.warning(tr(
                        "بيانات السوق متأخرة",
                        "Market Data Delayed"
                    ))
                else:
                    st.success(tr(
                        "آخر عينة ضمن الفترة المتوقعة",
                        "Latest Sample Within Expected Interval"
                    ))
    
            except Exception:
                st.warning(tr(
                    "تعذر تحديد وقت آخر عينة",
                    "Unable to Determine Latest Sample Time"
                ))
        else:
            st.warning(tr(
                "بيانات السوق غير متوفرة",
                "Market Data Unavailable"
            ))
    
        st.divider()
    
        st.subheader(tr(
            "جدول بيانات السوق",
            "Market Data Table"
        ))
    
        market_table(market)
    
        with st.expander(tr(
            "التقرير التقني الكامل",
            "Full Technical Report"
        )):
            st.json(report)
    
    elif page == pages[8]:
        panel(
            tr("وضع النظام", "System Mode"),
            tr("مراقبة تجريبية", "Paper monitoring")
        )

    st.divider()

    if not market.empty:
        try:
            latest = datetime.fromtimestamp(
                float(market["timestamp"].max()),
                timezone.utc
            )
            st.caption(
                tr("آخر عينة سوق: ", "Latest market sample: ")
                + latest.strftime("%Y-%m-%d %H:%M:%S UTC")
            )
        except (ValueError, OSError, OverflowError):
            pass

    st.caption(
        tr("وقت قراءة الواجهة: ", "Dashboard read time: ")
        + datetime.now(timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        )
    )


dashboard()

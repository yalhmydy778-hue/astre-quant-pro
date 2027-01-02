"""ASTRE QUANT PRO V4 - Professional UI Stage 2."""

import runpy
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent

runpy.run_path(
    str(ROOT / "astre_dashboard_v3.py"),
    run_name="__main__"
)

st.markdown("""
<style>

:root {
    --astre-bg: #050b16;
    --astre-panel: #0b192b;
    --astre-cyan: #22d3ee;
    --astre-border: #1b405c;
    --astre-text: #eaf2ff;
    --astre-muted: #94a9c2;
}

.stApp {
    background: #050b16 !important;
    color: #eaf2ff !important;
}

[data-testid="stHeader"] {
    background: #050b16 !important;
}

[data-testid="stSidebar"] {
    background: linear-gradient(
        180deg,
        #0b192b,
        #050b16
    ) !important;
    border-right: 1px solid #1b405c;
}

[data-testid="stSidebar"] * {
    color: #eaf2ff !important;
}

[data-testid="stSidebar"] [role="radiogroup"] {
    gap: 6px;
}

[data-testid="stSidebar"] [role="radiogroup"] label {
    padding: 8px 10px;
    border-radius: 8px;
    transition: background 0.2s;
}

[data-testid="stSidebar"] [role="radiogroup"] label:hover {
    background: #12304a;
}

.block-container {
    max-width: 1800px;
    padding-top: 2rem;
    padding-bottom: 2rem;
    padding-left: 1.5rem;
    padding-right: 1.5rem;
}

.astre-title {
    color: #22d3ee !important;
    font-size: clamp(22px, 3vw, 36px);
    font-weight: 800;
    letter-spacing: 2px;
    text-shadow: 0 0 18px #0891b255;
}

[data-testid="stMetric"] {
    background: linear-gradient(
        145deg,
        #102238,
        #081321
    ) !important;
    border: 1px solid #1b405c !important;
    border-radius: 14px;
    padding: 16px;
    min-height: 110px;
    box-shadow: 0 4px 18px #00000033;
    transition: border-color 0.2s;
    min-width: 0;
}

[data-testid="stMetric"]:hover {
    border-color: #22d3ee !important;
    box-shadow: 0 0 16px #22d3ee18;
}

[data-testid="stMetricLabel"] * {
    color: #94a9c2 !important;
    font-size: 13px !important;
}

[data-testid="stMetricValue"] {
    color: #22d3ee !important;
    font-size: clamp(18px, 2vw, 28px);
    font-weight: 700;
    font-variant-numeric: tabular-nums;
}

[data-testid="stMetricValue"] > div {
    white-space: normal;
    overflow-wrap: anywhere;
}

.astre-panel {
    background: linear-gradient(
        145deg,
        #102238,
        #081321
    ) !important;
    border: 1px solid #1b405c;
    border-radius: 14px;
    padding: 18px;
    margin-bottom: 12px;
    box-shadow: 0 4px 18px #00000022;
}

.astre-panel b {
    color: #94a9c2;
    font-size: 14px;
}

.astre-panel p {
    color: #22d3ee !important;
    font-size: 20px;
    font-weight: 700;
    margin-top: 10px;
    margin-bottom: 0;
}

[data-testid="stPlotlyChart"] {
    background: #0b192b;
    border: 1px solid #1b405c;
    border-radius: 16px;
    overflow: hidden;
    box-shadow: 0 4px 20px #00000033;
}

[data-testid="stDataFrame"] {
    border: 1px solid #1b405c;
    border-radius: 12px;
    overflow: hidden;
}

[data-testid="stExpander"] {
    border: 1px solid #1b405c;
    border-radius: 12px;
}

[data-testid="stAlert"] {
    border-radius: 10px;
}

[data-testid="stProgress"] [role="progressbar"] {
    border-radius: 10px;
}

.stButton button {
    background: #0c2940 !important;
    border: 1px solid #22d3ee66;
    border-radius: 10px;
    color: #eaf2ff !important;
    font-weight: 600;
    transition: background 0.2s;
}

.stButton button:hover {
    background: #123b54 !important;
    border-color: #22d3ee;
}

.stApp h2,
.stApp h3 {
    letter-spacing: 0.4px;
}

hr {
    border-color: #1b405c !important;
}

.astre-v4-status {
    background: #081827;
    border: 1px solid #1b405c;
    border-radius: 12px;
    padding: 14px;
    margin-top: 15px;
}

.astre-v4-brand {
    color: #22d3ee;
    font-weight: 800;
    font-size: 15px;
    letter-spacing: 1px;
}

.astre-v4-mode {
    color: #00dc98;
    font-size: 12px;
    margin-top: 8px;
}

.astre-v4-lock {
    color: #f4c542;
    font-size: 12px;
    margin-top: 6px;
}

@media (max-width: 1024px) {

    .block-container {
        padding-left: 0.9rem;
        padding-right: 0.9rem;
    }

    [data-testid="stMetric"] {
        padding: 12px;
        min-height: 95px;
    }

    [data-testid="stMetricValue"] {
        font-size: 21px;
    }
}

@media (max-width: 768px) {

    .block-container {
        padding: 1rem 0.7rem;
    }

    .astre-title {
        font-size: 24px;
        letter-spacing: 1px;
    }

    [data-testid="stMetric"] {
        padding: 10px;
        min-height: 85px;
    }

    [data-testid="stMetricValue"] {
        font-size: 19px;
    }

    .astre-panel {
        padding: 12px;
    }
}

</style>
""", unsafe_allow_html=True)

st.sidebar.markdown(
    '<div class="astre-v4-status">'
    '<div class="astre-v4-brand">'
    '◈ ASTRE V4.0'
    '</div>'
    '<div class="astre-v4-mode">'
    '● PAPER MONITORING'
    '</div>'
    '<div class="astre-v4-lock">'
    'LIVE TRADING DISABLED'
    '</div>'
    '</div>',
    unsafe_allow_html=True
)

st.sidebar.caption(
    "PROFESSIONAL UI | STAGE 2"
)

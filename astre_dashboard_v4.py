"""ASTRE QUANT PRO V4 - Professional UI Stage 1."""

import streamlit as st

import runpy
from pathlib import Path

runpy.run_path(
    str(Path(__file__).resolve().parent / "astre_dashboard_v3.py"),
    run_name="__main__"
)

st.markdown("""
<style>

.stApp {
    background: #050b16 !important;
}

[data-testid="stHeader"] {
    background: #050b16 !important;
}

[data-testid="stSidebar"] {
    background: #081321 !important;
    border-right: 1px solid #163650;
}

.block-container {
    max-width: 1800px;
    padding-top: 2rem;
    padding-bottom: 2rem;
}

.astre-title {
    color: #22d3ee !important;
    font-size: 32px;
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
}

[data-testid="stMetric"]:hover {
    border-color: #22d3ee !important;
}

[data-testid="stMetricLabel"] * {
    color: #94a9c2 !important;
    font-size: 13px !important;
}

[data-testid="stMetricValue"] {
    color: #22d3ee !important;
    font-size: clamp(18px, 2vw, 26px);
    font-weight: 700;
}

.astre-panel {
    background: linear-gradient(
        145deg,
        #0e2035,
        #081321
    ) !important;
    border: 1px solid #1b405c;
    border-radius: 14px;
    padding: 16px;
}

[data-testid="stPlotlyChart"] {
    border: 1px solid #1b405c;
    border-radius: 14px;
    overflow: hidden;
}

[data-testid="stDataFrame"] {
    border: 1px solid #1b405c;
    border-radius: 12px;
}

.stButton button {
    background: #0c2940 !important;
    border: 1px solid #22d3ee66;
    border-radius: 10px;
    color: #eaf2ff !important;
}

.stButton button:hover {
    border-color: #22d3ee;
}

@media (max-width: 768px) {
    .block-container {
        padding: 1rem 0.7rem;
    }

    .astre-title {
        font-size: 24px;
    }

    [data-testid="stMetric"] {
        padding: 10px;
        min-height: 90px;
    }
}

</style>
""", unsafe_allow_html=True)

st.sidebar.caption(
    "ASTRE V4 | PROFESSIONAL UI"
)

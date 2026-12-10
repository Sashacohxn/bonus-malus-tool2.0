"""Should I report this claim? -- interactive tool (Streamlit).

Run from the repository root:  streamlit run app/streamlit_app.py

The app only *calls* the validated library in src/bmtool: no model formula is
re-implemented here. Every displayed number carries a label:
[DATA] read from a documented source, [ESTIMATED] produced by our estimation,
[ASSUMPTION] a modelling choice the user can change.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bmtool import benchmarks as bm  # noqa: E402
from bmtool.config import ESTIMATES_FILE, RESULTS_FILE, glm_frequency, load_estimates, load_results, load_settings  # noqa: E402
from bmtool.inputs import MAX_DISCOUNT_RATE_PCT, MAX_FREQUENCY, MAX_HORIZON_YEARS, validate_inputs  # noqa: E402
from bmtool.model import (  # noqa: E402
    LognormalSeverity,
    ModelInputs,
    ProtectionPrice,
    prob_two_or_more_given_one,
    protection_value,
    solve_extended,
    solve_finite,
    solve_infinite,
)
from bmtool.scales import Scale, ScaleError, load_all_scales, load_scale_text  # noqa: E402

POSITIONING = (
    "For a Swiss car owner who has just caused a minor accident, our tool helps decide whether to let the insurer pay the "
    "claim or reimburse it to keep their bonus level, and whether bonus protection is worth buying, using the insurer's "
    "published bonus-malus scale, claim frequency and severity estimated by maximum likelihood on real motor insurance data, "
    "and dynamic programming. Compared with the insurer's own rule of thumb, it contributes a level-specific threshold that "
    "accounts for the probability of further claims, discounting, the ends of the scale and the driver's horizon."
)
#: Fixed colour per entity (validated colour-blind-safe order; never cycled).
COLORS = {"optimal": "#7A9DB6", "B1": "#C7A6E0", "B2": "#A8B0B5", "B3": "#F5B65B", "alt": "#D9A8B4", "muted": "#C4CCD2"}
GRID = "rgba(122,157,182,.16)"
AXIS_TEXT = "#C4CCD2"

st.set_page_config(page_title="Should I report this claim?", page_icon="🚗", layout="wide", initial_sidebar_state="auto")

# ---------------------------------------------------------------------------
# Styling: semi-transparent tints so the same CSS works in light and dark mode
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Manrope:wght@600;700;800&family=Fraunces:opsz,wght@9..144,600;9..144,800&display=swap');
      :root{--bg:#25313A;--panel:#25465C;--field:#1C2F3D;--line:#5C788C;--muted:#C4CCD2;--text:#EEF2F5;--navy:#7A9DB6;
            --cream:#7A9DB6;--plum:#5C788C;--violet:#25465C;--deep:#25313A;
            --amber:#F5B65B;--red:#FF8A8A;--shadow:0 4px 18px rgba(10,0,20,.35)}
      [data-testid="stApp"]{background:var(--bg); color:var(--text)}
      [data-testid="stHeader"]{background:transparent}
      .block-container{padding-top:2.6rem; max-width:1420px}
      h1,h2,h3,h4{color:var(--cream) !important}
      p, li, label, [data-testid="stMarkdownContainer"]{color:var(--text)}
      [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p{color:var(--muted) !important}
      section[data-testid="stSidebar"]{background:#1F2931; border-right:1px solid var(--plum)}
      section[data-testid="stSidebar"] h2{font-size:1rem; letter-spacing:.2px}
      section[data-testid="stSidebar"] h3{font-size:.68rem; text-transform:uppercase; letter-spacing:1.5px; color:var(--muted) !important; font-weight:850; margin:1.2rem 0 .3rem 0}
      /* inputs, menus, tooltips */
      [data-baseweb="input"], [data-baseweb="select"]>div, [data-baseweb="base-input"], [data-testid="stNumberInputContainer"]{background:var(--field) !important; border-color:var(--plum) !important}
      input{color:var(--text) !important}
      [data-baseweb="popover"] ul, [data-baseweb="menu"]{background:var(--field) !important}
      [data-baseweb="tooltip"] > div, [data-testid="stTooltipContent"]{background:var(--cream) !important; color:var(--deep) !important}
      [data-testid="stWidgetLabel"] p{color:var(--text)}
      /* header */
      .app-header{display:flex; align-items:center; gap:15px; margin-bottom:14px}
      .mark{width:52px; height:52px; flex:none; display:grid; place-items:center; background:var(--violet); border:1px solid var(--plum); border-radius:16px; padding:7px}
      .app-header.big{gap:22px; margin:10px 0 26px}
      .app-header.big .mark{width:86px; height:86px; border-radius:24px; padding:12px}
      .app-header.big .headline{font-size:44px; letter-spacing:-1.6px}
      .app-header.big .desc{font-size:17px}
      .app-header.big .eyebrow{font-size:12px}
      .eyebrow{font-size:11px; font-weight:800; letter-spacing:2.2px; color:var(--cream); text-transform:uppercase; opacity:.9}
      .headline{font-weight:810; font-size:28px; letter-spacing:-1.1px; line-height:1.15; margin:5px 0 4px; color:#FFFFFF}
      .desc{color:var(--muted); font-size:13px}
      .top-pill{margin-left:auto; background:var(--violet); color:var(--cream); padding:8px 13px; border:1px solid var(--plum); border-radius:30px; font-size:11px; font-weight:750; white-space:nowrap}
      .positioning{font-size:12px; color:var(--muted); background:var(--violet); border:1px solid var(--plum); border-left:3px solid var(--cream); border-radius:13px; padding:10px 14px; margin:0 0 14px 0}
      /* cards */
      .panel{background:var(--panel); border:1px solid var(--plum); border-radius:19px; box-shadow:var(--shadow); padding:20px 22px; margin-bottom:16px}
      .hero{background:var(--panel); padding:25px}
      .hero-top{display:flex; justify-content:space-between; gap:12px; flex-wrap:wrap; align-items:center}
      .hero h2{margin:6px 0 5px; font-size:22px; letter-spacing:-.6px; padding:0}
      .hero p{color:var(--muted); font-size:12px; margin:0}
      .badge{color:var(--deep); font-size:11px; background:var(--cream); border-radius:20px; padding:7px 10px; font-weight:800}
      .section-head{margin:4px 0 12px 0}
      .section-head h3{font-size:17px; margin:4px 0 3px; letter-spacing:-.2px; padding:0}
      .section-head .subtitle{font-size:12px; color:var(--muted)}
      [data-testid="stPlotlyChart"]{background:var(--panel); border:1px solid var(--plum); border-radius:19px; padding:12px 12px 6px 12px; box-shadow:var(--shadow)}
      [data-testid="stDataFrame"]{border:1px solid var(--plum); border-radius:13px; overflow:hidden}
      [data-testid="stExpander"]{background:var(--panel); border:1px solid var(--plum) !important; border-radius:15px; box-shadow:var(--shadow)}
      [data-testid="stExpander"] summary, [data-testid="stExpander"] summary p{color:var(--cream)}
      [data-baseweb="tab-list"]{gap:6px; border-bottom:1px solid var(--plum)}
      [data-baseweb="tab"]{background:var(--field); border:1px solid var(--plum); border-bottom:none; border-radius:12px 12px 0 0; padding:6px 14px !important}
      [data-baseweb="tab"] p{color:var(--muted)}
      [data-baseweb="tab"][aria-selected="true"]{background:var(--violet)}
      [data-baseweb="tab"][aria-selected="true"] p{color:var(--cream); font-weight:700}
      [data-baseweb="select"]>div, [data-baseweb="select"] *{background-color:#0A1522 !important}
      [data-baseweb="tab-highlight"]{background:var(--cream)}
      [data-testid="stAlert"]{border-radius:13px}
      /* buttons */
      .stButton button[kind="primary"], .stButton button[data-testid="stBaseButton-primary"]{background:var(--cream) !important; color:var(--deep) !important; border:none !important}
      .stButton button[kind="primary"]:hover, .stButton button[data-testid="stBaseButton-primary"]:hover{background:#95B3C9 !important}
      /* big verdict, shown above the tabs */
      .big-verdict{display:flex; align-items:center; gap:22px; border-radius:22px; padding:22px 26px; margin:4px 0 18px 0; box-shadow:var(--shadow); border:1px solid}
      .big-verdict.pay{background:var(--cream); border-color:var(--cream); color:var(--deep)}
      .big-verdict.pay .answer, .big-verdict.pay .reason, .big-verdict.pay .small-cap{color:var(--deep)}
      .big-verdict.report{background:#3A2A10; border-color:var(--amber); color:var(--text)}
      .big-verdict.report .answer{color:var(--amber)}
      .big-verdict .icon{flex:none; width:74px; height:74px; border-radius:50%; display:grid; place-items:center; font-size:38px; background:rgba(255,255,255,.55)}
      .big-verdict .small-cap{font-size:12px; font-weight:850; letter-spacing:2.2px; text-transform:uppercase; opacity:.8}
      .big-verdict .answer{font-size:44px; font-weight:900; letter-spacing:-1.5px; line-height:1.02; margin:2px 0 6px 0}
      .big-verdict .reason{font-size:15px; font-weight:600}
      .big-verdict .save{margin-left:auto; text-align:right; flex:none; background:var(--deep); color:var(--cream); border-radius:16px; padding:12px 18px}
      .big-verdict .save .v{font-size:30px; font-weight:900; letter-spacing:-.8px; font-variant-numeric:tabular-nums; color:var(--cream)}
      .big-verdict .save .l{font-size:11px; font-weight:800; letter-spacing:1px; text-transform:uppercase; color:var(--muted)}
      @media (max-width:760px){.big-verdict{flex-wrap:wrap; padding:18px} .big-verdict .answer{font-size:30px}
        .big-verdict .icon{width:54px; height:54px; font-size:28px} .big-verdict .save{margin-left:0; text-align:left; width:100%}}
      /* onboarding page */
      .intro-hero{background:var(--violet) !important}
      .intro-hero h2{font-size:26px}
      .intro-lead{font-size:15px !important; color:var(--text) !important; max-width:820px; margin-top:6px !important}
      .intro-steps{display:flex; flex-wrap:wrap; gap:10px; margin:18px 0 8px 0}
      .intro-steps div{display:flex; align-items:center; gap:8px; background:var(--deep); border:1px solid var(--plum); border-radius:30px; padding:7px 14px 7px 8px; font-size:13px; font-weight:700; color:var(--text)}
      .intro-steps span{width:24px; height:24px; border-radius:50%; background:var(--cream); color:var(--deep); display:grid; place-items:center; font-weight:900; font-size:12px}
      .intro-note{font-size:12px !important; margin-top:10px !important}
      [class*="st-key-step_"]{background:var(--panel) !important; border:1px solid var(--plum) !important; border-radius:19px !important;
                              box-shadow:var(--shadow); padding:18px 20px !important; height:100%}
      [data-testid="stLayoutWrapper"]:has(> [class*="st-key-step_"]):not(:last-child) > [class*="st-key-step_"]{height:auto}
      [data-testid="stHorizontalBlock"]:has([class*="st-key-step_"]){align-items:stretch !important}
      [data-testid="stHorizontalBlock"]:has([class*="st-key-step_"]) > [data-testid="stColumn"] > [data-testid="stVerticalBlock"]{height:100%}
      [data-testid="stLayoutWrapper"]:has(> [class*="st-key-step_"]):last-child{flex:1 1 auto !important}
      .step-num{display:inline-grid; place-items:center; width:30px; height:30px; border-radius:50%; background:var(--cream); color:var(--deep); font-weight:900; margin-bottom:4px}
      .step-title{font-size:18px; font-weight:800; letter-spacing:-.3px; margin-bottom:4px; color:#FFFFFF}
      .step-title .opt{font-size:10px; font-weight:800; letter-spacing:1px; text-transform:uppercase; color:var(--muted); border:1px solid var(--plum); border-radius:20px; padding:2px 8px; margin-left:6px; vertical-align:middle}
      .st-key-go_results button{background:var(--cream) !important; color:var(--deep) !important; border:none !important;
                               font-size:20px !important; font-weight:900 !important; padding:16px 0 !important; border-radius:16px !important;
                               box-shadow:var(--shadow); margin-top:8px}
      .st-key-go_results button:hover{background:#95B3C9 !important}
      .st-key-go_results button p{font-size:20px !important; font-weight:900 !important; color:var(--deep) !important}
      .st-key-back_intro button{background:var(--violet) !important; color:var(--cream) !important; border:1px solid var(--plum) !important; font-weight:800 !important}
      .st-key-back_intro button p{color:var(--cream) !important}
      .st-key-back_intro button:hover{background:var(--plum) !important}
      /* tags */
      .tag{font-size:.6rem; font-weight:800; letter-spacing:.04em; padding:1px 6px; border-radius:999px; margin-left:5px; white-space:nowrap; vertical-align:middle}
      .tag-DATA{background:var(--deep); color:#B2CBDC; border:1px solid var(--plum)}
      .tag-ESTIMATED{background:var(--cream); color:var(--deep); border:1px solid var(--cream)}
      .tag-ASSUMPTION{background:transparent; color:var(--muted); border:1px solid var(--plum)}
      /* metric tiles */
      .kpis{display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:11px; margin:.2rem 0 1rem 0}
      .hero .kpis{margin-top:22px; grid-template-columns:repeat(4,minmax(0,1fr))}
      @media (max-width:1100px){.hero .kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}
      @media (max-width:560px){.hero .kpis{grid-template-columns:1fr}}
      .kpi{background:var(--deep); border:1px solid var(--plum); border-radius:13px; padding:14px; min-width:0}
      .kpi .k-label{color:var(--muted); font-size:11px}
      .kpi .k-value{font-size:23px; font-weight:800; letter-spacing:-.7px; margin-top:5px; font-variant-numeric:tabular-nums; color:#FFFFFF}
      .kpi .k-sub{display:block; color:var(--muted); margin-top:5px; font-size:10.5px}
      .kpi.accent{background:var(--cream); border-color:var(--cream)}
      .kpi.accent .k-value, .kpi.accent .k-label, .kpi.accent .k-sub{color:var(--deep)}
      /* decision banner */
      .decision{margin-top:16px; background:var(--deep); border:1px solid var(--cream); border-radius:12px; padding:14px 16px; font-size:14px; line-height:1.5; color:var(--text)}
      .decision.warn{border-color:var(--amber)}
      .decision .verdict-word{color:var(--cream); font-weight:850; letter-spacing:.5px}
      .decision.warn .verdict-word{color:var(--amber)}
      .chips{margin-top:12px; display:flex; flex-wrap:wrap; gap:6px}
      .chip{font-size:10.5px; color:var(--text); border-radius:20px; border:1px solid var(--plum); padding:3px 9px; background:var(--deep)}
      /* gauge */
      .gauge-wrap{margin:1.2rem 0 .2rem 0; color:#FFFFFF}
      .gauge{position:relative; height:14px; border-radius:999px; display:flex; background:var(--deep)}
      .gauge .z1{background:rgba(122,157,182,.35); border-radius:999px 0 0 999px}
      .gauge .z2{background:var(--plum); flex:1; border-radius:0 999px 999px 0}
      .gauge .mk{position:absolute; top:-7px; width:4px; height:28px; border-radius:2px; transform:translateX(-2px)}
      .gauge-lbl{position:relative; height:1.25rem; font-size:.74rem; margin-top:4px}
      .gauge-lbl span{position:absolute; white-space:nowrap; font-weight:650}
      .gauge-top{position:relative; height:1.3rem; font-size:.8rem; margin-bottom:3px}
      .gauge-top span{position:absolute; white-space:nowrap; font-weight:750}
      .zones{display:flex; justify-content:space-between; font-size:.72rem; color:var(--muted); margin-top:2px}
      /* misc */
      .callout{border-radius:12px; padding:12px 14px; background:var(--deep); border:1px solid var(--plum); color:var(--text); font-size:.86rem; margin:.3rem 0 .9rem 0}
      .check{display:flex; gap:10px; align-items:flex-start; padding:11px 13px; border-radius:13px; background:var(--deep); border:1px solid var(--plum); margin-bottom:8px}
      .check .ic{font-size:1.05rem}
      .check .t{font-weight:700; color:#FFFFFF}
      .check .d{font-size:.82rem; color:var(--muted)}
      .footer{margin-top:22px; color:var(--muted); font-size:11px; border-top:1px solid var(--plum); padding-top:12px}
      .footer strong{color:var(--cream)}
      @media (max-width:760px){
        .headline{font-size:22px} .top-pill{display:none} .hero{padding:17px} .kpi .k-value{font-size:19px}
        .block-container{padding-top:3.2rem}
      }
      /* ===== "Aurora" layer: light from the top-left, drifting glows, film grain, glass cards ===== */
      :root{--panel:rgba(26,47,62,.55);--field:rgba(12,22,30,.6);--glass-line:rgba(162,206,238,.18)}
      [data-testid="stApp"]{background:#0A1217 !important; overflow-x:hidden}
      [data-testid="stApp"]::before{content:""; position:fixed; inset:0; will-change:auto; z-index:0; pointer-events:none;
        background:
          radial-gradient(40% 36% at 6% 2%, rgba(255,244,190,.62) 0%, rgba(161,216,255,.0) 70%),
          radial-gradient(60% 55% at 0% 0%, rgba(110,168,210,.55) 0%, rgba(122,157,182,0) 72%),
          radial-gradient(40% 42% at 92% 20%, rgba(47,146,217,.34) 0%, rgba(48,140,206,0) 70%),
          radial-gradient(50% 50% at 70% 100%, rgba(104,140,166,.42) 0%, rgba(92,120,140,0) 70%),
          radial-gradient(34% 34% at 35% 65%, rgba(255,140,105,.18) 0%, rgba(255,140,105,0) 70%),
          conic-gradient(from 210deg at 10% 0%, rgba(210,236,255,.13), rgba(210,236,255,0) 14%, rgba(210,236,255,.09) 22%, rgba(210,236,255,0) 40%);
        }
      [data-testid="stApp"]::after{content:""; position:fixed; inset:0; z-index:0; pointer-events:none; opacity:.10;
        background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}
      @keyframes aurora{0%{transform:translate3d(0,0,0) rotate(0deg) scale(1)} 50%{transform:translate3d(3%,2%,0) rotate(4deg) scale(1.06)} 100%{transform:translate3d(-2%,4%,0) rotate(-3deg) scale(1.03)}}
      @media (prefers-reduced-motion: reduce){[data-testid="stApp"]::before{animation:none}}
      /* ===== readability pass: no tiny text ===== */
      .kpi{padding:18px 18px 20px}
      .kpi .k-value, .big-verdict .save .v, .big-verdict .answer{font-family:'Manrope', 'Segoe UI', sans-serif !important; font-weight:800 !important; font-variant-numeric:proportional-nums lining-nums !important; letter-spacing:-1.2px !important}
      .kpi{display:flex; flex-direction:column}
      .kpi .k-label{font-size:14.5px; line-height:1.35; white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
      .kpi .k-label .tag{display:none}
      .kpi .k-value{margin-top:auto !important; padding-top:8px}
      .kpi .k-value{font-size:clamp(22px,2.2vw,29px); margin-top:8px; white-space:nowrap}
      .kpi .k-sub{display:none}
      .tag{font-size:.68rem}
      .desc, .section-head .subtitle, .hero p, .positioning{font-size:15px}
      .section-head h3{font-size:22px}
      .eyebrow{font-size:12.5px}
      .callout{font-size:1rem}
      .check .d{font-size:.95rem}
      .footer{font-size:13px}
      .big-verdict .save .l{font-size:13px}
      [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p{font-size:15px !important; line-height:1.5}
      [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li{font-size:16px}
      [data-testid="stWidgetLabel"] p{font-size:15px !important}
      [data-testid="stAppViewContainer"], [data-testid="stMain"]{position:relative; z-index:1; background:transparent}
      section[data-testid="stSidebar"]{z-index:999991; background:rgba(11,18,23,.82) !important; border-right:1px solid var(--glass-line)}
      section[data-testid="stSidebar"] > div, [data-testid="stSidebarContent"]{height:100vh; max-height:100vh; overflow-y:auto !important}
      /* light beams sweeping across from the left */
      [data-testid="stMain"]::before{content:""; position:fixed; top:-30%; left:-30%; width:70vw; height:160vh; z-index:-1; pointer-events:none;
        background:linear-gradient(105deg, rgba(205,234,255,.0) 30%, rgba(205,234,255,.13) 45%, rgba(205,234,255,0) 55%, rgba(205,234,255,.08) 62%, rgba(205,234,255,0) 70%);
        transform:rotate(-8deg)}
      @keyframes beam{from{opacity:.55; transform:rotate(-10deg) translateX(-3%)} to{opacity:1; transform:rotate(-5deg) translateX(4%)}}
      /* glass cards */
      .panel, [class*="st-key-step_"], [data-testid="stPlotlyChart"], [data-testid="stExpander"], .intro-hero{
        background:linear-gradient(140deg, rgba(53,83,105,.72), rgba(16,29,38,.80)) !important; 
        border:1px solid var(--glass-line) !important; box-shadow:0 20px 50px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.08) !important}
      .intro-hero{background:linear-gradient(120deg, rgba(122,157,182,.30), rgba(37,70,92,.45) 45%, rgba(18,32,42,.55)) !important}
      .kpi, .check, .chip, .callout, .decision{background:rgba(9,16,21,.45) !important; border-color:var(--glass-line) !important}
      .kpi.accent{background:linear-gradient(135deg,#9DC5E2,#7A9DB6) !important}
      [data-baseweb="input"], [data-baseweb="select"]>div, [data-baseweb="base-input"], [data-testid="stNumberInputContainer"]{background:rgba(7,13,17,.55) !important; border-color:var(--glass-line) !important}
      /* headline in light */
      .headline{background:linear-gradient(95deg,#FFF6CF 0%,#B2D5EE 35%,#7A9DB6 70%,#C7A6E0 100%); -webkit-background-clip:text; background-clip:text; color:transparent !important;
        filter:drop-shadow(0 4px 24px rgba(172,216,248,.25))}
      .mark{background:radial-gradient(circle at 30% 25%, #6890AC, #25465C 70%) !important; box-shadow:0 0 0 1px rgba(255,255,255,.12), 0 10px 40px rgba(122,157,182,.35)}
      .step-num, .intro-steps span{background:radial-gradient(circle at 30% 30%, #C3E1F7, #7A9DB6 70%) !important; box-shadow:0 0 18px rgba(141,195,234,.45)}
      /* verdict with a glowing, slowly rotating rim */
      .big-verdict{position:relative; isolation:isolate}
      .big-verdict.pay{background:linear-gradient(120deg,#BCDEF6 0%,#8CB5D2 45%,#7A9DB6 100%) !important; border:none !important;
        box-shadow:0 0 0 1px rgba(255,255,255,.25), 0 25px 80px rgba(122,157,182,.35) !important}
      .big-verdict::before{content:""; position:absolute; inset:-2px; z-index:-1; border-radius:24px;
        background:conic-gradient(from var(--a,0deg), #FFF6CF, #7A9DB6, #C7A6E0, #5C788C, #FFF6CF); filter:blur(10px); opacity:.55}
      @property --a{syntax:'<angle>'; inherits:false; initial-value:0deg}
      @keyframes rim{to{--a:360deg}}
      .big-verdict.report{background:linear-gradient(120deg,#4A3814,#2E2410) !important}
      /* button: shimmer */
      .st-key-go_results button{background:linear-gradient(100deg,#7A9DB6 0%,#B2D5EE 45%,#7A9DB6 55%,#7A97AC 100%) !important; background-size:220% 100% !important;
         box-shadow:0 12px 40px rgba(122,157,182,.4) !important}
      @keyframes shimmer{0%,100%{background-position:0% 0} 50%{background-position:100% 0}}
      @media (prefers-reduced-motion: reduce){.st-key-go_results button, .big-verdict::before, [data-testid="stMain"]::before{animation:none}}
      /* ================= "ALPINE NIGHT" — glacier ice, Swiss red, gold, contour lines ================= */
      :root{--ice:#CFEAF7; --glacier:#7CC4E4; --swiss:#E4313F; --gold:#F2C46B; --night:#070D16}
      [data-testid="stApp"]{background:radial-gradient(120% 90% at 50% -10%, #16304A 0%, #0B1726 45%, #070D16 100%) !important}
      /* topographic contour lines, like a Swiss national map, drifting very slowly */
      [data-testid="stApp"]::before{opacity:.55 !important; background:
          radial-gradient(45% 35% at 12% 0%, rgba(124,196,228,.28), transparent 70%),
          radial-gradient(35% 30% at 95% 10%, rgba(228,49,63,.14), transparent 70%),
          radial-gradient(50% 40% at 60% 110%, rgba(242,196,107,.10), transparent 70%),
          url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='600' height='600'%3E%3Cg fill='none' stroke='%237CC4E4' stroke-opacity='.10' stroke-width='1'%3E%3Cpath d='M-50 420 C 80 330 180 360 300 300 S 520 190 650 230'/%3E%3Cpath d='M-50 450 C 90 360 190 395 300 335 S 530 225 650 265'/%3E%3Cpath d='M-50 480 C 100 390 200 430 300 370 S 540 260 650 300'/%3E%3Cpath d='M-50 510 C 110 420 210 465 300 405 S 550 295 650 335'/%3E%3Cpath d='M-50 120 C 60 80 160 140 280 100 S 500 20 650 60'/%3E%3Cpath d='M-50 150 C 70 110 170 172 280 132 S 505 52 650 92'/%3E%3Cpath d='M-50 180 C 80 140 180 205 280 165 S 510 85 650 125'/%3E%3Cellipse cx='430' cy='470' rx='60' ry='30'/%3E%3Cellipse cx='430' cy='470' rx='100' ry='52'/%3E%3Cellipse cx='430' cy='470' rx='140' ry='75'/%3E%3C/g%3E%3C/svg%3E") !important;
        background-size:auto, auto, auto, 600px 600px !important; animation:drift 120s linear infinite !important}
      @keyframes drift{to{background-position:0 0, 0 0, 0 0, 600px 300px}}
      [data-testid="stMain"]::before{display:none}
      /* headline: editorial serif in glacier light */
      .headline, .intro-hero h2, .section-head h3, .big-verdict .answer{font-family:'Fraunces', Georgia, serif !important; letter-spacing:-.5px !important}
      .headline{background:linear-gradient(100deg,#FFFFFF 0%,var(--ice) 40%,var(--glacier) 100%) !important; -webkit-background-clip:text !important; background-clip:text !important;
        filter:drop-shadow(0 6px 30px rgba(124,196,228,.35)) !important}
      .eyebrow{color:var(--glacier) !important}
      .eyebrow::before{content:"+"; display:inline-grid; place-items:center; width:16px; height:16px; margin-right:8px; border-radius:3px;
        background:var(--swiss); color:#fff; font-weight:900; font-size:14px; line-height:1; vertical-align:-2px}
      h1,h2,h3,h4{color:var(--ice) !important}
      .mark{background:linear-gradient(145deg,#1C3B58,#0B1726) !important; border:1px solid rgba(124,196,228,.35);
        box-shadow:0 0 0 4px rgba(124,196,228,.06), 0 14px 40px rgba(0,0,0,.5) !important}
      /* glass cards with a fine ice edge */
      .panel, [class*="st-key-step_"], [data-testid="stPlotlyChart"], [data-testid="stExpander"], .intro-hero{
        background:linear-gradient(160deg, rgba(28,52,78,.62), rgba(8,15,25,.82)) !important; border:1px solid rgba(124,196,228,.16) !important;
        backdrop-filter:blur(14px); box-shadow:0 24px 60px rgba(0,0,0,.45), inset 0 1px 0 rgba(207,234,247,.10) !important}
      .kpi, .check, .chip, .callout, .decision{background:rgba(5,10,18,.55) !important; border-color:rgba(124,196,228,.14) !important}
      .kpi{transition:transform .25s ease, border-color .25s ease}
      .kpi:hover{transform:translateY(-3px); border-color:rgba(124,196,228,.45) !important}
      .kpi.accent{background:linear-gradient(150deg,#2B6F93,#164661) !important; border-color:rgba(124,196,228,.55) !important}
      .kpi.accent .k-value, .kpi.accent .k-label{color:#FFFFFF !important}
      /* the verdict: a glacier slab with a Swiss-red hairline */
      .big-verdict.pay{background:linear-gradient(115deg,#2E7EA6 0%,#1B577A 50%,#0F334B 100%) !important;
        box-shadow:0 0 0 1px rgba(207,234,247,.25), 0 30px 90px rgba(46,126,166,.35) !important}
      .big-verdict.pay, .big-verdict.pay .answer, .big-verdict.pay .reason, .big-verdict.pay .small-cap{color:#FFFFFF !important}
      .big-verdict::after{content:""; position:absolute; left:26px; right:26px; top:0; height:3px; border-radius:0 0 3px 3px;
        background:linear-gradient(90deg, transparent, var(--swiss) 20%, var(--swiss) 80%, transparent)}
      .big-verdict::before{background:conic-gradient(from var(--a,0deg), var(--glacier), transparent 25%, var(--swiss), transparent 60%, var(--gold), var(--glacier)) !important;
        opacity:.45 !important; animation:rim 14s linear infinite}
      .big-verdict .save{background:rgba(5,10,18,.55) !important; border:1px solid rgba(242,196,107,.35) !important}
      .big-verdict .save .v{color:var(--gold) !important; text-shadow:0 0 24px rgba(242,196,107,.35)}
      .decision{border-left:3px solid var(--glacier) !important}
      .decision .verdict-word{color:var(--glacier) !important}
      /* primary button: ice shimmer */
      .st-key-go_results button{background:linear-gradient(100deg,#7CC4E4 0%,#E6F6FD 45%,#7CC4E4 55%,#4FA3CB 100%) !important; background-size:220% 100% !important;
        animation:shimmer 6s ease-in-out infinite; box-shadow:0 14px 44px rgba(124,196,228,.35) !important}
      .st-key-go_results button p{color:#07202F !important}
      /* tabs: underline in Swiss red */
      [data-baseweb="select"]>div, [data-baseweb="select"] *{background-color:#0A1522 !important}
      [data-baseweb="tab-highlight"]{background:var(--swiss) !important; height:3px !important}
      [data-baseweb="tab"] p{font-size:15px !important; font-weight:700 !important}
      section[data-testid="stSidebar"]{background:linear-gradient(180deg, rgba(10,20,32,.92), rgba(5,10,18,.95)) !important; border-right:1px solid rgba(124,196,228,.14) !important}
    </style>
    """,
    unsafe_allow_html=True,
)


def section(eyebrow: str, title: str, subtitle: str = "") -> None:
    """Numbered section header in the demo style ("02 / Optimization")."""
    st.markdown(
        f"<div class='section-head'><div class='eyebrow'>{eyebrow}</div><h3>{title}</h3>"
        + (f"<div class='subtitle'>{subtitle}</div>" if subtitle else "") + "</div>",
        unsafe_allow_html=True,
    )


def tag(kind: str) -> str:
    """HTML badge for a number's label (DATA / ESTIMATED / ASSUMPTION)."""
    return f'<span class="tag tag-{kind}">{kind}</span>'


def chf(x: float, nd: int = 0) -> str:
    """Format CHF with Swiss thousands separators."""
    return f"CHF {x:,.{nd}f}".replace(",", "'")


def kpi(label: str, value: str, kind: str, sub: str = "", accent: bool = False) -> str:
    """One metric card (HTML)."""
    return (
        f"<div class='kpi{' accent' if accent else ''}'><div class='k-label'>{label}{tag(kind)}</div>"
        f"<div class='k-value'>{value}</div><div class='k-sub'>{sub}</div></div>"
    )


def kpis(cards: list[str]) -> None:
    """Responsive grid of metric cards."""
    st.markdown("<div class='kpis'>" + "".join(cards) + "</div>", unsafe_allow_html=True)


def style_fig(fig: go.Figure, title: str, xtitle: str, ytitle: str, height: int = 360) -> go.Figure:
    """Shared Plotly layout: thin marks, recessive grid, legend below, one y-axis."""
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(size=15, color="#7A9DB6")),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=AXIS_TEXT, size=12),
        xaxis_title=xtitle,
        yaxis_title=ytitle,
        height=height,
        margin=dict(l=60, r=8, t=48, b=8),
        legend=dict(orientation="h", y=-0.22, x=0),
        hoverlabel=dict(font_size=12),
        separators=".'",
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=GRID, automargin=True, title_standoff=8)
    fig.update_yaxes(gridcolor=GRID, griddash="dot", zeroline=False, tickformat=",.0f", automargin=True, title_standoff=10)
    return fig


def show(fig: go.Figure) -> None:
    """Render a Plotly figure with the Streamlit theme (follows light/dark)."""
    st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})


# ---------------------------------------------------------------------------
# Cached loading and computations
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def _estimates() -> dict | None:
    return load_estimates() if ESTIMATES_FILE.exists() else None


@st.cache_data(show_spinner=False)
def _results() -> dict | None:
    return load_results() if RESULTS_FILE.exists() else None


@st.cache_resource(show_spinner=False)
def _scales() -> dict[str, Scale]:
    return load_all_scales()


def _scale_from_key(key: str, custom_text: str | None) -> Scale:
    if key == "__custom__":
        return load_scale_text(custom_text or "")
    return _scales()[key]


@st.cache_data(show_spinner=False, max_entries=256)
def dp_cached(key: str, custom_text: str | None, B: float, lam: float, mu: float, sigma: float, r: float, n: int):
    sc = _scale_from_key(key, custom_text)
    res = solve_finite(sc, ModelInputs(B, lam, LognormalSeverity(mu, sigma), r), n)
    return res.V, res.thresholds, res.up_idx, res.down_idx, res.beta


@st.cache_data(show_spinner=False, max_entries=64)
def inf_cached(key: str, custom_text: str | None, B: float, lam: float, mu: float, sigma: float, r: float):
    if r < 0.005:  # value iteration needs beta < 1 and gets slow as r -> 0
        return None
    sc = _scale_from_key(key, custom_text)
    res = solve_infinite(sc, ModelInputs(B, lam, LognormalSeverity(mu, sigma), r))
    return res.thresholds if res.converged else None


@st.cache_data(show_spinner=False, max_entries=64)
def ext_cached(key: str, custom_text: str | None, B: float, lam: float, mu: float, sigma: float, r: float, n: int, n_sub: int):
    sc = _scale_from_key(key, custom_text)
    return solve_extended(sc, ModelInputs(B, lam, LognormalSeverity(mu, sigma), r), n, n_sub=n_sub).thr_by_k


@st.cache_data(show_spinner=False, max_entries=64)
def protection_cached(key: str, custom_text: str | None, B: float, lam: float, mu: float, sigma: float, r: float, n: int, price: float, price_pct: float):
    sc = _scale_from_key(key, custom_text)
    pv = protection_value(sc, ModelInputs(B, lam, LognormalSeverity(mu, sigma), r), n, ProtectionPrice(price, price_pct))
    return pv.gross_value, pv.equivalent_annual, pv.price_pv, pv.net_value, pv.annuity_factor


def decision_for(key, custom_text, sc: Scale, level: int, B, lam, mu, sigma, r, H, claim, extended=False, month=1, k_before=0, n_sub=12):
    """Threshold, option costs and recommendation for one scenario."""
    V, thr, up_idx, down_idx, beta = dp_cached(key, custom_text, B, lam, mu, sigma, r, H)
    out = {"threshold_baseline": float(thr[H, level - 1])}
    if extended:
        tk = ext_cached(key, custom_text, B, lam, mu, sigma, r, H, n_sub)
        x = float(tk[H, month - 1, level - 1, min(k_before, tk.shape[3] - 1)])
        out.update(threshold=x, cost_report=None, cost_reimburse=None)
    else:
        x = float(thr[H, level - 1])
        out.update(
            threshold=x,
            cost_report=float(beta * V[H][up_idx[level - 1]]),
            cost_reimburse=float(claim + beta * V[H][down_idx[level - 1]]),
        )
    out["recommendation"] = "reimburse" if claim < x else "report"
    out["saving"] = abs(x - claim)  # cost(report) - cost(reimburse) = x* - X
    out["b1"] = bm.surcharge_threshold(sc, B, level)
    out["b2"] = float(bm.myopic_thresholds(sc, B)[level - 1])
    return out


def claim_scale(claim: float, x_star: float, b1: float | None = None) -> str:
    """Where does the claim fall? Two labelled zones split at the threshold, a marker for the claim and the insurer's rule."""
    top = max(claim, x_star, b1 or 0.0, 1.0) * 1.45
    rule_col = COLORS["B1"]
    p_b = max(1.0, min(99.0, 100.0 * b1 / top)) if b1 is not None else None
    p_t = max(6.0, min(94.0, 100.0 * x_star / top))
    p_c = max(1.0, min(99.0, 100.0 * claim / top))
    below = claim < x_star
    shift = "0%" if p_c < 15 else ("-100%" if p_c > 85 else "-50%")
    return f"""
    <div style='margin:22px 0 6px'>
      <div style='font-size:.8rem;letter-spacing:.12em;text-transform:uppercase;color:#C4CCD2;margin-bottom:46px'>Where does your claim fall?</div>
      <div style='position:relative;height:44px'>
        <div style='position:absolute;left:0;width:{p_t:.1f}%;top:0;bottom:0;background:rgba(122,157,182,.35);border-radius:10px 0 0 10px;
                    display:flex;align-items:center;padding-left:12px;font-weight:700;color:#DBE7EF;font-size:.9rem;white-space:nowrap;overflow:hidden'>
          Pay it back yourself</div>
        <div style='position:absolute;left:{p_t:.1f}%;right:0;top:0;bottom:0;background:rgba(245,182,91,.30);border-radius:0 10px 10px 0;
                    display:flex;align-items:center;justify-content:flex-end;padding-right:12px;font-weight:700;color:#FBE3BC;font-size:.9rem;white-space:nowrap;overflow:hidden'>
          Let the insurer pay</div>
        <div style='position:absolute;left:{p_t:.1f}%;top:-8px;bottom:-8px;width:3px;margin-left:-1.5px;background:#EEF2F5;border-radius:2px'></div>
        {"" if p_b is None else f"<div style='position:absolute;left:{p_b:.1f}%;top:-6px;bottom:-30px;width:0;margin-left:-1px;border-left:3px dashed {rule_col}'></div>"}
        <div style='position:absolute;left:{p_c:.1f}%;top:-42px;transform:translateX({shift});white-space:nowrap;font-weight:800;color:#EEF2F5;font-size:.95rem'>
          your claim {chf(claim)}</div>
        <div style='position:absolute;left:{p_c:.1f}%;top:-18px;transform:translateX(-50%);color:#EEF2F5;font-size:.8rem;line-height:1'>▼</div>
        <div style='position:absolute;left:{p_c:.1f}%;top:50%;width:18px;height:18px;margin:-9px 0 0 -9px;border-radius:50%;
                    background:{'#7A9DB6' if below else '#F5B65B'};border:3px solid #EEF2F5'></div>
      </div>
      <div style='position:relative;height:22px;margin-top:6px'>
        <div style='position:absolute;left:{p_t:.1f}%;transform:translateX(-50%);white-space:nowrap;color:#C4CCD2;font-size:.85rem'>
          threshold <b style='color:#EEF2F5'>{chf(x_star)}</b></div>
      </div>
      {"" if p_b is None else f"""<div style='position:relative;height:24px;margin-top:2px'>
        <div style='position:absolute;left:{p_b:.1f}%;transform:translateX(-50%);white-space:nowrap;color:{rule_col};font-size:.85rem;font-weight:700'>
          ▲ insurer's rule of thumb {chf(b1)}</div>
      </div>"""}
      <div style='color:#C4CCD2;font-size:.85rem;margin-top:4px'>Any claim below the threshold is cheaper to pay back yourself; any claim above it is cheaper to leave to the insurer.</div>
    </div>"""


def gauge(claim: float, x_star: float, b1: float, rule_label: str = "insurer rule", rule_tag: str = "DATA") -> str:
    """Horizontal bar: reimburse zone (0..x*) and report zone, with markers."""
    top = max(claim, x_star, b1, 1.0) * 1.3
    pos = lambda v: max(0.0, min(100.0, 100.0 * v / top))  # noqa: E731
    p_claim, p_opt, p_b1 = pos(claim), pos(x_star), pos(b1)

    def anchor(p: float) -> str:
        """Keep labels inside the bar: left-, centre- or right-aligned on the marker."""
        shift = "0%" if p < 30 else ("-100%" if p > 70 else "-50%")
        return f"left:{p:.1f}%; transform:translateX({shift})"

    return f"""
    <div class='gauge-wrap'>
      <div class='gauge-top'><span style='{anchor(p_claim)}'>Your claim · {chf(claim)}{tag("ASSUMPTION")}</span></div>
      <div class='gauge'>
        <div class='z1' style='width:{p_opt:.1f}%'></div><div class='z2'></div>
        <div class='mk' style='left:{p_claim:.1f}%; background:currentColor'></div>
        <div class='mk' style='left:{p_opt:.1f}%; background:{COLORS["optimal"]}; height:16px; top:0'></div>
        <div class='mk' style='left:{p_b1:.1f}%; background:{COLORS["B1"]}; height:16px; top:0; width:3px'></div>
      </div>
      <div class='gauge-lbl'><span style='{anchor(p_opt)}; color:{COLORS["optimal"]}'>▲ threshold = cost if the insurer pays {chf(x_star)}{tag("ESTIMATED")}</span></div>
      <div class='gauge-lbl'><span style='{anchor(p_b1)}; color:{COLORS["B1"]}'>▲ {rule_label} {chf(b1)}{tag(rule_tag)}</span></div>
      <div class='zones'><span>◀ reimburse (keep your bonus)</span><span>report (let the insurer pay) ▶</span></div>
    </div>"""


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
settings = load_settings()
EST = _estimates()
RES = _results()
D = settings["defaults"]
HECTOR = settings["hector"]

LOGO_SVG = '<svg viewBox="0 0 48 48" width="100%" height="100%" aria-label="logo"><path d="M24 5 39 10.5v11.2c0 9.6-6.2 17.3-15 21.3C15.2 39 9 31.3 9 21.7V10.5Z" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linejoin="round"/><rect x="15.5" y="26" width="4" height="7" rx="1" fill="#FFFFFF"/><rect x="22" y="21" width="4" height="12" rx="1" fill="#FFFFFF"/><rect x="28.5" y="15.5" width="4" height="17.5" rx="1" fill="#FFFFFF" opacity=".45"/><path d="M13 19.5h22" stroke="#7A9DB6" stroke-width="2" stroke-dasharray="2.5 2" stroke-linecap="round"/></svg>'
st.markdown(
    f"<div class='app-header{' big' if st.session_state.get('stage', 'intro') == 'intro' else ''}'><div class='mark'>{LOGO_SVG}</div><div>"
    "<div class='eyebrow'>Mathematics for Finance · HEC Lausanne</div>"
    "<div class='headline'>Should I Report This Claim?</div>"
    "<div class='desc'>Optimal claiming under Swiss bonus-malus systems</div></div>"
    "<div class='top-pill'>REAL-DATA CALIBRATED · freMTPL2 + SNB</div></div>",
    unsafe_allow_html=True,
)
if EST is None:
    st.error("Estimates not found. Run `make estimate` (or `make all`) once, then reload this page.")
    st.stop()

lam_hat = float(EST["frequency"]["baseline"]["lambda_hat"])
sev_chf = EST["severity"]["lognormal_chf"]

# ---------------------------------------------------------------------------
# Two pages: a full-screen onboarding form, then the results page.
# The answers live in st.session_state["P"]; each page has its own widgets
# (keys "in_*" on the onboarding page, "sb_*" in the results sidebar) and the
# buttons copy the answers from one page to the other.
# ---------------------------------------------------------------------------
ss = st.session_state
all_scales = _scales()
usable = {k: v for k, v in all_scales.items() if v.usable}
HZ_MODES = ["Number of future policy years", "Selling the car in N years", "Stopping at the end of this policy year"]
FM_PORTFOLIO, FM_PROFILE, FM_OWN = "Portfolio estimate", "My driver profile", "Enter my own"
FREQ_MODES = [FM_PORTFOLIO, FM_PROFILE, FM_OWN]  # display order (portfolio estimate is the default)
FLV = EST["frequency"]["levels"]
HECTOR_PCT = all_scales[HECTOR["scale"]].percentages[HECTOR["level"] - 1]


def default_level(scale_id: str) -> int:
    """Hector's level, or the level with the closest premium % on another scale (insurer's numbering)."""
    if scale_id == HECTOR["scale"]:
        return int(HECTOR["level"])
    sc_ = usable.get(scale_id)
    if sc_ is None:
        return 1
    return sc_.to_display(int(np.argmin(np.abs(sc_.pct_array() - HECTOR_PCT))) + 1)


FIELDS = {
    "scale": HECTOR["scale"], "level": int(HECTOR["level"]), "base": float(HECTOR["base_premium_chf"]), "claim": float(HECTOR["claim_chf"]),
    "hz_mode": HZ_MODES[0], "hz_years": int(HECTOR["horizon_years"]), "hz_sell": 3,
    "freq_mode": FM_PORTFOLIO, "age": "41-50", "vage": "4-7", "power": "6", "fuel": "Regular", "density": 300,
    "own_freq": round(lam_hat, 4),
}
if "P" not in ss:
    ss.P = dict(FIELDS)
    ss.stage = "intro"


def _copy_to(prefix: str) -> None:
    for k in FIELDS:
        ss[prefix + k] = ss.P[k]


def _save_from(prefix: str) -> None:
    for k in FIELDS:
        if prefix + k in ss:
            ss.P[k] = ss[prefix + k]


def _on_scale_change(prefix: str) -> None:
    """Keep the level meaningful when the insurer changes."""
    ss[prefix + "level"] = default_level(ss[prefix + "scale"])


def _scroll_to_top() -> None:
    """After a page switch, bring the browser back to the top (Streamlit keeps the scroll position)."""
    import streamlit.components.v1 as components

    import time

    # Repeat for ~0.7 s (stops at once if the user scrolls): the results page keeps growing while it renders, and the browser
    # would otherwise restore the old scroll position. The timestamp forces a fresh iframe.
    components.html(
        f"<script>/* {time.time()} */const d=window.parent.document;"
        "const up=()=>{for(const s of ['[data-testid=\"stMain\"]','[data-testid=\"stAppViewContainer\"]','section.main','.main']){"
        "const e=d.querySelector(s); if(e){e.scrollTop=0;}} d.documentElement.scrollTop=0; d.body.scrollTop=0; window.parent.scrollTo(0,0);};"
        "up(); const t=setInterval(up,50); const stop=()=>clearInterval(t); setTimeout(stop,700);"
        "for(const ev of ['wheel','touchstart','keydown','mousedown']){d.addEventListener(ev,stop,{once:true,passive:true});}</script>",
        height=0,
    )


def go_intro() -> None:
    ss.scroll_top = True
    _save_from("sb_")
    if ss.P["scale"] not in usable:
        ss.P["scale"] = HECTOR["scale"]
        ss.P["level"] = int(HECTOR["level"])
    _copy_to("in_")
    ss.stage = "intro"


if ss.pop("scroll_top", False):
    _scroll_to_top()

if ss.stage == "intro":
    for k in FIELDS:
        ss.setdefault("in_" + k, ss.P[k])
    # Full-screen form: no sidebar on this page.
    st.markdown(
        "<style>section[data-testid='stSidebar'], [data-testid='stSidebarCollapsedControl'], [data-testid='collapsedControl']"
        "{display:none !important}</style>"
        "<div class='panel hero intro-hero'><div class='eyebrow'>Start here</div>"
        "<h2>You caused a minor accident and the insurer paid the damage.</h2>"
        "<p class='intro-lead'>Should you pay it back yourself within the deadline to keep your bonus, or let the malus apply? "
        "Answer four quick questions and we compute the threshold that is optimal for <b>your</b> bonus level and horizon.</p>"
        "<div class='intro-steps'>"
        "<div><span>1</span>Your policy</div><div><span>2</span>The claim</div><div><span>3</span>Your horizon</div><div><span>4</span>Your driver profile</div>"
        "</div></div>",
        unsafe_allow_html=True,
    )
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with st.container(border=True, key="step_policy"):
            st.markdown("<div class='step-num'>1</div><div class='step-title'>Your policy</div>", unsafe_allow_html=True)
            sid = st.selectbox("Insurer and scale", list(usable.keys()), format_func=lambda k: usable[k].name, key="in_scale",
                               on_change=_on_scale_change, args=("in_",), help="Published bonus-malus scales [DATA].")
            sc_in = usable[sid]
            st.number_input(f"Current bonus level ({sc_in.first_level} to {sc_in.first_level + sc_in.n_levels - 1})", step=1, key="in_level",
                            help="As printed on your policy, in the insurer's own numbering. "
                            + ", ".join(f"{sc_in.to_display(i + 1)}: {p_:g}%" for i, p_ in enumerate(sc_in.percentages)))
            st.number_input("Base premium (CHF per year, the 100 % level)", step=100.0, key="in_base",
                            help="Your current premium divided by your level's percentage [ASSUMPTION].")
            try:
                _prem = sc_in.premium(sc_in.from_display(int(ss.in_level)), float(ss.in_base))
                st.caption(f"→ You currently pay about {chf(_prem)} per year.")
            except (ScaleError, ValueError, TypeError):
                pass
    with c2:
        with st.container(border=True, key="step_claim"):
            st.markdown("<div class='step-num'>2</div><div class='step-title'>The claim</div>", unsafe_allow_html=True)
            st.number_input("Amount paid by the insurer (CHF)", step=100.0, key="in_claim",
                            help="What the insurer paid to the injured party, net of your deductible: the amount you would reimburse.")
            st.caption("The accident is always declared. The only question is whether to pay this amount back within the deadline (30 days at Allianz, Mobiliar and BaloiseDirect).")
    with c1:
        with st.container(border=True, key="step_horizon"):
            st.markdown("<div class='step-num'>3</div><div class='step-title'>Your horizon</div>", unsafe_allow_html=True)
            mode = st.radio("How long will your claims history affect your premiums?", HZ_MODES, key="in_hz_mode",
                            help="Your claims history follows you to another insurer, so count every year you will keep insuring a car.")
            if mode == HZ_MODES[0]:
                st.number_input("Future policy years after the current one", step=1, min_value=-5, max_value=200, key="in_hz_years")
            elif mode == HZ_MODES[1]:
                st.number_input("Selling the car (without replacing it) in N years", step=1, min_value=-5, max_value=200, key="in_hz_sell",
                                help="Selling in 1 year means at the end of the current policy year.")
    with c2:
        with st.container(border=True, key="step_profile"):
            st.markdown("<div class='step-num'>4</div><div class='step-title'>Your driver profile <span class='opt'>optional</span></div>", unsafe_allow_html=True)
            fm = st.radio("Claim frequency", FREQ_MODES, key="in_freq_mode",
                          help="How likely you are to have another claim. Default: the average driver in 668'626 policies [ESTIMATED].")
            if fm == FM_PROFILE:
                a1, a2 = st.columns(2)
                a1.selectbox("Driver age", FLV["DrivAgeBand"], key="in_age")
                a2.selectbox("Vehicle age", FLV["VehAgeBand"], key="in_vage")
                a1.selectbox("Power class", FLV["VehPowerGroup"], key="in_power", help="French fiscal power (4 = small car, 9+ = powerful).")
                a2.selectbox("Fuel", FLV["VehGas"], key="in_fuel")
                st.select_slider("Where you live (inhabitants per km²)", options=[30, 100, 300, 1000, 3000, 10000], key="in_density")
            elif fm == FM_OWN:
                st.number_input("Claims per year", step=0.01, format="%.4f", key="in_own_freq", help="e.g. 0.1 = one claim every ten years [ASSUMPTION].")
            else:
                st.caption(f"Using the estimated average: {lam_hat:.4f} claims per year (about one every {1 / lam_hat:.0f} years).")

    if st.button("See my recommendation  →", type="primary", key="go_results", width="stretch"):
        sc_chk = usable[ss.in_scale]
        hz_chk = ss.in_hz_years if ss.in_hz_mode == HZ_MODES[0] else (ss.in_hz_sell if ss.in_hz_mode == HZ_MODES[1] else 1)
        _, errs = validate_inputs(sc_chk, ss.in_level, ss.in_base, ss.in_claim, hz_chk, D["discount_rate"] * 100,
                                  ss.in_own_freq if ss.in_freq_mode == FM_OWN else lam_hat, 1.0)
        if errs:
            st.error("**Please check your answers:**\n\n" + "\n".join(f"- {e}" for e in errs))
        else:
            _save_from("in_")
            _copy_to("sb_")
            ss.stage = "results"
            ss.scroll_top = True
            st.rerun()
    st.markdown(
        "<div class='footer'><strong>Educational financial decision tool · calibrated on historical French reported claims (freMTPL2).</strong> "
        "Not insurance, financial or legal advice. Always declare an accident to your insurer.</div>",
        unsafe_allow_html=True,
    )
    st.stop()

# ---------------------------------------------------------------------------
# Results page: sidebar with the same answers, editable
# ---------------------------------------------------------------------------
for k in FIELDS:
    ss.setdefault("sb_" + k, ss.P[k])
sb = st.sidebar
sb.button("← Edit my situation", on_click=go_intro, width="stretch", key="back_intro")
sb.markdown("## ⚙ Scenario parameters")
sb.caption("Adjust any answer: the result updates instantly.")

sb.markdown("### 1 · Your policy")
options = list(usable.keys()) + ["__custom__"]
labels = {k: v.name for k, v in usable.items()} | {"__custom__": "Custom scale (upload a YAML file)"}
scale_key = sb.selectbox(
    "Insurer and scale",
    options,
    format_func=lambda k: labels[k],
    key="sb_scale",
    on_change=_on_scale_change,
    args=("sb_",),
    help="Published bonus-malus scales [DATA]. System Z (always 100 %) is a 'no bonus-malus' comparison. "
    "You can also upload your own scale (schema in config/scales/README.md).",
)
custom_text = None
if scale_key == "__custom__":
    up = sb.file_uploader("Scale file (.yaml)", type=["yaml", "yml"], help="Same format as config/scales/allianz.yaml: levels, percentages, levels up per claim, levels down per claim-free year.")
    if up is None:
        st.info("Upload a YAML scale file in the sidebar to continue (template: config/scales/README.md).")
        st.stop()
    custom_text = up.getvalue().decode("utf-8", errors="replace")
    try:
        scale = load_scale_text(custom_text)
        if not scale.usable:
            raise ScaleError("this file is a placeholder (status: placeholder).")
    except ScaleError as exc:
        st.error(f"Invalid scale file: {exc}")
        st.stop()
else:
    scale = usable[scale_key]

lo_lvl, hi_lvl = scale.first_level, scale.first_level + scale.n_levels - 1
level_in = sb.number_input(
    f"Current bonus level ({lo_lvl} to {hi_lvl})",
    step=1,
    key="sb_level",
    help="Your premium level as printed on your policy, in the insurer's own numbering. "
    + ", ".join(f"{scale.to_display(i + 1)}: {p:g}%" for i, p in enumerate(scale.percentages)),
)
base_in = sb.number_input(
    "Base premium (CHF per year, the 100 % level)",
    step=100.0,
    key="sb_base",
    help="Your current premium divided by your level's percentage. Your own figure [ASSUMPTION].",
)

sb.markdown("### 2 · The claim")
claim_in = sb.number_input(
    "Amount paid by the insurer (CHF)",
    step=100.0,
    key="sb_claim",
    help="What the insurer paid (or will pay) to the injured party, net of your deductible: this is what you would reimburse.",
)

sb.markdown("### 3 · Your horizon")
hz_mode = sb.radio(
    "How long will your claims history affect your premiums?",
    HZ_MODES,
    key="sb_hz_mode",
    help="The claims history follows you to another insurer (it is requested when you switch), so count all the years you will keep insuring a car.",
)
if hz_mode == HZ_MODES[0]:
    horizon_in = sb.number_input("Future policy years after the current one", step=1, min_value=-5, max_value=200, key="sb_hz_years",
                                 help="Number of annual premiums you will still pay after the current policy year, with this or another insurer [ASSUMPTION].")
elif hz_mode == HZ_MODES[1]:
    horizon_in = sb.number_input("Selling the car (without replacing it) in N years", step=1, min_value=-5, max_value=200, key="sb_hz_sell",
                                 help="Selling in 1 year means at the end of the current policy year: no future premium is affected. Selling in N years leaves N − 1 future premiums [ASSUMPTION].")
else:
    horizon_in = 0
if hz_mode == HZ_MODES[1]:
    # Selling in N years = N - 1 policy years after the current one.
    horizon_in = horizon_in - 1 if isinstance(horizon_in, (int, float)) and horizon_in >= 1 else horizon_in
last_year = hz_mode == HZ_MODES[2] or (hz_mode == HZ_MODES[1] and horizon_in == 0)

sb.markdown("### 4 · Risk and money")
freq_mode = sb.radio(
    "Claim frequency",
    FREQ_MODES,
    key="sb_freq_mode",
    help="Estimated by maximum likelihood on 668,626 French motor-liability policies (freMTPL2) [ESTIMATED].",
)
profile = None
if freq_mode == FM_PORTFOLIO:
    freq_base = lam_hat
elif freq_mode == FM_PROFILE:
    c1, c2 = sb.columns(2)
    profile = {
        "DrivAgeBand": c1.selectbox("Driver age", FLV["DrivAgeBand"], key="sb_age", help="Age band of the usual driver (years)."),
        "VehAgeBand": c2.selectbox("Vehicle age", FLV["VehAgeBand"], key="sb_vage", help="Age of the car (years)."),
        "VehPowerGroup": c1.selectbox("Power class", FLV["VehPowerGroup"], key="sb_power", help="French fiscal power category (4 = small car, 9+ = powerful)."),
        "VehGas": c2.selectbox("Fuel", FLV["VehGas"], key="sb_fuel", help="Petrol ('Regular') or diesel."),
        "Density": sb.select_slider("Where you live (inhabitants per km²)", options=[30, 100, 300, 1000, 3000, 10000], key="sb_density",
                                    help="Population density of your municipality: about 30 rural, 300 suburban, 3,000+ city centre."),
    }
    freq_base = glm_frequency(EST, profile)
else:
    freq_base = sb.number_input("Claims per year", step=0.01, format="%.4f", key="sb_own_freq", help="Your own estimate of at-fault claims per year [ASSUMPTION], e.g. 0.1 = one claim every ten years.")
mult_in = sb.slider(
    "Under-reporting multiplier",
    0.5, 2.0, float(D["frequency_multiplier"]), 0.05,
    help="The data count *reported* claims; small accidents are often not reported, so the true accident frequency is higher. "
    "Multiply the frequency by m [ASSUMPTION].",
)
r_in = sb.number_input("Discount rate (% per year)", value=float(D["discount_rate"] * 100), step=0.5, help="Rate used to compare future premiums with money paid today [ASSUMPTION]. Default 2 %.")

with sb.expander("Advanced: claim size, protection price, model"):
    repair_mult = st.slider("Repair-cost multiplier (Swiss vs data)", 0.5, 3.0, float(D["repair_cost_multiplier"]), 0.05, help="Scales every future claim amount [ASSUMPTION].")
    sigma_in = st.number_input("Claim-size dispersion σ (log scale)", value=float(round(sev_chf["sigma"], 4)), step=0.05, min_value=0.05, max_value=5.0, help="Lognormal σ [ESTIMATED].")
    price_mode = st.radio("Bonus protection price", ["CHF per year", "% of the annual premium"], horizontal=True, help="How your insurer quotes the protection add-on.")
    if price_mode == "CHF per year":
        price_chf, price_pct = st.number_input("Price (CHF per year)", value=float(D["protection_price_chf"]), step=5.0, min_value=0.0, help="No insurer publishes a price; moneyland.ch quotes about CHF 50-100/year [ASSUMPTION]."), 0.0
    else:
        price_chf, price_pct = 0.0, st.number_input("Price (% of your premium)", value=8.0, step=1.0, min_value=0.0, max_value=100.0, help="Charged every year on the premium of your current level [ASSUMPTION].")
    extended = st.toggle("Several claims per year (extended model)", value=False, help="Splits the year into 12 months; the state includes claims already reported this year.")
    month_in, k_in = 1, 0
    if extended:
        month_in = st.slider("Month of the policy year when the claim occurred", 1, 12, 6, help="Later in the year, fewer further claims can still happen before the level is reset.")
        k_in = st.number_input("Claims already reported this policy year", 0, max(month_in - 1, 0), 0, help="At most one claim per month in the model, so at most month − 1 earlier claims.")

# ---------------------------------------------------------------------------
# Validation of inputs (V8): nothing is computed on invalid inputs
# ---------------------------------------------------------------------------
clean, errors = validate_inputs(scale, level_in, base_in, claim_in, 1 if last_year else horizon_in, r_in, freq_base, mult_in)
# NB: H = 0 (no future premium) is a valid situation reached through the horizon modes;
# the validator checks the typed horizon field (>= 1) and H = 0 is set explicitly below.
if errors:
    st.error("**Please correct the inputs in the sidebar:**\n\n" + "\n".join(f"- {e}" for e in errors))
    st.stop()
level, B, claim, r, lam = clean.level, clean.base_premium, clean.claim, clean.discount_rate, clean.frequency
H = 0 if last_year else clean.horizon
mu = float(sev_chf["mu"] + np.log(repair_mult))
sigma = float(sigma_in)
lvl_disp = scale.to_display(level)
IS_ALLIANZ = scale.id.startswith("allianz")
RULE_NAME = "Insurer's rule of thumb" if IS_ALLIANZ else "Allianz-type rule"
RULE_TAG = "DATA" if IS_ALLIANZ else "ASSUMPTION"
RULE_NOTE = ("Allianz's published advice: extra premiums until you are back at your level" if IS_ALLIANZ
             else "Allianz's published rule applied to this scale; this insurer publishes no such rule")
freq_kind = "ESTIMATED" if (freq_mode != "Enter my own" and mult_in == 1) else "ASSUMPTION"

_top = decision_for(scale_key, custom_text, scale, level, B, lam, mu, sigma, r, H, claim, extended, month_in, k_in)
_pay = _top["recommendation"] == "reimburse"
if last_year:
    _reason = "No future premium can rise: the malus would never be charged."
elif _pay:
    _reason = f"Your claim of {chf(claim)} is below your threshold of {chf(_top['threshold'])}: reimburse the insurer within {scale.reimbursement_deadline_days or 30} days and keep your bonus."
else:
    _reason = f"Your claim of {chf(claim)} is above your threshold of {chf(_top['threshold'])}: the malus costs you less than paying the claim."
st.markdown(
    f"<div class='big-verdict {'pay' if _pay else 'report'}'>"
    f"<div class='icon'>{'💳' if _pay else '🛡️'}</div>"
    f"<div><div class='small-cap'>Our recommendation for you</div>"
    f"<div class='answer'>{'PAY IT YOURSELF' if _pay else 'LET THE INSURER PAY'}</div>"
    f"<div class='reason'>{_reason}</div></div>"
    + ("" if last_year else f"<div class='save'><div class='l'>Expected saving</div><div class='v'>{chf(_top['saving'])}</div><div class='l'>vs the other option</div></div>")
    + "</div>",
    unsafe_allow_html=True,
)

tabs = st.tabs(["🎯 Decision", "📈 Thresholds", "🔎 Details (Q&A)"])

# ---------------------------------------------------------------------------
# Tab 1: Decision
# ---------------------------------------------------------------------------
with tabs[0]:
    dec = decision_for(scale_key, custom_text, scale, level, B, lam, mu, sigma, r, H, claim, extended, month_in, k_in)
    reimb = dec["recommendation"] == "reimburse"
    malus = dec["threshold"]  # cost of letting the insurer pay = discounted price of the malus = optimal threshold
    if last_year:
        why = "You will stop insuring a car after this policy year, so the malus would never be charged: letting the insurer pay costs you nothing."
    elif reimb:
        why = (f"Paying it back costs you <b>{chf(claim)}</b> now. Letting the insurer pay costs you <b>{chf(malus)}</b> in higher future premiums "
               f"(the malus, in today's money). Paying back is cheaper by <b>{chf(dec['saving'])}</b>.")
    else:
        why = (f"Paying it back would cost you <b>{chf(claim)}</b> now. Letting the insurer pay costs you only <b>{chf(malus)}</b> in higher future premiums "
               f"(the malus, in today's money). Letting the insurer pay is cheaper by <b>{chf(dec['saving'])}</b>.")
    deadline = scale.reimbursement_deadline_days
    chips = [
        f"{scale.name}{tag('DATA')}",
        f"Level {lvl_disp} · {scale.percentages[level - 1]:g} % · {tag('DATA')} pays {chf(scale.premium(level, B))}/year{tag('ASSUMPTION')}",
        (f"Deadline {deadline} days{tag('DATA')}" if deadline else "No deadline configured"),
        f"Frequency {lam:.4f}/year{tag(freq_kind)}",
        f"Horizon {H} years{tag('ASSUMPTION')}",
        f"Discount {r:.1%}{tag('ASSUMPTION')}",
    ]
    agree = (claim < dec["b1"]) == reimb
    hero_kpis = [
        kpi("If you pay it back", chf(claim), "ASSUMPTION",
            "the claim, paid now · your bonus level is kept", accent=reimb),
        kpi("If the insurer pays", chf(malus), "ESTIMATED",
            f"the malus: extra premiums over {H} year{'s' if H != 1 else ''}, in today's money, incl. future accidents", accent=not reimb),
        kpi("You save", chf(dec["saving"]), "ESTIMATED",
            "by choosing the cheaper option (difference of the two costs)"),
        kpi("Rule of thumb", chf(dec["b1"]), RULE_TAG,
            "quick estimate: extra premiums until back at your level, no discounting, no future accidents · "
            + ("same advice" if agree else "⚠️ opposite advice")),
    ]
    verdict_word = "PAY IT BACK YOURSELF." if reimb else "LET THE INSURER PAY."
    st.markdown(
        "<div class='panel hero'><div class='hero-top'><div><div class='eyebrow'>01 / The decision</div>"
        "<h2>Should you pay this claim back yourself?</h2><p>Expected discounted cost minimisation over your remaining policy horizon.</p></div>"
        f"<div class='badge'>{scale.insurer} · level {lvl_disp}</div></div>"
        f"<div class='kpis'>{''.join(hero_kpis)}</div>"
        f"<div class='decision{'' if reimb else ' warn'}'><span class='verdict-word'>{verdict_word}</span> {why}</div>"
        f"{claim_scale(claim, dec['threshold'], dec['b1']) if not last_year else ''}"
        "</div>",
        unsafe_allow_html=True,
    )
    if dec["cost_report"] is not None:
        section("02 / Full-horizon cost", "What each option costs you over the whole horizon",
                "Expected present value of all future premiums and self-paid claims (the current premium is already paid)")
        kpis([
            kpi("Expected cost if you report", chf(dec["cost_report"]), "ESTIMATED", "future premiums and claims, discounted"),
            kpi("Expected cost if you reimburse", chf(dec["cost_reimburse"]), "ESTIMATED", f"includes the {chf(claim)} paid back"),
        ])
    else:
        kpis([kpi("Baseline-model threshold", chf(dec["threshold_baseline"]), "ESTIMATED", "at most one claim per year")])

    n_show = max(H, 1)
    rep = bm.premium_path(scale, B, level, n_show, report=True)
    no = bm.premium_path(scale, B, level, n_show, report=False)
    years = list(range(1, n_show + 1))
    section("03 / Premium paths", "How your premium evolves after each choice", "Assuming no further claim; the gap is the malus")
    c1 = st.container()
    extra_total = float((rep - no).sum())
    with c1:
        # Step paths with the gap between them shaded: the shaded area *is* the malus.
        xs = [y - 0.5 for y in years] + [years[-1] + 0.5]
        no_s, rep_s = list(no) + [no[-1]], list(rep) + [rep[-1]]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=no_s, mode="lines", line=dict(color=COLORS["optimal"], width=3, shape="hv"),
                                 name="If you pay it back", hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=xs, y=rep_s, mode="lines", line=dict(color=COLORS["B3"], width=3, shape="hv"),
                                 fill="tonexty", fillcolor="rgba(245,182,91,.22)", name="If the insurer pays", hoverinfo="skip"))
        fig.add_trace(go.Bar(x=years, y=rep - no, base=no, marker_color="rgba(0,0,0,0)", showlegend=False,
                             customdata=np.stack([rep, no, rep - no], axis=1),
                             hovertemplate="Year %{x}<br>Insurer pays: CHF %{customdata[0]:,.0f}<br>Pay it back: CHF %{customdata[1]:,.0f}<br><b>Malus: CHF %{customdata[2]:,.0f}</b><extra></extra>"))
        gap = rep - no
        k = int(np.argmax(gap * (np.arange(len(gap)) + 1) ** 0.5)) if len(gap) > 1 else 0  # a wide part of the band
        if gap[k] > 0:
            fig.add_annotation(x=years[k], y=(rep[k] + no[k]) / 2, text="<b>malus</b>", showarrow=False, font=dict(color="#F5B65B", size=13))
        fig = style_fig(fig, f"Your yearly premium after each choice · malus {chf(extra_total)}", "Policy year after the claim", "Premium (CHF / year)")
        fig.update_layout(showlegend=True, legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", font=dict(size=12)),
                          margin=dict(l=60, r=12, t=70, b=8), bargap=0)
        fig.update_xaxes(tickmode="linear", dtick=1, range=[0.5, years[-1] + 0.5])
        fig.update_yaxes(rangemode="tozero")
        show(fig)
        st.caption(f"Assuming no further claim and no discounting [DATA]. The shaded gap is the extra premium you pay if the insurer pays: {chf(extra_total)} over {n_show} years.")

    with st.expander("ℹ️ How to use this tool"):
        st.markdown(
            "1. In the sidebar, choose your insurer and enter your **level**, your **base premium** and the **amount** the insurer paid.\n"
            "2. Say how long your claims history will matter (your **horizon**).\n"
            "3. Optionally personalise the **claim frequency** from your driver profile, and adjust the **under-reporting multiplier**.\n"
            "4. Read the recommendation. Below: whether bonus protection is worth buying. The other tabs show the thresholds for every level, the validation and the method.\n\n"
            "Labels: " + tag("DATA") + " documented source · " + tag("ESTIMATED") + " our maximum-likelihood estimates and model · " + tag("ASSUMPTION") + " a choice you can change.",
            unsafe_allow_html=True,
        )

# ---------------------------------------------------------------------------
# Tab 2: Thresholds
# ---------------------------------------------------------------------------
with tabs[1]:
    section("02 / Optimization", "Optimal threshold by bonus level", "Dynamic programming vs the insurer-style rule and the myopic rule")
    if scale.n_levels == 1:
        st.info("This scale has a single level: your premium never depends on claims, so reporting is always optimal (threshold 0).")
    else:
        Hs = H
        if H == 0:
            st.info("With no policy year after the current one, every threshold is 0: reporting is always optimal. The curves below show it.")
        _, thr, *_ = dp_cached(scale_key, custom_text, B, lam, mu, sigma, r, Hs)
        thr_inf = inf_cached(scale_key, custom_text, B, lam, mu, sigma, r)
        lv_disp = [scale.to_display(i + 1) for i in range(scale.n_levels)]
        b1 = bm.insurer_rule_thresholds(scale, B)
        b2 = bm.myopic_thresholds(scale, B)
        st.markdown("<div class='callout'>Each curve gives, for every level, the claim amount below which paying it back is better. "
                    f"The <b>optimal</b> curve [ESTIMATED] accounts for your horizon, discounting and future claims; the <b>{RULE_NAME.lower()}</b> [{RULE_TAG}] "
                    "adds the extra premiums until you are back at your current level.</div>", unsafe_allow_html=True)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=lv_disp, y=thr[Hs], name=f"Optimal, {Hs} years", line=dict(color=COLORS["optimal"], width=2.5), mode="lines+markers", marker=dict(size=6)))
        fig.add_trace(go.Scatter(x=lv_disp, y=b1, name=RULE_NAME, line=dict(color=COLORS["B1"], width=2), mode="lines+markers", marker=dict(size=6, symbol="square")))
        fig.add_hline(y=claim, line=dict(color=COLORS["muted"], dash="dash", width=1), annotation_text=f"your claim {chf(claim)}", annotation_position="top left")
        fig.add_vline(x=lvl_disp, line=dict(color=COLORS["muted"], dash="dot", width=1), annotation_text="your level")
        fig.update_layout(hovermode="x unified")
        fig.update_xaxes(dtick=1 if scale.n_levels <= 20 else 2)
        show(style_fig(fig, "Reimburse if your claim is below the curve", "Bonus level", "Threshold (CHF)", 430))
        hmax = max(Hs, 30)
        _, thr_h, *_ = dp_cached(scale_key, custom_text, B, lam, mu, sigma, r, hmax)
        c1, c2 = st.columns([3, 2])
        with c1:
            fig2 = go.Figure()
            fig2.add_trace(go.Scatter(x=list(range(hmax + 1)), y=thr_h[:, level - 1], name="Optimal threshold", line=dict(color=COLORS["optimal"], width=2.5), hovertemplate="%{x} years: CHF %{y:,.0f}<extra></extra>"))
            fig2.add_hline(y=b1[level - 1], line=dict(color=COLORS["B1"], width=2), annotation_text=f"{RULE_NAME.lower()} (ignores the horizon)", annotation_position="bottom right")
            fig2.add_vline(x=H, line=dict(color=COLORS["muted"], dash="dot", width=1), annotation_text="your horizon")
            show(style_fig(fig2, f"Level {lvl_disp}: the threshold grows with your horizon", "Future policy years after the claim year", "Threshold (CHF)"))
        with c2:
            st.markdown("**What to notice**")
            st.markdown(
                "- **Last year:** the threshold is 0, since no future premium can change.\n"
                "- **Longer horizon:** the threshold grows, then levels off.\n"
                "- **Top of the scale:** a claim cannot add the full jump, so the malus and the threshold fall.\n"
                "- **Level 1:** the floor limits what reimbursing saves, so the threshold is lowest there."
            )
        with st.expander("Table of thresholds by level (with the long-run and myopic thresholds)"):
          st.dataframe(
            pd.DataFrame({"Level": lv_disp, "Long run (CHF) [ESTIMATED]": (np.round(thr_inf) if thr_inf is not None else None), "% of base [DATA]": scale.percentages, f"Optimal, {Hs} y (CHF) [ESTIMATED]": np.round(thr[Hs]), f"{RULE_NAME} (CHF) [{RULE_TAG}]": np.round(b1), "Myopic (CHF) [DATA]": np.round(b2)}),
            hide_index=True, width="stretch",
        )

# ---------------------------------------------------------------------------
# Decision tab, part 04: Bonus protection (compact)
# ---------------------------------------------------------------------------
with tabs[0]:
  section("04 / Optional coverage", "Is bonus protection worth buying?", "It keeps your level after one claim per year. Valued with optimal reimbursement decisions")
  if not scale.protection_available or scale.n_levels == 1:
        st.info("No bonus protection is configured for this scale.")
  elif H == 0:
        st.info("With no policy year after the current one, a malus would never be charged: bonus protection has no value for you.")
  else:
        Hp = H
        gross, eq_ann, price_pv, net, ann = protection_cached(scale_key, custom_text, B, lam, mu, sigma, r, Hp, float(price_chf), float(price_pct))
        i = level - 1
        price_year = float(price_chf + price_pct / 100 * scale.premium(level, B))
        kpis([
            kpi("Value of protection", chf(eq_ann[i]) + "/year", "ESTIMATED", f"{chf(gross[i])} in present value over {Hp} years", accent=True),
            kpi("Price of protection", chf(price_year) + "/year", "ASSUMPTION", "at your current level" if price_pct else "no insurer publishes a price"),
            kpi("Net gain from buying", chf(net[i]), "ESTIMATED", f"over {Hp} years, discounted"),
        ])
        if net[i] > 0:
            st.success(f"**Worth buying at level {lvl_disp}:** the protection is worth more than its price (net gain {chf(net[i])}).")
        else:
            st.warning(f"**Not worth buying at level {lvl_disp}:** it costs {chf(-net[i])} more than it saves. It breaks even at about {chf(eq_ann[i])} per year.")
        st.caption("Why so little? You can already pay small claims back yourself, so protection only helps with the rare large ones. "
                   "It pays off mainly for drivers with a higher claim frequency (try 0.15 in the sidebar).")
        lv_disp = [scale.to_display(k + 1) for k in range(scale.n_levels)]
        exp_p = st.expander("📊 Value of protection at every level")
        exp_p.__enter__()
        fig = go.Figure()
        fig.add_trace(go.Bar(x=lv_disp, y=eq_ann, name="Value of protection (CHF/year)", marker_color=[COLORS["optimal"] if k != i else "#C7A6E0" for k in range(scale.n_levels)], hovertemplate="Level %{x}: CHF %{y:,.0f}/year<extra></extra>"))
        if not price_pct:
            fig.add_hline(y=price_year, line=dict(color=COLORS["B1"], width=2, dash="dash"), annotation_text=f"price {chf(price_year)}/year")
        fig.update_xaxes(dtick=1 if scale.n_levels <= 20 else 2)
        show(style_fig(fig, f"Value of bonus protection by level ({Hp} years)", "Bonus level", "CHF per year", 380))
        st.caption(
            "Value = expected discounted cost without protection minus with protection, both with optimal reimbursement decisions. "
            "Because you can still pay small claims back yourself, protection only helps with the claims too large to reimburse. "
            f"Rule modelled: {scale.protection.get('effect', 'level unchanged after one claim per period')} [DATA]. Annuity factor {ann:.3f}."
        )
        exp_p.__exit__(None, None, None)

# ---------------------------------------------------------------------------
# Details tab: material for questions
# ---------------------------------------------------------------------------
with tabs[2]:
    st.caption("Material for questions: validation, method and data, AI comparison, limitations. Open a section when you need it. "
               "To compare scenarios, change any assumption in the sidebar: the results update instantly.")

# ---------------------------------------------------------------------------
# Tab 5: Validation
# ---------------------------------------------------------------------------
with tabs[2], st.expander("✅ Validation: how we know the numbers are right"):
    section("04 / Numerical validation", "How do we know the numbers are right?", "Hand calculation, brute force, Monte Carlo, structure, invalid inputs")
    def check(ok: bool | None, title: str, detail: str) -> str:
        icon = "ℹ️" if ok is None else ("✅" if ok else "❌")
        return f"<div class='check'><div class='ic'>{icon}</div><div><div class='t'>{title}</div><div class='d'>{detail}</div></div></div>"

    st.caption("Numbers on this tab are outputs of our model and estimates " + "[ESTIMATED] unless stated; expected values (450.98, 313.73) are hand calculations.")
    st.markdown("#### Live check on your inputs")
    items = []
    if scale.n_levels > 1:
        _, thr1, up_i, dn_i, beta1 = dp_cached(scale_key, custom_text, B, lam, mu, sigma, r, 1)
        prem = scale.premiums(B)
        hand = beta1 * (prem[up_i[level - 1]] - prem[dn_i[level - 1]])
        items.append(check(abs(hand - thr1[1, level - 1]) < 1e-9, "Hand calculation, one future year",
                           f"(1/(1+r))·(π(u) − π(d)) = {chf(hand, 2)}; the dynamic programme gives {chf(thr1[1, level - 1], 2)}."))
    items.append(check(None, "How often the 'at most one claim per year' assumption fails",
                       f"P(N ≥ 2 | N ≥ 1) = {prob_two_or_more_given_one(lam):.2%} at your frequency {tag('ESTIMATED')}"))
    st.markdown("".join(items), unsafe_allow_html=True)
    if RES is None:
        st.info("Run `make analysis` to see the pipeline's validation results here.")
    else:
        V = RES["validation"]
        st.markdown("#### Pipeline validation (Hector's baseline inputs)")
        v4 = V["V4"]
        st.markdown(
            check(V["V1"]["pass"], "V1 · Hand calculation to the cent", f"Level 5 → {V['V1']['level_5']:.2f} (expected 450.98); level 1 → {V['V1']['level_1']:.2f} (expected 313.73).")
            + check(all(x["all_optimal_are_threshold"] and x["abs_diff"] < 1e-8 for x in V["V2"]), "V2 · Brute force over every possible policy",
                    "; ".join(f"start level {x['start_level']}: {x['n_policies']:,} policies, |min − DP| = {x['abs_diff']:.0e}" for x in V["V2"][:3]) + ". The best policy is always a threshold rule.")
            + check(all(p["analytic_in_ci"] for p in V["V3"]["policies"].values()) and V["V3"]["optimal_is_lowest_simulated"], "V3 · Monte Carlo agrees with the formulas",
                    f"{V['V3']['n']:,} simulated histories; every analytical value lies inside its 95 % interval, and the optimal rule is the cheapest.")
            + check(v4["zero_in_last_year"] and v4["monotone_up_to_15_years"] and v4["reimburse_zero_damage"] and v4["report_huge_damage"], "V4 · Structure of the thresholds",
                    f"Zero in the last year; grows with the horizon up to 15 years (beyond about {v4['first_horizon_with_decrease']} years: wiggles of at most {chf(v4['largest_decrease_chf'], 3)}, explained in the report); zero damage → reimburse; huge damage → report.")
            + check(None, "V6 · Several claims per year",
                    f"P(N ≥ 2 | N ≥ 1) = {V['V6']['p_two_given_one']['x1']:.2%}; the extended model moves thresholds by at most {chf(V['V6']['thresholds']['x1']['max_abs_diff_first_claim'])}.")
            + check(all((not c["accepted"]) == (c["case"] != "Valid inputs (control)") for c in V["V8"]), "V8 · Invalid inputs are rejected with a message", f"{len(V['V8']) - 1} invalid cases tested, none crashes (table below)."),
            unsafe_allow_html=True,
        )
        mc = V["V3"]
        names = {"optimal": "Optimal", "B1": "Insurer rule", "B2": "Myopic", "B3": "Always report"}
        fig = go.Figure()
        for k in ["optimal", "B1", "B2", "B3"]:
            p = mc["policies"][k]
            fig.add_trace(go.Scatter(x=[p["mean"]], y=[names[k]], mode="markers", marker=dict(size=13, color=COLORS[k]), error_x=dict(type="data", symmetric=False, array=[p["ci_high"] - p["mean"]], arrayminus=[p["mean"] - p["ci_low"]], thickness=2, width=6), name=names[k], hovertemplate=f"mean CHF %{{x:,.1f}}<br>analytical CHF {p['analytic']:,.1f}<extra>{names[k]}</extra>"))
            fig.add_trace(go.Scatter(x=[p["analytic"]], y=[names[k]], mode="markers", marker=dict(symbol="x-thin", size=14, line=dict(width=2, color=COLORS["muted"])), showlegend=False, hoverinfo="skip"))
        fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)")
        fig.update_xaxes(tickformat=",.0f")
        show(style_fig(fig, f"V3 · Mean discounted cost over {mc['horizon']} years (dot ± 95 % CI; × = formula)", "CHF", "", 320).update_layout(showlegend=False))
        st.markdown("**V8 · Invalid inputs and the messages shown**")
        if True:
            st.dataframe(pd.DataFrame(V["V8"]).rename(columns={"case": "Input", "accepted": "Accepted", "message": "Message"}), hide_index=True, width="stretch")
        st.caption("Full report: docs/validation_report.md (generated by `make analysis`).")

# ---------------------------------------------------------------------------
# Tab 6: Method and data
# ---------------------------------------------------------------------------
with tabs[2], st.expander("📐 Method and data: Bellman equation, threshold rule, estimators"):
    section("05 / Method and data", "The mathematics behind the tool", "Bellman equation, threshold rule, closed form, maximum-likelihood estimators")
    if True:
        st.markdown("#### Bellman equation")
        st.latex(r"V^{n}(\ell) = \pi(\ell) + (1-q)\,\beta V^{n-1}(d(\ell)) + q\,\mathbb{E}\big[\min\big(X + \beta V^{n-1}(d(\ell)),\ \beta V^{n-1}(u(\ell))\big)\big],\quad V^0 = 0")
        st.markdown(
            "| Symbol | Meaning | Unit |\n|---|---|---|\n"
            "| $V^{n}(\\ell)$ | expected discounted cost of premiums and self-paid claims with $n$ policy years left, starting at level $\\ell$ | CHF |\n"
            "| $\\ell = 1..L$ | bonus-malus level | – |\n"
            "| $\\pi(\\ell) = B\\,p(\\ell)$ | premium at level $\\ell$: base premium $B$ times the scale percentage $p(\\ell)$ | CHF/year |\n"
            "| $u(\\ell) = \\min(\\ell+s, L)$ | level after a reported claim ($s$ = levels per claim, 4 at Allianz) | – |\n"
            "| $d(\\ell) = \\max(\\ell-1, 1)$ | level after a claim-free (or reimbursed) year | – |\n"
            "| $q = 1 - e^{-\\lambda}$ | probability of at least one claim in a year (Poisson, frequency $\\lambda$) | – |\n"
            "| $X \\sim \\text{lognormal}(\\mu, \\sigma^2)$ | amount of a claim | CHF |\n"
            "| $\\beta = 1/(1+r)$ | discount factor, $r$ = annual discount rate | – |\n"
        )
        st.markdown("#### Threshold rule")
        st.markdown("With $h$ policy years after the year of the claim, reimburse if and only if")
        st.latex(r"X < x^*_h(\ell) = \beta\,\big[V^{h}(u(\ell)) - V^{h}(d(\ell))\big]")
        st.markdown("*Proof.* Reporting costs $\\beta V^h(u(\\ell))$, which does not depend on $X$. Reimbursing costs $X + \\beta V^h(d(\\ell))$, which rises one-for-one with $X$. "
                    "The two costs cross exactly once, at $x^*$: the discounted price of the malus, including all future claims and decisions.")
        st.markdown("#### Closed form of the expectation")
        st.latex(r"\mathbb{E}[\min(X+a,b)] = e^{\mu+\sigma^2/2}\,\Phi\!\Big(\tfrac{\ln c-\mu-\sigma^2}{\sigma}\Big) + a\,\Phi\!\Big(\tfrac{\ln c-\mu}{\sigma}\Big) + b\,\Big[1-\Phi\!\Big(\tfrac{\ln c-\mu}{\sigma}\Big)\Big],\quad c=b-a")
        st.markdown("#### Maximum-likelihood estimators")
        st.latex(r"\hat\lambda = \frac{\sum_i N_i}{\sum_i e_i},\qquad \mathrm{s.e.}(\hat\lambda) = \sqrt{\hat\lambda / \textstyle\sum_i e_i}")
        st.latex(r"\hat\mu = \frac{1}{n}\sum_k \ln x_k,\qquad \hat\sigma^2 = \frac{1}{n}\sum_k (\ln x_k - \hat\mu)^2")
        st.markdown("$N_i$: claims of policy $i$, $e_i$: its exposure in years, $x_k$: claim amounts. Full derivations: `docs/methodology.md`.")
    if True:
        st.markdown("#### Estimates in use")
        fr = EST["frequency"]
        kpis([
            kpi("Claim frequency λ̂", f"{fr['baseline']['lambda_hat']:.4f}", "ESTIMATED", f"claims/year · 95 % CI {fr['baseline']['ci_low']:.4f}–{fr['baseline']['ci_high']:.4f}"),
            kpi("Data", f"{fr['baseline']['n_policies']:,}".replace(",", "'"), "DATA", f"policies · {fr['baseline']['total_exposure']:,.0f} policy-years".replace(",", "'")),
            kpi("Claim size (median)", chf(sev_chf["median"]), "ESTIMATED", f"lognormal μ = {sev_chf['mu']:.3f}, σ = {sev_chf['sigma']:.3f}; mean {chf(sev_chf['mean'])}"),
            kpi("EUR → CHF", f"{EST['eur_chf']['rate']:.4f}", "ASSUMPTION", f"SNB annual average {EST['eur_chf']['year']} (data year undocumented)"),
        ])
        st.caption("Sources, cleaning log and end-to-end trace: `docs/data_sources.md`.")

# ---------------------------------------------------------------------------
# AI comparison (course guideline 7)
# ---------------------------------------------------------------------------
with tabs[2], st.expander("🤖 AI comparison: what does a general AI assistant answer?"):
    st.markdown(
        "We asked two general AI assistants, **ChatGPT** (free version, logged out) and **Claude Opus 5.5** (incognito), "
        "Hector's question on 10 December 2026, with no memory, no history and no files. "
        "We used **two prompts**: a *realistic* one, as an ordinary driver would ask it with only the facts they know, "
        "and a *full-information* one that also gives the whole Allianz scale and rules. "
        "Each prompt was given to both assistants: **four tests** in all."
    )
    st.markdown("**Prompt 1: realistic user**")
    st.code(
        "I'm insured with Allianz in Switzerland, at bonus level 9, base premium CHF 2,000. Allianz just paid CHF 3,800 "
        "for an accident I caused. I'll keep my car about 10 years. Should I reimburse it to keep my bonus? "
        "Give a threshold and explain your calculation.",
        language=None, wrap_lines=True,
    )
    st.markdown("**Prompt 2: full information**")
    st.code(
        'I live in Switzerland and my car is insured with Allianz Suisse. Their bonus-malus scale ("system T") has 18 levels, '
        "with premiums of 30, 34, 38, 42, 46, 50, 55, 60, 65, 70, 80, 90, 100, 120, 140, 160, 200 and 240 % of the base premium "
        "for levels 1 to 18.\n\nThe rules:\n- After a claim-free year my level goes down by 1 (the minimum is level 1).\n"
        "- Each claim the insurer pays moves me up 4 levels (the maximum is level 18).\n"
        "- If I reimburse the amount the insurer paid within 30 days of the settlement notice, the claim does not affect my level.\n\n"
        "I am at level 9 (65 %), and my base premium is CHF 2,000, so I pay CHF 1,300 per year. I damaged a parked car, "
        "and Allianz paid the owner CHF 3,800. I expect to keep insuring a car for another 10 years.\n\n"
        "Should I reimburse the CHF 3,800 to keep my bonus, or let the insurer pay? Please give:\n"
        "1. your recommendation;\n2. the claim amount above which reporting would be better (my \"threshold\");\n"
        "3. how you computed it, including your assumptions about future accidents and discounting;\n"
        "4. whether buying bonus protection would be worth it for me.",
        language=None, wrap_lines=True,
    )
    st.markdown("**Results of the four tests** (verbatim answers: `docs/ai_comparison_template.md`)")
    st.markdown(
        "| | ChatGPT, realistic | ChatGPT, full info | Claude, realistic | Claude, full info | **This tool** |\n"
        "|---|---|---|---|---|---|\n"
        "| Recommendation | **Do not reimburse ✗** | Reimburse ✓ | Reimburse ✓ | Reimburse ✓ | **Reimburse** |\n"
        "| Threshold (10 years) | **CHF 1,600** | CHF 4,860 | CHF 4,860 | ≈ CHF 4,530 | **CHF 4,575** |\n"
        "| **Gap with the tool's threshold** | **−2,975 (−65 %)** | +285 (+6 %) | +285 (+6 %) | −45 (−1 %) | – |\n"
        "| How the threshold is obtained | extra premiums over 4 years vs *staying* at level 9 | extra premiums over 10 years, simply added | same as left | extra premiums over 10 years, discounted | Bellman equation: discounted, future claims from data, optimal future decisions |\n"
        "| Saving announced | none (advises against) | CHF 1,060 | CHF 1,060 | ≈ CHF 700 | **CHF 775** |\n"
        "| Path without the accident | **stays at level 9 ✗** | correct | correct | correct | correct |\n"
        "| Horizon used | **4 years ✗** | 10 years | 10 years | 10 years | 10 years |\n"
        "| Discounting | no | no | no | **yes** (2 %) | yes (2 %) |\n"
        "| Future claims | no | no | mentioned only | guessed: +50–150 | yes (λ̂ by MLE) |\n"
        "| Arithmetic | correct | correct | **error at 5 years ✗** | correct | validated |\n"
        "| Bonus protection | not addressed | no verdict | no verdict | **overvalued ×4** | not worth it (≈ 44/year) |"
    )
    st.markdown(
        "**None of the four thresholds is the tool's threshold.** The AIs do not solve the decision problem: "
        "they add up the extra premiums along one scenario. CHF 4,860 is exactly what our model gives when discounting "
        "and future claims are switched off. Adding discounting brings it to CHF 4,445 (−415), and adding future claims "
        "to **CHF 4,575** (+130). Claude's ≈ CHF 4,530 (full information) is close, but only because discounting "
        "(which it applied) and future claims (which it only guessed) partly offset each other."
    )
    st.markdown(
        "**Conclusion**\n\n"
        "- **A first test was discarded.** In an earlier ChatGPT run, the assistant found and used the link to our own "
        "GitHub repository, so its answer simply repeated our results. That run is biased and is not used here; the four "
        "tests above were made with no access to our material.\n"
        "- **What AI does well.** Every test knew the real Allianz rules (+4 levels, −1 per year, 30 days), the arithmetic "
        "was mostly right, and the assistants raised useful practical checks (base vs actual premium, separate liability "
        "and collision levels, the 30-day deadline).\n"
        "- **Where it goes wrong.** Asked like a real driver, ChatGPT compared with *staying* at level 9 and stopped after "
        "4 years: it advised **not** to reimburse, which costs Hector **CHF 775** in expectation. Three tests out of four "
        "ignored discounting, none computed future claims from data, Claude made an arithmetic error at 5 years that "
        "flips the advice there, and the one estimate of bonus protection was about four times too high.\n"
        "- **With good data and more information, AI gets very close.** Given the full scale and rules, Claude reached a "
        "threshold within 1 % of ours. The quality of the answer depends on what the user already knows and puts in the "
        "prompt. The tool brings exactly that: the scale and rules from the insurer's documents, a claim frequency "
        "estimated on real data, an exact and validated calculation, and the same answer every time, for every level "
        "and every horizon."
    )

# ---------------------------------------------------------------------------
# Tab 7: Limitations
# ---------------------------------------------------------------------------
with tabs[2], st.expander("⚠️ Limitations: what the tool does not do, and why"):
    section("06 / Model limitations", "What the tool does not do, and why", "Each limitation, why we did not or could not remove it, and how much it matters")
    import html as _html
    import re as _re

    def _md(s: str) -> str:
        s = _html.escape(s.strip())
        s = _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = _re.sub(r"\*(.+?)\*", r"<i>\1</i>", s)
        return _re.sub(r"`(.+?)`", r"<code>\1</code>", s)

    st.markdown("""<style>
      .lim{padding:14px 16px;border-radius:14px;border:1px solid rgba(124,196,228,.18);background:rgba(5,10,18,.55);margin-bottom:12px}
      .lim .hd{display:flex;justify-content:space-between;gap:10px;align-items:baseline;margin-bottom:8px}
      .lim .ti{font-weight:700;color:#fff;font-size:1rem}
      .lim .bd{font-size:.72rem;font-weight:700;letter-spacing:.04em;text-transform:uppercase;padding:2px 9px;border-radius:999px;border:1px solid;white-space:nowrap}
      .lim .row{font-size:.9rem;color:#C4CCD2;margin-top:8px;line-height:1.45}
      .lim .lb{display:block;font-size:.68rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#7CC4E4;margin-bottom:1px}
      .limgrp{margin:18px 0 8px;font-weight:700;color:#fff;font-size:1.15rem}
      .limnote{font-size:.9rem;color:#C4CCD2}
    </style>""", unsafe_allow_html=True)

    _lim = (Path(__file__).resolve().parents[1] / "docs" / "limitations.md").read_text(encoding="utf-8")
    _groups = _re.split(r"\n## ", _lim)
    st.markdown("<div class='limnote'>Every model simplifies. For each limitation: what it is, why we did not (or could not) remove it, "
                "and how much it changes the result for the running example (Hector, threshold CHF 4,575). "
                "Educational tool, not insurance, financial or legal advice. Always declare an accident.</div>", unsafe_allow_html=True)
    for g in _groups[1:]:
        title, body = g.split("\n", 1)
        st.markdown(f"<div class='limgrp'>{_html.escape(title.strip())}</div>", unsafe_allow_html=True)
        items = _re.split(r"\n(?=\*\*\d+\.\d+ )", "\n" + body)
        cards = []
        for it in items:
            m = _re.match(r"\s*\*\*(\d+\.\d+ .+?)\.?\*\*\s*\n(.*)", it, _re.S)
            if not m:
                bullets = [l[2:] for l in it.strip().splitlines() if l.startswith("- ")]
                if bullets:
                    st.markdown("<div class='lim'>" + "".join(f"<div class='row'>• {_md(x)}</div>" for x in bullets) + "</div>", unsafe_allow_html=True)
                continue
            rows = []
            _med = m.group(1).split()[0] in ("2.2", "2.5")  # the two limits that can change a decision
            _col = "#F2C46B" if _med else "#7CD992"
            badge = f"<span class='bd' style='color:{_col};border-color:{_col}'>{'Medium impact' if _med else 'Low impact'}</span>"
            for line in m.group(2).strip().splitlines():
                mm = _re.match(r"- \*(.+?)\.\*\s*(.*)", line.strip())
                if not mm:
                    continue
                lab, txt = mm.group(1), mm.group(2)
                lab = {"The limit": "The limit", "How much it matters": "Impact"}.get(lab, "Why")
                rows.append(f"<div class='row'><span class='lb'>{lab}</span><span>{_md(txt)}</span></div>")
            cards.append(f"<div class='lim'><div class='hd'><span class='ti'>{_html.escape(m.group(1))}</span>{badge}</div>{''.join(rows)}</div>")
        cols = st.columns(2)
        for k, c in enumerate(cards):
            cols[k % 2].markdown(c, unsafe_allow_html=True)

st.markdown(
    "<div class='footer'><strong>Educational financial decision tool · calibrated on historical French reported claims (freMTPL2).</strong> "
    "Developed for the MSc Finance course <i>Mathematics for Economics and Finance</i> (HEC Lausanne) by Sasha and Malo. "
    "Not insurance, financial or legal advice. Always declare an accident to your insurer.</div>",
    unsafe_allow_html=True,
)

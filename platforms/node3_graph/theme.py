# -*- coding: utf-8 -*-
"""Node3 图分析平台的主题组件（纯 CSS，不依赖外部 CDN）。

与 Node1/Node2 保持同一套深色大屏语言，但完全独立，不修改其它平台文件。
"""

from __future__ import annotations

import html

ACCENT = "#38bdf8"
GOLD = "#fbbf24"
RED = "#f87171"
GREEN = "#34d399"
PURPLE = "#a78bfa"
MUTED = "#94a3b8"

_CSS = """
<style>
:root {
  --jz-bg: #070b14;
  --jz-panel: rgba(15, 23, 42, 0.72);
  --jz-border: rgba(148, 163, 184, 0.16);
  --jz-text: #e2e8f0;
  --jz-muted: #94a3b8;
  --jz-accent: #38bdf8;
}
.stApp {
  background:
    radial-gradient(900px 480px at 12% -8%, rgba(56, 189, 248, 0.12), transparent 60%),
    radial-gradient(800px 420px at 88% 0%, rgba(167, 139, 250, 0.10), transparent 55%),
    linear-gradient(180deg, #070b14 0%, #050810 100%);
  color: var(--jz-text);
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] {
  background: rgba(8, 13, 24, 0.96);
  border-right: 1px solid var(--jz-border);
  overflow-x: hidden;
}
[data-testid="stSidebar"] .block-container { padding-top: 1.0rem; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p { word-break: break-word; }
[data-testid="stSidebar"] p, [data-testid="stSidebar"] span { overflow-wrap: anywhere; }
.block-container { padding-top: 1.1rem; padding-bottom: 2.5rem; max-width: 1560px; }
h1, h2, h3, h4 { color: var(--jz-text); }

.jz-brand { display: flex; align-items: center; gap: 10px; padding: 2px 2px 14px 2px; }
.jz-brand-mark {
  width: 38px; height: 38px; flex: 0 0 38px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 11px;
  background: linear-gradient(135deg, #7dd3fc, #38bdf8 45%, #a78bfa);
  color: #04121f; font-size: 17px; font-weight: 900;
  box-shadow: 0 8px 22px rgba(56, 189, 248, .22);
}
.jz-brand-name { color: #e0f2fe; font-size: 16px; font-weight: 800; letter-spacing: .6px; }
.jz-brand-sub { color: #64748b; font-size: 10px; line-height: 1.5; margin-top: 3px; }

.jz-hero {
  position: relative; overflow: hidden;
  border: 1px solid var(--jz-border);
  background:
    linear-gradient(120deg, rgba(15, 23, 42, .94), rgba(8, 13, 24, .82)),
    radial-gradient(520px 220px at 88% 0%, rgba(56, 189, 248, .18), transparent 70%);
  border-radius: 16px; padding: 16px 22px; margin-bottom: 14px;
  box-shadow: 0 16px 40px rgba(0, 0, 0, .30);
}
.jz-hero:after {
  content: ""; position: absolute; right: -60px; top: -90px;
  width: 280px; height: 280px; border-radius: 50%;
  background: radial-gradient(circle, rgba(56, 189, 248, .16), transparent 68%);
  pointer-events: none;
}
.jz-hero-title {
  position: relative; z-index: 1;
  font-size: clamp(19px, 2vw, 27px); font-weight: 800;
  letter-spacing: .6px; line-height: 1.32;
  background: linear-gradient(90deg, #7dd3fc, #a78bfa 62%, #fbbf24);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.jz-hero-sub { color: var(--jz-muted); font-size: 12px; margin-top: 5px; }
.jz-hero-badges { margin-top: 10px; display: flex; flex-wrap: wrap; gap: 8px; }

.jz-pill {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 3px 10px; border-radius: 999px; font-size: 11px; letter-spacing: .3px;
  border: 1px solid var(--jz-border); background: rgba(148, 163, 184, .08);
  color: var(--jz-text); white-space: normal; max-width: 100%;
  overflow-wrap: anywhere; line-height: 1.5;
}
[data-testid="stSidebar"] .jz-pill { width: 100%; }
.jz-pill.ok { color: #86efac; border-color: rgba(52, 211, 153, .35); background: rgba(52, 211, 153, .10); }
.jz-pill.warn { color: #fcd34d; border-color: rgba(251, 191, 36, .35); background: rgba(251, 191, 36, .10); }
.jz-pill.danger { color: #fca5a5; border-color: rgba(248, 113, 113, .35); background: rgba(248, 113, 113, .10); }
.jz-pill.info { color: #7dd3fc; border-color: rgba(56, 189, 248, .35); background: rgba(56, 189, 248, .10); }
.jz-pill.muted { color: #cbd5e1; }

.jz-section { margin: 16px 0 8px 0; display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
.jz-section-title { font-size: 16px; font-weight: 800; letter-spacing: .4px; color: #e2e8f0; }
.jz-section-title:before {
  content: ""; display: inline-block; width: 4px; height: 14px;
  margin-right: 8px; border-radius: 2px; vertical-align: -1px;
  background: linear-gradient(180deg, #38bdf8, #a78bfa);
}
.jz-section-sub { font-size: 11px; color: var(--jz-muted); letter-spacing: .2px; }

.jz-kpi {
  position: relative; overflow: hidden;
  border: 1px solid var(--jz-border); border-radius: 13px;
  background: linear-gradient(160deg, rgba(15, 23, 42, .92), rgba(8, 13, 24, .78));
  padding: 12px 14px 11px 15px; min-height: 84px;
  box-shadow: 0 10px 26px rgba(0, 0, 0, .22);
}
.jz-kpi:before {
  content: ""; position: absolute; left: 0; top: 12px; bottom: 12px; width: 3px;
  border-radius: 3px; background: var(--accent, #38bdf8);
  box-shadow: 0 0 14px var(--accent, #38bdf8);
}
.jz-kpi-label { font-size: 11px; letter-spacing: .8px; color: var(--jz-muted); }
.jz-kpi-value {
  font-size: 23px; font-weight: 800; line-height: 1.2; margin-top: 5px;
  color: #f1f5f9; word-break: break-all;
}
.jz-kpi-value.small { font-size: 15px; line-height: 1.4; margin-top: 7px; }
.jz-kpi-hint { font-size: 11px; color: #7c8ba1; margin-top: 5px; }

.jz-note {
  border: 1px solid var(--jz-border); border-left: 3px solid var(--jz-accent);
  background: rgba(15, 23, 42, .62); border-radius: 10px;
  padding: 10px 14px; font-size: 13px; color: #cbd5e1; margin: 6px 0 10px 0;
  line-height: 1.7;
}
.jz-note.warn { border-left-color: #fbbf24; }
.jz-note.danger { border-left-color: #f87171; }
.jz-note.ok { border-left-color: #34d399; }

/* 六个预设按钮：大按钮、可换行、点击区域醒目 */
.st-key-preset-grid [data-testid="stButton"] > button {
  min-height: 76px; border-radius: 13px; white-space: normal; line-height: 1.35;
  font-size: 14px; font-weight: 700; padding: 8px 6px;
  border: 1px solid rgba(56, 189, 248, .30);
  background: linear-gradient(160deg, rgba(15, 23, 42, .95), rgba(8, 13, 24, .85));
  color: #e2e8f0; transition: border-color .15s ease, transform .15s ease, box-shadow .15s ease;
}
.st-key-preset-grid [data-testid="stButton"] > button:hover {
  border-color: rgba(56, 189, 248, .75); color: #e0f2fe;
  box-shadow: 0 10px 26px rgba(56, 189, 248, .16); transform: translateY(-1px);
}
.st-key-preset-grid [data-testid="stButton"] > button:focus:not(:active) {
  border-color: rgba(56, 189, 248, .75); color: #e0f2fe;
}
.st-key-preset-grid [data-testid="stButton"] > button p { font-size: 13px; font-weight: 700; }

[data-testid="stDataFrame"] { border: 1px solid var(--jz-border); border-radius: 10px; }
</style>
"""


def inject() -> None:
    import streamlit as st

    st.markdown(_CSS, unsafe_allow_html=True)


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def pill(text: str, tone: str = "info") -> str:
    return f'<span class="jz-pill {esc(tone)}">{esc(text)}</span>'


def brand(name: str, sub: str) -> None:
    import streamlit as st

    st.markdown(
        '<div class="jz-brand">'
        '<div class="jz-brand-mark">图</div>'
        '<div class="jz-brand-copy">'
        f'<div class="jz-brand-name">{esc(name)}</div>'
        f'<div class="jz-brand-sub">{esc(sub)}</div>'
        "</div></div>",
        unsafe_allow_html=True,
    )


def hero(title: str, subtitle: str = "", badges: list[str] | None = None) -> None:
    import streamlit as st

    badge_html = ""
    if badges:
        badge_html = '<div class="jz-hero-badges">' + "".join(badges) + "</div>"
    st.markdown(
        '<div class="jz-hero">'
        f'<div class="jz-hero-title">{esc(title)}</div>'
        f'<div class="jz-hero-sub">{esc(subtitle)}</div>'
        f"{badge_html}"
        "</div>",
        unsafe_allow_html=True,
    )


def section(title: str, subtitle: str = "") -> None:
    import streamlit as st

    sub = f'<span class="jz-section-sub">{esc(subtitle)}</span>' if subtitle else ""
    st.markdown(
        f'<div class="jz-section"><span class="jz-section-title">{esc(title)}</span>{sub}</div>',
        unsafe_allow_html=True,
    )


def kpi_card(label: str, value, hint: str = "", accent: str = ACCENT, small: bool = False) -> str:
    value_class = "jz-kpi-value small" if small else "jz-kpi-value"
    return (
        f'<div class="jz-kpi" style="--accent:{esc(accent)}">'
        f'<div class="jz-kpi-label">{esc(label)}</div>'
        f'<div class="{value_class}">{esc(value)}</div>'
        f'<div class="jz-kpi-hint">{esc(hint)}</div>'
        "</div>"
    )


def note(text: str, tone: str = "info") -> str:
    return f'<div class="jz-note {esc(tone)}">{text}</div>'

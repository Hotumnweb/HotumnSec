# -*- coding: utf-8 -*-
"""Node2 算力平台的主题与通用组件。

设计原则与主平台保持一致：纯 CSS + HTML，不依赖外部 CDN（断网时样式不丢），
深色大屏风格，组件函数只返回 HTML 字符串，方便页面组合。
本文件独立于主平台 ``workbench/theme.py``，不做任何跨平台修改。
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
}
[data-testid="stSidebar"] .block-container { padding-top: 1.0rem; }
.block-container { padding-top: 1.1rem; padding-bottom: 2.5rem; max-width: 1560px; }
h1, h2, h3, h4 { color: var(--jz-text); }
p, li, label, span { color: var(--jz-text); }
a { color: var(--jz-accent); }

/* 品牌区 */
.jz-brand { display: flex; align-items: center; gap: 10px; padding: 2px 2px 14px 2px; }
.jz-brand-mark {
  width: 36px; height: 36px; flex: 0 0 36px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 11px;
  background: linear-gradient(135deg, #7dd3fc, #38bdf8 45%, #a78bfa);
  color: #04121f; font-size: 18px; font-weight: 900;
  box-shadow: 0 8px 22px rgba(56, 189, 248, .22);
}
.jz-brand-copy { min-width: 0; }
.jz-brand-name { color: #e0f2fe; font-size: 17px; font-weight: 800; letter-spacing: .6px; line-height: 1.2; }
.jz-brand-sub { color: #64748b; font-size: 10px; line-height: 1.45; margin-top: 3px; letter-spacing: .15px; }

/* 侧边导航 */
[data-testid="stSidebar"] [data-testid="stRadio"] > div { gap: .18rem; }
[data-testid="stSidebar"] [data-testid="stRadio"] label {
  padding: 7px 9px; border-radius: 8px; border: 1px solid transparent;
  transition: background .15s ease, border-color .15s ease;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
  background: rgba(56, 189, 248, .08); border-color: rgba(56, 189, 248, .16);
}

/* 顶部标题 */
.jz-hero {
  position: relative; overflow: hidden;
  border: 1px solid var(--jz-border);
  background:
    linear-gradient(120deg, rgba(15, 23, 42, .94), rgba(8, 13, 24, .82)),
    radial-gradient(520px 220px at 88% 0%, rgba(56, 189, 248, .18), transparent 70%);
  border-radius: 16px; padding: 18px 24px; margin-bottom: 16px;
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
  font-size: clamp(20px, 2.15vw, 30px); font-weight: 800;
  letter-spacing: .6px; line-height: 1.32;
  background: linear-gradient(90deg, #7dd3fc, #a78bfa 62%, #fbbf24);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.jz-hero-sub { color: var(--jz-muted); font-size: 12px; margin-top: 6px; }
.jz-hero-badges { margin-top: 12px; display: flex; flex-wrap: wrap; gap: 8px; }

/* 徽标 */
.jz-pill {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 3px 10px; border-radius: 999px; font-size: 11px; letter-spacing: .3px;
  border: 1px solid var(--jz-border); background: rgba(148, 163, 184, .08);
  color: var(--jz-text); white-space: normal; max-width: 100%;
  overflow-wrap: anywhere; line-height: 1.5;
}
[data-testid="stSidebar"] { overflow-x: hidden; }
[data-testid="stSidebar"] .jz-pill { width: 100%; }
.jz-pill.ok { color: #86efac; border-color: rgba(52, 211, 153, .35); background: rgba(52, 211, 153, .10); }
.jz-pill.warn { color: #fcd34d; border-color: rgba(251, 191, 36, .35); background: rgba(251, 191, 36, .10); }
.jz-pill.danger { color: #fca5a5; border-color: rgba(248, 113, 113, .35); background: rgba(248, 113, 113, .10); }
.jz-pill.info { color: #7dd3fc; border-color: rgba(56, 189, 248, .35); background: rgba(56, 189, 248, .10); }
.jz-pill.muted { color: #cbd5e1; }

/* 区块标题 */
.jz-section { margin: 18px 0 10px 0; display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
.jz-section-title { font-size: 16px; font-weight: 800; letter-spacing: .4px; color: #e2e8f0; }
.jz-section-title:before {
  content: ""; display: inline-block; width: 4px; height: 14px;
  margin-right: 8px; border-radius: 2px; vertical-align: -1px;
  background: linear-gradient(180deg, #38bdf8, #a78bfa);
}
.jz-section-sub { font-size: 11px; color: var(--jz-muted); letter-spacing: .2px; }

/* KPI 卡片 */
.jz-kpi {
  position: relative; overflow: hidden;
  border: 1px solid var(--jz-border); border-radius: 13px;
  background: linear-gradient(160deg, rgba(15, 23, 42, .92), rgba(8, 13, 24, .78));
  padding: 13px 15px 12px 15px; min-height: 88px;
  box-shadow: 0 10px 26px rgba(0, 0, 0, .22);
}
.jz-kpi:before {
  content: ""; position: absolute; left: 0; top: 12px; bottom: 12px; width: 3px;
  border-radius: 3px; background: var(--accent, #38bdf8);
  box-shadow: 0 0 14px var(--accent, #38bdf8);
}
.jz-kpi-label { font-size: 11px; letter-spacing: .8px; color: var(--jz-muted); }
.jz-kpi-value {
  font-size: 24px; font-weight: 800; line-height: 1.2; margin-top: 5px;
  color: #f1f5f9; word-break: break-all;
}
.jz-kpi-value.small { font-size: 16px; line-height: 1.35; }
.jz-kpi-hint { font-size: 11px; color: #7c8ba1; margin-top: 5px; }

/* 提示条 */
.jz-note {
  border: 1px solid var(--jz-border); border-left: 3px solid var(--jz-accent);
  background: rgba(15, 23, 42, .62); border-radius: 10px;
  padding: 10px 14px; font-size: 13px; color: #cbd5e1; margin: 6px 0 10px 0;
  line-height: 1.7;
}
.jz-note.warn { border-left-color: #fbbf24; }
.jz-note.danger { border-left-color: #f87171; }
.jz-note.ok { border-left-color: #34d399; }

/* 时间线 */
.jz-timeline { margin: 4px 0 12px 0; }
.jz-tl-row { display: flex; gap: 12px; position: relative; padding-bottom: 14px; }
.jz-tl-row:before {
  content: ""; position: absolute; left: 6px; top: 14px; bottom: 0;
  width: 1px; background: linear-gradient(180deg, rgba(56, 189, 248, .35), rgba(148, 163, 184, .08));
}
.jz-tl-row:last-child { padding-bottom: 0; }
.jz-tl-row:last-child:before { display: none; }
.jz-tl-dot {
  width: 13px; height: 13px; flex: 0 0 13px; margin-top: 3px; border-radius: 50%;
  background: #38bdf8; box-shadow: 0 0 10px rgba(56, 189, 248, .55);
}
.jz-tl-dot.ok { background: #34d399; box-shadow: 0 0 10px rgba(52, 211, 153, .55); }
.jz-tl-dot.warn { background: #fbbf24; box-shadow: 0 0 10px rgba(251, 191, 36, .55); }
.jz-tl-dot.danger { background: #f87171; box-shadow: 0 0 10px rgba(248, 113, 113, .55); }
.jz-tl-dot.muted { background: #64748b; box-shadow: none; }
.jz-tl-body { min-width: 0; }
.jz-tl-title { font-size: 13px; font-weight: 700; color: #e2e8f0; }
.jz-tl-time { font-size: 11px; color: #7c8ba1; margin-left: 8px; font-weight: 400; }
.jz-tl-detail { font-size: 12px; color: #94a3b8; margin-top: 3px; line-height: 1.6; word-break: break-all; }

/* 代码/日志 */
.jz-code {
  border: 1px solid var(--jz-border); border-radius: 10px;
  background: #0b1220; padding: 10px 12px;
  font-family: Consolas, "Courier New", monospace; font-size: 12px;
  color: #cbd5e1; white-space: pre-wrap; word-break: break-all;
  max-height: 320px; overflow: auto; line-height: 1.55;
}

/* 阶段耗时横条 */
.jz-bars { border: 1px solid var(--jz-border); border-radius: 12px; background: rgba(15, 23, 42, .55); padding: 12px 16px; }
.jz-bar-row { display: grid; grid-template-columns: 180px 1fr 80px; gap: 12px; align-items: center; margin: 8px 0; }
.jz-bar-label { font-size: 12px; color: #cbd5e1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.jz-bar-track { height: 10px; border-radius: 999px; background: rgba(148, 163, 184, .14); overflow: hidden; }
.jz-bar-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #38bdf8, #a78bfa); }
.jz-bar-value { font-size: 12px; color: #94a3b8; text-align: right; font-variant-numeric: tabular-nums; }
</style>
"""


def inject() -> None:
    """注入主题 CSS（每次 rerun 调用一次即可，Streamlit 会去重渲染）。"""
    import streamlit as st

    st.markdown(_CSS, unsafe_allow_html=True)


def esc(value) -> str:
    """HTML 转义，避免任务指令/日志里的尖括号破坏页面。"""
    return html.escape("" if value is None else str(value), quote=True)


def pill(text: str, tone: str = "info") -> str:
    return f'<span class="jz-pill {esc(tone)}">{esc(text)}</span>'


def brand(name: str, sub: str) -> None:
    import streamlit as st

    st.markdown(
        '<div class="jz-brand">'
        '<div class="jz-brand-mark">算</div>'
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


def kpi_card(
    label: str,
    value,
    hint: str = "",
    accent: str = ACCENT,
    small: bool = False,
) -> str:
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


def timeline(events: list[dict]) -> str:
    """渲染竖向时间线。

    events: [{time, title, detail, tone}]，tone ∈ ok/warn/danger/muted/info。
    detail 一律按纯文本转义，换行渲染成 <br>，避免日志里的尖括号破坏页面。
    """
    rows = []
    for event in events:
        tone = event.get("tone") or "info"
        time_text = esc(event.get("time") or "")
        detail = esc(event.get("detail") or "").replace("\n", "<br>")
        rows.append(
            '<div class="jz-tl-row">'
            f'<div class="jz-tl-dot {esc(tone)}"></div>'
            '<div class="jz-tl-body">'
            f'<div class="jz-tl-title">{esc(event.get("title") or "")}'
            f'<span class="jz-tl-time">{time_text}</span></div>'
            f'<div class="jz-tl-detail">{detail}</div>'
            "</div></div>"
        )
    return '<div class="jz-timeline">' + "".join(rows) + "</div>"


def duration_bars(rows: list[tuple[str, float]], unit: str = "s") -> str:
    """阶段耗时横条（比柱状图更适合中文标签，不需要额外图表库）。"""
    if not rows:
        return ""
    longest = max(value for _label, value in rows) or 1.0
    parts = []
    for label, value in rows:
        width = max(2.0, min(100.0, float(value) / longest * 100))
        parts.append(
            '<div class="jz-bar-row">'
            f'<div class="jz-bar-label">{esc(label)}</div>'
            '<div class="jz-bar-track">'
            f'<div class="jz-bar-fill" style="width:{width:.1f}%"></div>'
            "</div>"
            f'<div class="jz-bar-value">{value:.2f} {esc(unit)}</div>'
            "</div>"
        )
    return '<div class="jz-bars">' + "".join(parts) + "</div>"

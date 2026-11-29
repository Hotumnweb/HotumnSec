# -*- coding: utf-8 -*-
"""pandas 展示 / 导出小工具。

统一约定：
- 所有查询结果先变成 DataFrame，金额列 ``pd.to_numeric``，时间列保留可排序字符串；
- 空结果返回“有列名的空表”，页面可正常显示表头，不抛异常；
- 表格显示用中文列名，CSV 下载用英文列名（便于复核脚本/Excel 之外的工具处理）。
"""

from __future__ import annotations

import pandas as pd

# 表格列名 -> 中文显示名
LABELS = {
    "account": "账户",
    "upstream_count": "上游数量",
    "inflow": "流入金额",
    "amount_cv": "金额离散系数",
    "window_start": "窗口开始",
    "window_end": "窗口结束",
    "accounts": "链路账户",
    "chain": "环路（账户 → … → 回到起点）",
    "length": "跳数",
    "amount": "金额",
    "start_time": "起始时间",
    "end_time": "结束时间",
    "amount_gap": "环路金额差",
    "span_hours": "时间跨度(小时)",
    "hop_amounts": "各跳金额",
    "hit_count": "命中次数",
    "outflow": "转出金额",
    "total_tx": "账户总交易笔数",
    "time": "时间",
    "counterparty": "对方账户",
    "summary": "摘要",
    "direction": "方向",
    "src": "付款账户",
    "dst": "收款账户",
    "amount_numeric": "金额",
    "sources": "命中规则",
    "count": "数量",
    "label": "项目",
    "value": "数值",
}

MONEY_COLUMNS = ("inflow", "amount", "outflow", "amount_gap", "hop_amounts")
NUMERIC_COLUMNS = ("upstream_count", "amount_cv", "length", "hit_count", "total_tx", "span_hours",
                   "inflow", "amount", "outflow", "amount_gap")


def empty_frame(columns: list[str]) -> pd.DataFrame:
    """返回带列名的空表（页面表头不丢，CSV 也能下载表头）。"""
    return pd.DataFrame({column: pd.Series(dtype="object") for column in columns})


def frame(columns: list[str], records: list[dict]) -> pd.DataFrame:
    """用固定列顺序构造 DataFrame；空记录时返回空表而不是裸 DataFrame()。"""
    if not records:
        return empty_frame(columns)
    df = pd.DataFrame.from_records(records)
    for column in columns:
        if column not in df.columns:
            df[column] = None
    return df[columns]


def coerce(df: pd.DataFrame, columns: tuple[str, ...] = NUMERIC_COLUMNS) -> pd.DataFrame:
    """金额/数量列转数值；坏值变成 NaN，不抛异常。"""
    if df.empty:
        return df
    out = df.copy()
    for column in columns:
        if column in out.columns:
            out[column] = pd.to_numeric(out[column], errors="coerce")
    return out


def add_end_window(df: pd.DataFrame, column: str = "window_start", hours: int = 24) -> pd.DataFrame:
    """给归集结果补“窗口结束”列，便于页面显示时间窗口。"""
    if df.empty or column not in df.columns:
        return df
    out = df.copy()
    start = pd.to_datetime(out[column], errors="coerce")
    end = start + pd.Timedelta(hours=int(hours))
    out["window_end"] = end.dt.strftime("%Y-%m-%d %H:%M:%S").fillna("—")
    out[column] = start.dt.strftime("%Y-%m-%d %H:%M:%S").fillna(out[column].astype(str))
    return out


def head(df: pd.DataFrame, rows: int) -> pd.DataFrame:
    if rows and len(df) > rows:
        return df.head(rows)
    return df


def display_frame(df: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    """转成页面展示用表：只保留指定列并换成中文列名。"""
    if columns is not None:
        keep = [column for column in columns if column in df.columns]
        view = df[keep].copy()
    else:
        view = df.copy()
    if "accounts" in view.columns:
        view["accounts"] = view["accounts"].apply(
            lambda value: " → ".join(value) if isinstance(value, (list, tuple)) else value
        )
    if "hop_amounts" in view.columns:
        view["hop_amounts"] = view["hop_amounts"].apply(
            lambda value: " / ".join(str(item) for item in value)
            if isinstance(value, (list, tuple))
            else value
        )
    return view.rename(columns={key: LABELS.get(key, key) for key in view.columns})


def csv_bytes(df: pd.DataFrame, columns: list[str] | None = None) -> bytes:
    """CSV 下载字节流：utf-8-sig（Excel 直接打开不乱码），空表也带表头。"""
    if df is None:
        df = empty_frame([])
    out = df.copy()
    if columns is not None:
        keep = [column for column in columns if column in out.columns]
        out = out[keep]
    if "accounts" in out.columns:
        out["accounts"] = out["accounts"].apply(
            lambda value: " → ".join(value) if isinstance(value, (list, tuple)) else value
        )
    return out.to_csv(index=False).encode("utf-8-sig")


def json_records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> 可 JSON 序列化的 list[dict]（时间统一为字符串）。"""
    if df is None or df.empty:
        return []
    out = df.copy()
    for column in out.columns:
        if out[column].dtype == "object":
            out[column] = out[column].apply(
                lambda value: list(value) if isinstance(value, (list, tuple)) else value
            )
    return out.where(out.notna(), None).to_dict(orient="records")


def fmt_int(value) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def fmt_ms(value) -> str:
    try:
        return f"{float(value):.0f} ms"
    except (TypeError, ValueError):
        return "—"

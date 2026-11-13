# -*- coding: utf-8 -*-
"""Excel 日报生成。

产出三个工作表：
    交易明细  —— 全部交易，按金额降序，带筛选与冻结窗格
    统计汇总  —— 关键指标
    地址排行  —— 转出金额 Top N
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .analyzer import Transaction

HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(name="微软雅黑", size=10, bold=True, color="FFFFFF")
BODY_FONT = Font(name="微软雅黑", size=9.5)
THIN = Side(style="thin", color="D9D9D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _eth(value: Decimal, places: int = 4) -> float:
    """Decimal → float（保留 4 位小数用于展示）。"""
    return float(round(value, places))


def build_detail_frame(txs: list[Transaction], threshold_eth: float) -> pd.DataFrame:
    """交易明细表，按金额从大到小排序。"""
    ordered = sorted(txs, key=lambda t: t.value_wei, reverse=True)
    return pd.DataFrame([
        {
            "时间 (UTC)": t.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "区块": t.block,
            "交易哈希": t.hash,
            "转出地址": t.from_addr,
            "转入地址": t.to_addr,
            "金额 (ETH)": _eth(t.value_eth),
            "是否大额": "是" if float(t.value_eth) > threshold_eth else "",
        }
        for t in ordered
    ])


def build_stats_frame(stats: dict[str, Any],
                      top_out: list[dict[str, Any]],
                      top_in: list[dict[str, Any]]) -> pd.DataFrame:
    """统计汇总表（指标 / 数值 / 说明）。"""
    rows = [
        ("统计交易总数", stats["total_tx"], "笔"),
        (f"大额交易笔数 (> {stats['threshold_eth']:g} ETH)", stats["large_tx"], "笔"),
        ("大额交易占比", round(stats["large_ratio"], 2), "%"),
        ("全部交易总金额", _eth(stats["total_eth"]), "ETH"),
        ("大额交易总金额", _eth(stats["large_eth"]), "ETH"),
        ("大额金额占全量比重", round(stats["large_eth_share"], 2), "%"),
        ("大额交易平均金额", _eth(stats["avg_eth"]), "ETH"),
        ("大额交易中位数", _eth(stats["median_eth"]), "ETH"),
        ("大额交易 P95 分位", _eth(stats["p95_eth"]), "ETH"),
        ("单笔最大金额", _eth(stats["max_eth"]), "ETH"),
    ]
    frame = pd.DataFrame(rows, columns=["指标", "数值", "单位"])
    for i, item in enumerate(top_out[:3], start=1):
        frame.loc[len(frame)] = [f"转出第 {i} 名地址", item["address"], "—"]
    for i, item in enumerate(top_in[:3], start=1):
        frame.loc[len(frame)] = [f"转入第 {i} 名地址", item["address"], "—"]
    return frame


def build_address_frame(top_out: list[dict[str, Any]]) -> pd.DataFrame:
    """地址排行表。"""
    return pd.DataFrame([
        {
            "排名": i,
            "地址": item["address"],
            "转出总额 (ETH)": _eth(item["amount_eth"]),
            "转出笔数": item["count"],
        }
        for i, item in enumerate(top_out, start=1)
    ])


def _style_sheet(ws, freeze: str = "A2", autofilter: bool = True) -> None:
    """统一表头样式、列宽、边框与冻结窗格。"""
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 22

    for col_idx, column in enumerate(ws.iter_cols(min_row=2), start=1):
        width = max((len(str(c.value)) for c in column if c.value is not None), default=8)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(width + 4, 10), 46)
        for cell in column:
            cell.font = BODY_FONT
            cell.border = BORDER

    if autofilter and ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions
    ws.freeze_panes = freeze


def write_excel(path: Path, sheets: dict[str, pd.DataFrame]) -> Path:
    """写入多工作表 Excel，并做基础排版。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name, index=False)
            _style_sheet(writer.sheets[name])
    return path

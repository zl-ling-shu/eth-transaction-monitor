# -*- coding: utf-8 -*-
"""可视化模块。

三张图：
    chart_top_transactions.png   —— 金额最大的若干笔大额交易
    chart_amount_distribution.png—— 交易金额区间分布
    chart_top_addresses.png      —— 转出金额 Top 10 地址

字体做了跨平台回退，避免在 Linux / macOS 上中文变方框。
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")  # 无界面环境也能出图

import matplotlib.pyplot as plt
from matplotlib import font_manager

from .analyzer import Transaction, bucket_summary

NAVY = "#1F3864"
BLUE = "#2E75B6"
TEAL = "#4ECDC4"
ORANGE = "#FFB347"
GRAY = "#7F7F7F"

_FONT_CANDIDATES = [
    "Microsoft YaHei", "SimHei", "Noto Sans CJK SC",
    "Source Han Sans SC", "PingFang SC", "WenQuanYi Zen Hei",
]


def setup_font() -> str | None:
    """挑选一个系统里存在的中文字体并注册到 matplotlib。"""
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in _FONT_CANDIDATES:
        if name in available:
            plt.rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
            plt.rcParams["axes.unicode_minus"] = False
            return name
    plt.rcParams["axes.unicode_minus"] = False
    return None


def _style_axes(ax, title: str, xlabel: str = "", ylabel: str = "") -> None:
    ax.set_title(title, fontsize=13, fontweight="bold", color=NAVY, pad=12)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=10, color=GRAY)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=10, color=GRAY)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CCCCCC")
    ax.spines["bottom"].set_color("#CCCCCC")
    ax.tick_params(colors=GRAY, labelsize=9)
    ax.grid(axis="y", linestyle="--", alpha=0.35, color="#DDDDDD")
    ax.set_axisbelow(True)


def plot_top_transactions(txs: list[Transaction], threshold_eth: float,
                          path: Path, top: int = 15) -> Path | None:
    """金额最大的若干笔交易（横向条形图，金额降序）。"""
    large = sorted((t for t in txs if float(t.value_eth) > threshold_eth),
                   key=lambda t: t.value_wei, reverse=True)[:top]
    if not large:
        return None

    labels = [f"{t.hash[:8]}…→{t.to_addr[:6]}…" for t in large][::-1]
    values = [float(t.value_eth) for t in large][::-1]

    fig, ax = plt.subplots(figsize=(9, max(3.2, 0.42 * len(large) + 1.4)))
    bars = ax.barh(labels, values, color=BLUE, height=0.62)
    bars[-1].set_color(NAVY)
    for bar, value in zip(bars, values):
        ax.text(bar.get_width() * 1.01, bar.get_y() + bar.get_height() / 2,
                f"{value:,.2f} ETH", va="center", fontsize=8.5, color=NAVY)
    ax.set_xlim(0, max(values) * 1.18)
    _style_axes(ax, f"金额 Top {len(large)} 大额交易（阈值 {threshold_eth:g} ETH）", "金额 (ETH)")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_amount_distribution(txs: list[Transaction], path: Path) -> Path:
    """各区间「笔数占比 vs 金额占比」对比图。

    链上数据的典型特征是极少数大额交易承载绝大部分金额，
    双指标并排比单看笔数更能说明问题。
    """
    rows = bucket_summary(txs)
    labels = [r["label"] for r in rows]
    count_share = [r["count_share"] for r in rows]
    amount_share = [r["amount_share"] for r in rows]

    x = range(len(labels))
    width = 0.34
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    bars1 = ax.bar([i - width / 2 for i in x], count_share, width,
                   label="笔数占比", color=TEAL)
    bars2 = ax.bar([i + width / 2 for i in x], amount_share, width,
                   label="金额占比", color=NAVY)

    for bars in (bars1, bars2):
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, height + 1.5,
                    f"{height:.1f}%", ha="center", va="bottom",
                    fontsize=9, color=GRAY)

    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 112)
    ax.legend(frameon=False, fontsize=9, loc="upper right")
    _style_axes(ax, "交易金额区间：笔数占比 vs 金额占比", "金额区间 (ETH)", "占比 (%)")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_top_addresses(top_out: list[dict[str, Any]], path: Path) -> Path | None:
    """转出金额 Top N 地址排行。"""
    if not top_out:
        return None
    shown = top_out[:10]
    labels = [f"{item['address'][:8]}…{item['address'][-4:]}" for item in shown][::-1]
    values = [float(item["amount_eth"]) for item in shown][::-1]

    fig, ax = plt.subplots(figsize=(8.6, max(3.0, 0.4 * len(shown) + 1.3)))
    bars = ax.barh(labels, values, color=TEAL, height=0.6)
    bars[-1].set_color(NAVY)
    for bar, value in zip(bars, values):
        ax.text(bar.get_width() * 1.01, bar.get_y() + bar.get_height() / 2,
                f"{value:,.2f}", va="center", fontsize=8.5, color=NAVY)
    ax.set_xlim(0, max(values) * 1.15)
    _style_axes(ax, "转出金额 Top 10 地址", "转出总额 (ETH)")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path

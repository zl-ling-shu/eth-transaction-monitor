# -*- coding: utf-8 -*-
"""交易解析与统计分析。

设计要点：
- 金额统一用 Decimal 计算，避免 float 在 wei → ETH 换算和累加时产生精度误差；
- 统计函数对空数据返回零值而不是抛异常（原脚本会出现除零崩溃）；
- 所有函数纯计算、不碰文件与网络，方便单元测试。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, getcontext
from typing import Any, Iterable

from .config import AMOUNT_BUCKETS, WEI_PER_ETH

# 链上金额最多 18 位小数，留足精度余量
getcontext().prec = 40

ZERO = Decimal("0")
WEI = Decimal(WEI_PER_ETH)
CONTRACT_CREATION = "（合约创建）"


@dataclass(frozen=True)
class Transaction:
    """一笔标准化后的交易。"""

    hash: str
    from_addr: str
    to_addr: str
    value_wei: int
    block: int
    timestamp: datetime

    @property
    def value_eth(self) -> Decimal:
        return Decimal(self.value_wei) / WEI

    @property
    def hour(self) -> int:
        return self.timestamp.hour


def build_transactions(raw_rows: Iterable[dict[str, Any]]) -> list[Transaction]:
    """把原始字典列表转为 Transaction 列表，跳过脏数据。"""
    txs: list[Transaction] = []
    for row in raw_rows:
        try:
            value_wei = int(row.get("value_wei", 0) or 0)
            ts = row.get("timestamp")
            stamp = (datetime.fromisoformat(ts) if isinstance(ts, str)
                     else datetime.now())
            from_addr = str(row.get("from") or "").strip().lower()
            to_addr = str(row.get("to") or "").strip().lower()
            txs.append(Transaction(
                hash=str(row.get("hash", "")),
                from_addr=from_addr or CONTRACT_CREATION,
                to_addr=to_addr or CONTRACT_CREATION,
                value_wei=max(value_wei, 0),
                block=int(row.get("block", 0) or 0),
                timestamp=stamp,
            ))
        except (TypeError, ValueError):
            continue
    return txs


def _percentile(sorted_values: list[Decimal], ratio: float) -> Decimal:
    """线性插值分位数（输入需已升序）。"""
    if not sorted_values:
        return ZERO
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * ratio
    low = int(pos)
    high = min(low + 1, len(sorted_values) - 1)
    frac = Decimal(str(pos - low))
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * frac


def summarize(txs: list[Transaction], threshold_eth: float) -> dict[str, Any]:
    """汇总统计：总量、大额笔数、金额分布指标。"""
    threshold = Decimal(str(threshold_eth))
    total_wei = sum((Decimal(t.value_wei) for t in txs), ZERO)
    large = [t for t in txs if t.value_eth > threshold]
    large_wei = sum((Decimal(t.value_wei) for t in large), ZERO)

    large_eth_sorted = sorted(t.value_eth for t in large)
    large_eth_sum = large_wei / WEI

    return {
        "total_tx": len(txs),
        "large_tx": len(large),
        "large_ratio": (len(large) / len(txs) * 100) if txs else 0.0,
        "total_eth": total_wei / WEI,
        "large_eth": large_eth_sum,
        "large_eth_share": (large_eth_sum / (total_wei / WEI) * 100) if total_wei else 0.0,
        "avg_eth": (large_eth_sum / len(large)) if large else ZERO,
        "median_eth": _percentile(large_eth_sorted, 0.5),
        "p95_eth": _percentile(large_eth_sorted, 0.95),
        "max_eth": large_eth_sorted[-1] if large_eth_sorted else ZERO,
        "threshold_eth": threshold,
    }


def top_addresses(txs: list[Transaction], n: int, direction: str = "out",
                  exclude: Iterable[str] = ()) -> list[dict[str, Any]]:
    """按转出 / 转入金额排行地址。

    direction = "out" 统计转出，direction = "in" 统计转入。
    """
    if direction not in {"out", "in"}:
        raise ValueError("direction 只能是 'out' 或 'in'")

    blocked = {a.lower() for a in exclude}
    buckets: dict[str, dict[str, Any]] = {}
    for tx in txs:
        addr = tx.from_addr if direction == "out" else tx.to_addr
        if not addr or addr.lower() in blocked:
            continue
        item = buckets.setdefault(addr, {"address": addr, "amount_wei": 0, "count": 0})
        item["amount_wei"] += tx.value_wei
        item["count"] += 1

    ranked = sorted(buckets.values(), key=lambda x: x["amount_wei"], reverse=True)
    return [
        {"address": item["address"],
         "amount_eth": Decimal(item["amount_wei"]) / WEI,
         "count": item["count"]}
        for item in ranked[:n]
    ]


def amount_buckets(txs: list[Transaction]) -> dict[str, int]:
    """按金额区间统计笔数，区间定义见 config.AMOUNT_BUCKETS。"""
    result = {label: 0 for label, _, _ in AMOUNT_BUCKETS}
    for tx in txs:
        amount = float(tx.value_eth)
        for label, low, high in AMOUNT_BUCKETS:
            if low <= amount < high:
                result[label] += 1
                break
    return result


def bucket_summary(txs: list[Transaction]) -> list[dict[str, Any]]:
    """各金额区间的笔数与金额双维度占比。

    用于回答「哪一档交易贡献了主要资金量」——链上数据通常是
    「极少数大额交易承载绝大多数金额」，这是风控优先级的直接依据。
    """
    counts = {label: 0 for label, _, _ in AMOUNT_BUCKETS}
    amounts = {label: 0 for label, _, _ in AMOUNT_BUCKETS}

    for tx in txs:
        amount = float(tx.value_eth)
        for label, low, high in AMOUNT_BUCKETS:
            if low <= amount < high:
                counts[label] += 1
                amounts[label] += tx.value_wei
                break

    total_count = sum(counts.values()) or 1
    total_wei = sum(amounts.values()) or 1

    return [
        {
            "label": label,
            "count": counts[label],
            "count_share": counts[label] / total_count * 100,
            "amount_eth": Decimal(amounts[label]) / WEI,
            "amount_share": amounts[label] / total_wei * 100,
        }
        for label, _, _ in AMOUNT_BUCKETS
    ]


def hourly_counts(txs: list[Transaction]) -> dict[int, int]:
    """按小时统计交易笔数（UTC）。"""
    counts = {h: 0 for h in range(24)}
    for tx in txs:
        counts[tx.hour] += 1
    return counts

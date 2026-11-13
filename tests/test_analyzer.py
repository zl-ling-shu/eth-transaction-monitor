# -*- coding: utf-8 -*-
"""analyzer 模块单元测试（不依赖网络与文件）。"""

import unittest
from datetime import datetime
from decimal import Decimal

from eth_monitor.analyzer import (Transaction, amount_buckets, bucket_summary,
                                  build_transactions, summarize, top_addresses)
from eth_monitor.config import WEI_PER_ETH

ADDR_A = "0x" + "a" * 40
ADDR_B = "0x" + "b" * 40
ADDR_C = "0x" + "c" * 40


def make_tx(value_eth, frm=ADDR_A, to=ADDR_B, block=1, hour=8):
    return Transaction(
        hash="0x" + "f" * 64,
        from_addr=frm,
        to_addr=to,
        value_wei=int(Decimal(str(value_eth)) * WEI_PER_ETH),
        block=block,
        timestamp=datetime(2026, 5, 5, hour, 0, 0),
    )


class TestUnitConversion(unittest.TestCase):
    def test_one_eth(self):
        tx = make_tx(1)
        self.assertEqual(tx.value_eth, Decimal("1"))

    def test_fractional_eth(self):
        tx = Transaction("0x1", ADDR_A, ADDR_B, WEI_PER_ETH // 2, 1,
                         datetime(2026, 5, 5))
        self.assertEqual(tx.value_eth, Decimal("0.5"))

    def test_decimal_keeps_precision(self):
        # 0.1 + 0.2 在 float 下是 0.30000000000000004，Decimal 不会
        tx = make_tx("0.1")
        total = tx.value_eth + make_tx("0.2").value_eth
        self.assertEqual(total, Decimal("0.3"))


class TestSummarize(unittest.TestCase):
    def test_counts_and_amounts(self):
        txs = [make_tx(10), make_tx(3), make_tx(6)]
        stats = summarize(txs, threshold_eth=5)
        self.assertEqual(stats["total_tx"], 3)
        self.assertEqual(stats["large_tx"], 2)
        self.assertEqual(stats["large_eth"], Decimal("16"))

    def test_threshold_is_strictly_greater(self):
        stats = summarize([make_tx(5)], threshold_eth=5)
        self.assertEqual(stats["large_tx"], 0)

    def test_empty_input_does_not_crash(self):
        """原脚本在此处会 ZeroDivisionError。"""
        stats = summarize([], threshold_eth=5)
        self.assertEqual(stats["total_tx"], 0)
        self.assertEqual(stats["avg_eth"], Decimal("0"))
        self.assertEqual(stats["large_ratio"], 0.0)

    def test_all_small_amounts(self):
        stats = summarize([make_tx(1), make_tx(2)], threshold_eth=5)
        self.assertEqual(stats["large_tx"], 0)
        self.assertEqual(stats["max_eth"], Decimal("0"))

    def test_large_share(self):
        stats = summarize([make_tx(10), make_tx(20)], threshold_eth=5)
        self.assertAlmostEqual(stats["large_eth_share"], 100.0, places=6)


class TestTopAddresses(unittest.TestCase):
    def test_aggregates_by_address(self):
        txs = [make_tx(10, frm=ADDR_A), make_tx(5, frm=ADDR_A), make_tx(20, frm=ADDR_B)]
        top = top_addresses(txs, n=2, direction="out")
        self.assertEqual(top[0]["address"], ADDR_B)
        self.assertEqual(top[0]["amount_eth"], Decimal("20"))
        self.assertEqual(top[1]["amount_eth"], Decimal("15"))
        self.assertEqual(top[1]["count"], 2)

    def test_direction_in(self):
        txs = [make_tx(7, to=ADDR_C)]
        top = top_addresses(txs, n=1, direction="in")
        self.assertEqual(top[0]["address"], ADDR_C)

    def test_empty_returns_empty_list(self):
        self.assertEqual(top_addresses([], n=3), [])

    def test_invalid_direction(self):
        with self.assertRaises(ValueError):
            top_addresses([], n=1, direction="sideways")


class TestBuckets(unittest.TestCase):
    def test_all_transactions_counted(self):
        txs = [make_tx(0), make_tx(1), make_tx(10), make_tx(30), make_tx(100)]
        buckets = amount_buckets(txs)
        self.assertEqual(sum(buckets.values()), len(txs))

    def test_boundary_values(self):
        buckets = amount_buckets([make_tx(5), make_tx(20), make_tx(50)])
        self.assertEqual(buckets["中额 (5–20)"], 1)
        self.assertEqual(buckets["大额 (20–50)"], 1)
        self.assertEqual(buckets["超大额 (≥50)"], 1)

    def test_bucket_summary_shares(self):
        txs = [make_tx(1), make_tx(1), make_tx(60)]
        rows = bucket_summary(txs)
        self.assertAlmostEqual(sum(r["count_share"] for r in rows), 100.0, places=6)
        self.assertAlmostEqual(sum(r["amount_share"] for r in rows), 100.0, places=6)
        # 1 笔 60 ETH 占金额的绝大部分
        top = [r for r in rows if r["label"].startswith("超大额")][0]
        self.assertGreater(top["amount_share"], 95)

    def test_bucket_summary_empty(self):
        rows = bucket_summary([])
        self.assertEqual(len(rows), 4)
        self.assertEqual(sum(r["count"] for r in rows), 0)


class TestBuildTransactions(unittest.TestCase):
    def test_normalizes_raw_rows(self):
        rows = [{"hash": "0x1", "from": ADDR_A.upper(), "to": None,
                 "value_wei": WEI_PER_ETH, "block": 9, "timestamp": "2026-05-05T08:00:00"}]
        txs = build_transactions(rows)
        self.assertEqual(len(txs), 1)
        self.assertEqual(txs[0].value_eth, Decimal("1"))
        self.assertEqual(txs[0].from_addr, ADDR_A.lower())
        self.assertEqual(txs[0].to_addr, "（合约创建）")

    def test_skips_dirty_rows(self):
        rows = [{"value_wei": "not-a-number"}, {"value_wei": 1, "block": "x"},
                {"value_wei": 0, "block": 1}]
        self.assertEqual(len(build_transactions(rows)), 1)


if __name__ == "__main__":
    unittest.main()

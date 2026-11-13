# -*- coding: utf-8 -*-
"""命令行入口：串联「取数 → 解析 → 分析 → 出报表」。"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

from . import __version__
from .analyzer import build_transactions, summarize, top_addresses
from .config import (DEFAULT_BLOCKS, DEFAULT_RPC_URLS, DEFAULT_THRESHOLD_ETH,
                     DEFAULT_TOP_N, Settings)
from .fetcher import load_sample, resolve_source
from .report import (build_address_frame, build_detail_frame, build_stats_frame,
                     write_excel)
from .visualize import (plot_amount_distribution, plot_top_addresses,
                        plot_top_transactions, setup_font)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PATH = PROJECT_ROOT / "data" / "sample_transactions.json"

logger = logging.getLogger("eth_monitor")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eth-monitor",
        description="以太坊链上大额交易监控与日报生成工具",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--blocks", type=int, default=DEFAULT_BLOCKS,
                        help="抓取最近多少个区块")
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD_ETH,
                        help="大额交易阈值（ETH）")
    parser.add_argument("--top", type=int, default=DEFAULT_TOP_N,
                        help="地址排行取前 N 名")
    parser.add_argument("--output-dir", type=Path, default=Path("output"),
                        help="报表输出目录")
    parser.add_argument("--rpc", default=DEFAULT_RPC_URLS[0],
                        help="以太坊 JSON-RPC 节点地址")
    parser.add_argument("--workers", type=int, default=8,
                        help="并发取数的线程数")
    parser.add_argument("--sample", action="store_true",
                        help="使用本地样例数据（不联网）")
    parser.add_argument("--from-json", type=Path, default=None,
                        help="从已抓取的交易快照重建报表（不联网，便于复现）")
    parser.add_argument("--no-charts", action="store_true",
                        help="只生成 Excel，不画图")
    parser.add_argument("--quiet", action="store_true", help="只输出最终结果")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _configure_logging(quiet: bool) -> None:
    logging.basicConfig(
        level=logging.WARNING if quiet else logging.INFO,
        format="%(message)s",
    )


def _print_summary(stats: dict, top_out: list[dict], top_in: list[dict],
                   threshold: float) -> None:
    """在控制台打印一份人看的摘要。"""
    print("\n" + "=" * 62)
    print("  以太坊大额交易监控 · 分析摘要")
    print("=" * 62)
    print(f"  交易总数            {stats['total_tx']:>10,} 笔")
    print(f"  大额交易 (> {threshold:g} ETH)   {stats['large_tx']:>10,} 笔"
          f"   占比 {stats['large_ratio']:.2f}%")
    print(f"  大额交易总额        {stats['large_eth']:>10,.2f} ETH"
          f"   占全量 {stats['large_eth_share']:.2f}%")
    print(f"  平均 / 中位 / P95   {stats['avg_eth']:>10,.2f} / "
          f"{stats['median_eth']:,.2f} / {stats['p95_eth']:,.2f} ETH")
    print(f"  单笔最大            {stats['max_eth']:>10,.2f} ETH")

    if top_out:
        print("\n  转出金额 Top 3")
        for rank, item in enumerate(top_out[:3], start=1):
            print(f"    {rank}. {item['address']}  {item['amount_eth']:,.2f} ETH"
                  f"  ({item['count']} 笔)")
    if top_in:
        print("\n  转入金额 Top 3")
        for rank, item in enumerate(top_in[:3], start=1):
            print(f"    {rank}. {item['address']}  {item['amount_eth']:,.2f} ETH"
                  f"  ({item['count']} 笔)")
    print("=" * 62 + "\n")


def run(settings: Settings) -> int:
    """执行一次完整流程，返回退出码。"""
    output_dir = settings.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1) 取数
    t0 = time.perf_counter()
    if settings.from_json:
        raw_rows = load_sample(settings.from_json)
        source = f"本地快照 {settings.from_json.name}"
    else:
        raw_rows, source = resolve_source(
            settings.use_sample,
            [settings.rpc_url] + [u for u in DEFAULT_RPC_URLS if u != settings.rpc_url],
            settings.blocks,
            SAMPLE_PATH,
            workers=settings.workers,
        )
        # 落地一份原始数据快照，便于离线复现与二次分析
        snapshot = output_dir / "raw_transactions.json"
        snapshot.write_text(json.dumps(
            {"source": source, "count": len(raw_rows), "transactions": raw_rows},
            ensure_ascii=False), encoding="utf-8")
    t_fetch = time.perf_counter() - t0

    # 2) 解析
    t0 = time.perf_counter()
    txs = build_transactions(raw_rows)
    t_parse = time.perf_counter() - t0
    if not txs:
        logger.error("没有可分析的交易数据，流程结束")
        return 1

    # 3) 分析
    t0 = time.perf_counter()
    stats = summarize(txs, settings.threshold_eth)
    top_out = top_addresses(txs, settings.top_n, "out")
    top_in = top_addresses(txs, settings.top_n, "in")
    top_out_chart = top_addresses(txs, max(settings.top_n, 10), "out")
    t_analyze = time.perf_counter() - t0

    # 4) 报表
    t0 = time.perf_counter()
    excel_path = write_excel(output_dir / "daily_report.xlsx", {
        "交易明细": build_detail_frame(txs, settings.threshold_eth),
        "统计汇总": build_stats_frame(stats, top_out, top_in),
        "地址排行": build_address_frame(top_out),
    })

    charts: list[Path] = []
    if settings.draw_charts:
        setup_font()
        docs_dir = settings.docs_dir
        charts = [p for p in (
            plot_top_transactions(txs, settings.threshold_eth,
                                  docs_dir / "chart_top_transactions.png"),
            plot_amount_distribution(txs, docs_dir / "chart_amount_distribution.png"),
            plot_top_addresses(top_out_chart, docs_dir / "chart_top_addresses.png"),
        ) if p]
    t_report = time.perf_counter() - t0

    # 5) 输出
    _print_summary(stats, top_out, top_in, settings.threshold_eth)
    print(f"  数据来源：{source}")
    print(f"  Excel：{excel_path}")
    for chart in charts:
        print(f"  图表：{chart}")

    if settings.benchmark:
        throughput = len(txs) / t_analyze if t_analyze else float("inf")
        print("\n  ── 性能 ──")
        print(f"  取数（{len(raw_rows):,} 笔原始交易）  {t_fetch:8.2f} s")
        print(f"  解析（{len(txs):,} 笔）              {t_parse:8.3f} s")
        print(f"  统计（{len(txs):,} 笔）              {t_analyze:8.3f} s"
              f"   （{throughput:,.0f} 笔/秒）")
        print(f"  报表 + 图表                 {t_report:8.2f} s")
        print(f"  合计                        {t_fetch + t_parse + t_analyze + t_report:8.2f} s")
    print()
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    _configure_logging(args.quiet)
    settings = Settings(
        blocks=args.blocks,
        threshold_eth=args.threshold,
        top_n=args.top,
        output_dir=args.output_dir,
        docs_dir=PROJECT_ROOT / "docs",
        rpc_url=args.rpc,
        workers=args.workers,
        from_json=args.from_json,
        use_sample=args.sample,
        draw_charts=not args.no_charts,
        benchmark=True,
    )
    try:
        return run(settings)
    except KeyboardInterrupt:
        logger.warning("已中断")
        return 130


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""链上数据获取模块。

两种数据来源：
1. 实时数据：通过 JSON-RPC 的 eth_getBlockByNumber（全额交易）拉取最近 N 个区块；
2. 离线数据：读取 data/sample_transactions.json，便于无网络环境复现与单元测试。

统一输出「原始交易字典」列表，字段为：
    hash / from / to / value_wei / block / timestamp
后续由 analyzer 转成 Transaction 对象。
"""

from __future__ import annotations

import itertools
import json
import logging
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

logger = logging.getLogger(__name__)


class RpcError(RuntimeError):
    """RPC 调用失败（网络异常 / 节点返回错误）。"""


def _post_json(url: str, payload: dict[str, Any], timeout: int = 20,
               retries: int = 3, backoff: float = 1.5) -> dict[str, Any]:
    """发送 JSON-RPC 请求，失败时按指数退避重试。"""
    body = json.dumps(payload).encode("utf-8")
    last_error: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "eth-transaction-monitor/1.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if "error" in data:
                raise RpcError(f"节点返回错误：{data['error']}")
            return data
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, RpcError) as exc:
            last_error = exc
            if attempt == retries:
                break
            wait = backoff ** attempt
            logger.warning("RPC 请求失败（第 %d/%d 次）：%s，%.1fs 后重试",
                           attempt, retries, exc, wait)
            time.sleep(wait)

    raise RpcError(f"RPC 调用失败：{last_error}") from last_error


class EthClient:
    """极简以太坊 JSON-RPC 客户端（仅实现本项目需要的方法）。"""

    def __init__(self, url: str) -> None:
        self.url = url
        self._counter = itertools.count(1)

    def _call(self, method: str, params: list[Any]) -> Any:
        # itertools.count 的 next() 在 CPython 下是原子的，多线程调用安全
        payload = {"jsonrpc": "2.0", "id": next(self._counter),
                   "method": method, "params": params}
        return _post_json(self.url, payload)["result"]

    def latest_block_number(self) -> int:
        return int(self._call("eth_blockNumber", []), 16)

    def get_block(self, number: int, full_transactions: bool = True) -> dict[str, Any]:
        block = self._call("eth_getBlockByNumber", [hex(number), full_transactions])
        if not block:
            raise RpcError(f"区块 {number} 返回为空")
        return block


def _normalize_block(block: dict[str, Any]) -> list[dict[str, Any]]:
    """把 JSON-RPC 的区块对象拍平成交易字典列表。"""
    block_number = int(block["number"], 16)
    ts = datetime.fromtimestamp(int(block["timestamp"], 16), tz=timezone.utc)
    rows = []
    for tx in block.get("transactions", []):
        rows.append({
            "hash": tx.get("hash", ""),
            "from": (tx.get("from") or "").lower(),
            "to": (tx.get("to") or "").lower(),
            "value_wei": int(tx.get("value", "0x0"), 16),
            "block": block_number,
            "timestamp": ts.isoformat(),
        })
    return rows


def fetch_transactions(client: EthClient, blocks: int,
                       pause: float = 0.05, workers: int = 8) -> list[dict[str, Any]]:
    """拉取最近 `blocks` 个区块的全部交易（含 0 值交易）。

    区块之间相互独立，用线程池并发请求；单线程串行时公共节点单次往返约 4s，
    8 并发后整体耗时下降到原来的 1/5 左右。返回结果按区块号升序排列，保证可复现。
    """
    latest = client.latest_block_number()
    start = max(latest - blocks + 1, 0)
    numbers = list(range(start, latest + 1))
    logger.info("拉取区块 %d – %d（共 %d 个，并发 %d）", start, latest, len(numbers), workers)

    results: dict[int, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(client.get_block, number): number for number in numbers}
        for future in as_completed(futures):
            number = futures[future]
            results[number] = future.result()
            if pause:
                time.sleep(pause / workers)

    rows: list[dict[str, Any]] = []
    for number in sorted(results):
        rows.extend(_normalize_block(results[number]))
    logger.info("共获取 %d 笔原始交易", len(rows))
    return rows


def load_sample(path: Path) -> list[dict[str, Any]]:
    """读取本地样例数据（结构同 fetch_transactions 的输出）。"""
    if not path.exists():
        raise FileNotFoundError(f"样例数据不存在：{path}")
    with path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    rows = payload["transactions"] if isinstance(payload, dict) else payload
    logger.info("已载入样例数据 %d 笔（%s）", len(rows), path)
    return rows


def resolve_source(use_sample: bool, rpc_urls: Iterable[str], blocks: int,
                   sample_path: Path, pause: float = 0.05,
                   workers: int = 8) -> tuple[list[dict[str, Any]], str]:
    """按配置选择数据源，返回 (交易列表, 数据源描述)。

    实时拉取失败时自动回退到样例数据，保证程序可在离线环境跑通。
    """
    if use_sample:
        return load_sample(sample_path), f"样例数据 {sample_path.name}"

    last_error: Exception | None = None
    for url in rpc_urls:
        try:
            rows = fetch_transactions(EthClient(url), blocks, pause=pause, workers=workers)
            return rows, f"实时链上数据（{url}）"
        except Exception as exc:  # noqa: BLE001 - 需要对任意网络异常做降级
            last_error = exc
            logger.warning("节点 %s 不可用：%s", url, exc)

    logger.warning("所有 RPC 节点均不可用（%s），回退到样例数据", last_error)
    return load_sample(sample_path), f"样例数据 {sample_path.name}（RPC 不可用）"

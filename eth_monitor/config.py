# -*- coding: utf-8 -*-
"""全局配置与常量。"""

from dataclasses import dataclass, field
from pathlib import Path

# 1 ETH = 10^18 wei
WEI_PER_ETH = 10 ** 18

# 免 API Key 的以太坊公共 RPC 节点（按顺序做故障转移）
DEFAULT_RPC_URLS = [
    "https://ethereum-rpc.publicnode.com",
    "https://rpc.ankr.com/eth",
    "https://cloudflare-eth.com",
]

DEFAULT_BLOCKS = 20
DEFAULT_THRESHOLD_ETH = 5.0
DEFAULT_TOP_N = 3

# 金额区间划分（ETH）
AMOUNT_BUCKETS = [
    ("小额 (0–5)", 0.0, 5.0),
    ("中额 (5–20)", 5.0, 20.0),
    ("大额 (20–50)", 20.0, 50.0),
    ("超大额 (≥50)", 50.0, float("inf")),
]


@dataclass
class Settings:
    """运行参数。

    由命令行参数构造，集中传给各模块，避免全局变量。
    """

    blocks: int = DEFAULT_BLOCKS
    threshold_eth: float = DEFAULT_THRESHOLD_ETH
    top_n: int = DEFAULT_TOP_N
    workers: int = 8
    output_dir: Path = field(default_factory=lambda: Path("output"))
    docs_dir: Path = field(default_factory=lambda: Path("docs"))
    rpc_url: str = DEFAULT_RPC_URLS[0]
    workers: int = 8
    from_json: Path | None = None
    use_sample: bool = False
    draw_charts: bool = True
    benchmark: bool = False

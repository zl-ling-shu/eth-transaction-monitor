# 以太坊大额交易监控与日报系统

> 一个自动化的链上数据分析工具：从以太坊节点拉取真实交易 → 筛选大额交易 → 统计与排名 → 一键产出 Excel 日报与可视化图表。

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-2.0%2B-150458?logo=pandas&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green.svg)
![CI](https://github.com/zl-ling-shu/eth-transaction-monitor/actions/workflows/ci.yml/badge.svg)

---

## 这个工具解决什么问题

链上风控、资金追踪的日常工作是「盯大额转账」。人工做法是打开区块浏览器，逐笔翻页、抄金额、算合计——一个区块 250 笔左右，看 200 个区块就是 5 万多笔，人工不可能完成。

这个工具把这套流程自动化：**指定区块数量 → 自动取数 → 自动筛选排序统计 → 直接交付 Excel 日报**。

## 一次真实运行的结果

以最近 200 个区块（约 40 分钟链上数据）为例：

| 指标 | 数值 |
| :--- | ---: |
| 处理交易总数 | **54,580 笔** |
| 大额交易（> 5 ETH） | 486 笔（占比 0.89%） |
| 大额交易总额 | 51,974.19 ETH（占全链金额 **95.77%**）|
| 单笔最大金额 | 4,985.43 ETH |
| 大额交易金额中位数 / P95 | 20.03 / 300.00 ETH |
| 端到端耗时 | **110 秒**（取数 99s + 分析 0.2s + 出报表 11s）|

> **一个可以落到业务上的结论**：0.89% 的大额交易承载了 95.77% 的转账金额，金额分布极度长尾。这意味着风控资源不该按「笔数」平均分配，而应按「金额」优先覆盖头部交易——这也正是本工具把阈值筛选放在流程第一步的原因。

## 效果预览

**金额 Top 15 的大额交易**

![大额交易排行](docs/chart_top_transactions.png)

**金额区间：笔数占比 vs 金额占比**

![金额区间分布](docs/chart_amount_distribution.png)

**转出金额 Top 10 地址**

![地址排行](docs/chart_top_addresses.png)

**Excel 日报（统计汇总页）**

![Excel 报表](docs/preview_excel.png)

## 功能特性

- **真实链上数据**：通过 JSON-RPC `eth_getBlockByNumber` 拉取区块全额交易，无需 API Key
- **并发取数**：区块之间用线程池并发请求，8 并发下取数耗时从 246s 降到 32s（60 个区块实测）
- **单位换算精确**：wei → ETH 全程使用 `Decimal`，避免浮点误差（`0.1 + 0.2 != 0.3` 这类问题）
- **多维度统计**：总量、大额笔数、金额占比、均值 / 中位数 / P95 分位、单笔最大
- **地址排行**：按转出 / 转入方向分别聚合，定位资金集中度最高的地址
- **三表 Excel 日报**：交易明细（全量、带筛选与冻结窗格）、统计汇总、地址排行
- **自动出图**：大额交易排行、区间分布对比、地址排行，中文字体跨平台回退
- **离线可复现**：`--sample` 用内置样例数据，`--from-json` 用已抓取快照重建报表
- **健壮性**：RPC 失败指数退避重试、多节点故障转移、无数据时降级到样例数据而不崩溃

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 跑真实链上数据（默认最近 20 个区块，阈值 5 ETH）
python main.py

# 3. 抓更多区块 + 自定义阈值 + 看性能数据
python main.py --blocks 200 --threshold 10 --benchmark

# 4. 离线演示（不联网，用内置样例数据）
python main.py --sample

# 5. 用已有快照重建报表（不重新取数）
python main.py --from-json output/raw_transactions.json
```

运行后在控制台输出分析摘要，并在 `output/` 生成 `daily_report.xlsx` 与原始数据快照，在 `docs/` 生成三张图表。

## 命令行参数

| 参数 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `--blocks` | 20 | 抓取最近多少个区块 |
| `--threshold` | 5.0 | 大额交易阈值（ETH）|
| `--top` | 3 | 地址排行取前 N 名 |
| `--output-dir` | `output` | 报表输出目录 |
| `--rpc` | publicnode | 以太坊 JSON-RPC 节点地址 |
| `--workers` | 8 | 并发取数线程数 |
| `--sample` | 关闭 | 使用内置样例数据，不联网 |
| `--from-json` | — | 从交易快照重建报表 |
| `--no-charts` | 关闭 | 只出 Excel，不画图 |
| `--benchmark` | 关闭 | 输出各阶段耗时与吞吐 |

## 输出物说明

`output/daily_report.xlsx` 包含三个工作表：

| 工作表 | 内容 |
| :--- | :--- |
| 交易明细 | 全部交易按金额降序，含时间、区块、哈希、收发地址、金额、是否大额 |
| 统计汇总 | 10 项核心指标 + 转出 / 转入 Top 3 地址 |
| 地址排行 | 转出金额前 N 名地址及其笔数 |

`output/raw_transactions.json` 是本次抓取的原始交易快照，可用于复现与二次分析。

## 数据来源

- 通过以太坊公共 JSON-RPC 节点（`ethereum-rpc.publicnode.com` 等）读取链上公开数据
- 不依赖任何付费 API Key，也不需要私钥或签名，**只读公开数据**
- 单个公共节点可能限流，程序内置多节点故障转移与指数退避重试

## 项目结构

```
eth-transaction-monitor/
├── main.py                    # 入口
├── eth_monitor/
│   ├── config.py              # 参数、常量、金额区间定义
│   ├── fetcher.py             # JSON-RPC 取数、并发、重试、样例数据
│   ├── analyzer.py            # 单位换算、统计、排行、区间分布
│   ├── report.py              # Excel 三表生成与排版
│   ├── visualize.py           # 三张图与中文字体回退
│   └── cli.py                 # 命令行编排与耗时统计
├── data/sample_transactions.json   # 离线样例数据（模拟数据，非真实链上数据）
├── tests/test_analyzer.py     # 18 个单元测试
├── docs/                      # README 用图
└── output/                    # 运行产物（已 gitignore）
```

## 设计要点

1. **分层**：取数 / 解析 / 统计 / 呈现四层解耦，统计层不碰网络和文件，因此可以纯函数式地做单元测试。
2. **精度**：`wei` 以 `int` 保存，换算用 `Decimal`，累加也在 `Decimal` 上做，最后出报表才转 `float` 展示。
3. **空数据安全**：原型的写法在「无大额交易」时会出现 `ZeroDivisionError`，现版本所有统计函数对空输入返回 0 而不是抛异常，并有对应测试覆盖。
4. **并发**：公共节点单次请求约 2–4s，串行抓 200 个区块要 10 分钟；区块之间无依赖，用 `ThreadPoolExecutor` 并发后降到 1.5 分钟。
5. **可复现**：抓完即时落盘快照，配合 `--from-json` 可以在不联网的情况下重跑同一份数据，方便对比改动效果。

## 实测性能

200 个区块、54,580 笔交易（Windows / Python 3.12 / 8 并发）：

```
取数（54,580 笔原始交易）    98.92 s
解析（54,580 笔）                 0.115 s
统计（54,580 笔）                 0.072 s   （754,358 笔/秒）
报表 + 图表                    11.38 s
合计                          110.49 s
```

统计环节吞吐约 75 万笔/秒；耗时大头在 RPC 网络往返和 Excel 写入（5.4 万行）。

## 测试

```bash
python -m unittest discover -s tests -v
```

18 个用例覆盖：单位换算精度、阈值边界（严格大于）、空数据不崩溃、地址聚合与排序、区间划分与占比、脏数据过滤。CI 在 Python 3.10 / 3.12 上跑测试并用样例数据做一次端到端冒烟。

## 已知限制与后续计划

- [ ] 目前只看 ETH 原生转账，未覆盖 ERC-20（USDT/USDC）代币转账，而后者笔数占比更高
- [ ] 地址只做金额聚合，未做标签（交易所 / 混币器 / 合约）识别
- [ ] 尚未做历史数据持久化，无法做跨日趋势对比
- [ ] 计划接入 SQLite 落库，用 SQL 做多维查询，替代内存聚合

## License

[MIT](LICENSE) © 2026 郑乐书

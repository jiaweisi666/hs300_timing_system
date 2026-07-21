# 沪深300择时交易系统

> 基于三层状态机的沪深300 ETF（510300）趋势跟踪择时策略 | 纯样本外验证 | 量化求职作品

[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://www.python.org/)
[![DuckDB](https://img.shields.io/badge/Database-DuckDB-yellow.svg)](https://duckdb.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## 策略概览

本系统构建了一套**端到端的量化择时流水线**，覆盖数据采集 → 特征工程 → 状态识别 → 信号生成 → 回测仿真 → 绩效归因的完整链路。

核心思路：通过**均线系统 + 波动率 + 回撤**三类因子，将市场划分为三种状态，在不同状态下执行差异化的仓位管理和风控策略。

```
                    市场状态机

    ┌─────────┐    条件恶化    ┌──────────┐
    │   UP    │ ────────────→ │ NEUTRAL  │
    │ 2~4 单位 │ ←──────────── │  1 单位   │
    └────┬────┘   条件恢复     └────┬─────┘
         │                         │
         │  触发风控                 │ 触发风控
         ↓                         ↓
    ┌──────────────────────────────────┐
    │           RISK_OFF               │
    │           空仓观望                │
    └──────────────────────────────────┘
```

## 回测绩效（2021-2023 样本外验证集）

| 指标 | 策略 | 买入持有 | 超额 |
|------|------|----------|------|
| 累计收益 | -13.51% | -34.87% | **+21.36%** |
| 年化收益 | -2.48% | -7.15% | **+4.67%** |
| 最大回撤 | -17.49% | -43.22% | **-59.5%** |
| 年化波动率 | 3.93% | 12.52% | **-68.6%** |
| 交易次数 | 17 笔 | -- | -- |

> 策略在2021-2023年A股熊市中，回撤控制显著优于买入持有，超额收益 +21.36%。

### 回测图表

<p align="center">
  <img src="outputs/charts/综合交易图表.png" width="85%" alt="综合交易图表">
</p>

<p align="center">
  <img src="outputs/charts/状态分布.png" width="50%" alt="状态分布">
</p>

## 核心规则

### 状态判定（State Engine）

| 状态 | 判定条件 | 条件数要求 |
|------|---------|-----------|
| **UP（上升）** | close > MA120, MA20 > MA60, ret20 > 0, dd60 > -8%, hv20 < hv60 × 1.2 | ≥ 3 项 |
| **RISK_OFF（避险）** | close < MA120, MA20 < MA60, ret20 < -3%, dd60 ≤ -10% | ≥ 2 项 |
| **NEUTRAL（中性）** | 不满足以上两者 | -- |

### 交易规则

| 动作 | 触发条件 | 仓位 |
|------|---------|------|
| 开仓 | UP 状态 + 突破前20日最高价 + 成交量放大 | 1 单位 |
| 试错 | NEUTRAL 状态 + 突破前20日最高价 + close > MA60 | 1 单位 |
| 加仓 | UP 状态 + 价格高于上次成交价 + 1.2×ATR | 每次 +1 单位（≤ 4 单位） |
| 止损 | close ≤ avg_cost - 1.2×ATR | 全部清仓 |
| 止盈 | close ≤ 最高收盘价 - 3.0×ATR | 全部清仓 |
| 状态退出 | 市场进入 RISK_OFF | 全部清仓 |
| 降级 | UP → NEUTRAL | 减仓至 1 单位 |

### 风控体系

- **单笔风险**：净值的 1%（波动率自适应仓位）
- **最大仓位**：4 个单位
- **执行时序**：T 日收盘生成信号，T+1 日开盘成交
- **成本建模**：佣金 0.03% + 滑点 0.02%

## 系统架构

```
hs300_timing_system_src/
│
├── data_layer/          数据层
│   ├── fetch_index_data.py     # 沪深300指数数据采集（baostock）
│   ├── fetch_etf_data.py       # ETF行情数据采集（akshare / 新浪）
│   ├── validate_raw_data.py    # 原始数据质量校验
│   ├── clean_market_data.py    # 数据清洗与交易日对齐
│   ├── feature_builder.py      # 技术指标计算（MA/ATR/波动率/回撤）
│   ├── duckdb_store.py         # DuckDB 读写封装
│   └── data_pipeline.py        # 数据全流程编排
│
├── strategy_layer/      策略层
│   ├── factor_library.py       # 因子统一封装
│   ├── state_engine.py         # 三层状态机判定
│   ├── entry_rules.py          # 入场规则（突破+成交量放大）
│   ├── exit_rules.py           # 出场规则（止损/止盈/状态退出）
│   ├── position_sizer.py       # 仓位管理（波动率自适应）
│   ├── signal_engine.py        # 信号合并与冲突处理
│   └── strategy_runner.py      # 策略主入口（逐日执行）
│
├── backtest_layer/      回测层
│   ├── backtest_engine.py      # 逐日回测引擎
│   ├── broker_simulator.py     # 券商仿真（佣金+滑点+整手约束）
│   ├── trade_book.py           # 持仓/现金/成本跟踪
│   ├── param_searcher.py       # 网格参数搜索
│   ├── walk_forward.py         # Walk-Forward 滚动验证
│   └── dataset_splitter.py     # 时序数据集切分
│
├── ascribe_layer/       归因分析层
│   ├── performance_metrics.py  # 绩效指标计算
│   ├── risk_metrics.py         # 风险指标计算
│   ├── attribution_analysis.py # 收益/回撤归因
│   ├── chart_builder.py        # 可视化图表生成
│   ├── report_builder.py       # Markdown 报告生成
│   └── export_results.py       # 结果导出（CSV + 图表）
│
├── config/              配置管理
│   ├── default_config.py       # 默认配置聚合
│   ├── path_config.py          # 路径配置
│   ├── data_config.py          # 数据配置
│   ├── strategy_config.py      # 策略参数配置
│   └── backtest_config.py      # 回测参数配置
│
├── run/                 运行入口
│   ├── run_data_pipeline.py    # 数据流程
│   ├── run_backtest.py         # 回测流程
│   └── run_report.py           # 报告流程
│
├── tests/               单元测试
├── outputs/             输出成果
│   ├── charts/                 # 图表（PNG）
│   ├── reports/                # 策略研究报告
│   ├── tables/                 # 绩效表格（CSV）
│   └── trades/                 # 逐笔交易明细
│
├── main.py              端到端主流程入口
└── requirements.txt     依赖清单
```

## 防过拟合设计

| 措施 | 说明 |
|------|------|
| 时间序列切分 | 前 3 年训练（2018-2020），后 3 年纯样本外验证（2021-2023） |
| Walk-Forward | 训练集内部滚动窗口检验参数时间稳定性 |
| 小参数空间 | 规则驱动策略，核心搜索维度仅 3 组 |
| 最少交易约束 | 参数组合交易次数 < 10 笔直接淘汰 |
| T+1 执行 | 信号与执行日严格分离，杜绝前视偏差 |

## 技术栈

- **语言**：Python 3.12+
- **数据库**：DuckDB（列式存储，大数据量高效读写）
- **数据源**：Baostock（指数行情）、Akshare（ETF 行情）
- **科学计算**：Pandas、NumPy
- **可视化**：Matplotlib
- **测试**：Pytest

## 快速开始

```powershell
# 1. 克隆仓库
git clone https://github.com/jiaweisi666/hs300_timing_system.git
cd hs300_timing_system

# 2. 创建虚拟环境
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. 安装依赖
python -m pip install -r requirements.txt
python -m pip install -e .

# 4. 运行完整回测
python main.py

# 5. 查看输出
# 图表 → outputs/charts/
# 报告 → outputs/reports/策略研究报告.md
```

## 详细报告

完整的策略研究分析见 [策略研究报告](outputs/reports/策略研究报告.md)

## License

MIT

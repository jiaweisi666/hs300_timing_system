-- 版本：v1.0
-- 最后更新：2026-07-19
-- 对应伪代码路径：pseudocode/hs300_timing_system/database/views.md
-- 文件功能定位：定义策略输入视图、回测输入视图和归因分析视图，降低跨层查询复杂度。

-- 步骤1.1 提取标准化指数表和ETF表。
-- 步骤1.2 按交易日合并特征、状态和突破通道字段。
CREATE OR REPLACE VIEW vw_strategy_input AS
SELECT
    feature.trade_date,
    index_clean.open AS index_open,
    index_clean.high AS index_high,
    index_clean.low AS index_low,
    index_clean.close AS index_close,
    etf_clean.open,
    etf_clean.high,
    etf_clean.low,
    etf_clean.close,
    feature.index_ma20,
    feature.index_ma60,
    feature.index_ma120,
    feature.index_ret20,
    feature.index_dd60,
    feature.index_hv20,
    feature.index_hv60,
    feature.etf_atr20,
    feature.etf_hh20,
    feature.etf_ll10,
    state.state_name
FROM features_daily AS feature
INNER JOIN index_daily_clean AS index_clean ON feature.trade_date = index_clean.trade_date
INNER JOIN etf_daily_clean AS etf_clean ON feature.trade_date = etf_clean.trade_date
LEFT JOIN states_daily AS state ON feature.trade_date = state.trade_date;

-- 步骤2.1 按执行日期连接目标仓位、开盘价、成交结果和持仓结果。
-- 步骤2.2 形成回测层可直接消费的连续时序视图。
CREATE OR REPLACE VIEW vw_backtest_input AS
SELECT
    target.trade_date,
    target.execution_date,
    target.target_units,
    target.target_shares,
    target.position_ratio,
    target.action_type,
    etf_clean.open,
    etf_clean.high,
    etf_clean.low,
    etf_clean.close,
    broker.trade_price,
    broker.trade_shares,
    broker.commission,
    broker.slippage,
    position.position_units,
    position.position_shares,
    position.avg_cost,
    nav.nav
FROM target_positions_daily AS target
LEFT JOIN etf_daily_clean AS etf_clean ON target.execution_date = etf_clean.trade_date
LEFT JOIN broker_trades AS broker ON target.trade_date = broker.trade_date
LEFT JOIN positions_daily AS position ON target.trade_date = position.trade_date
LEFT JOIN nav_daily AS nav ON target.trade_date = nav.trade_date;

-- 步骤3.1 连接净值、回撤、市场状态、交易动作和收益分解结果。
-- 步骤3.2 形成图表和报告可直接读取的统一视图。
CREATE OR REPLACE VIEW vw_attribution_input AS
SELECT
    nav.trade_date,
    nav.nav,
    nav.daily_return,
    nav.cumulative_return,
    nav.drawdown,
    state.state_name,
    signal.action_type,
    signal.reason_code,
    attribution.attribution_type,
    attribution.attribution_key,
    attribution.contribution_value
FROM nav_daily AS nav
LEFT JOIN states_daily AS state ON nav.trade_date = state.trade_date
LEFT JOIN signals_daily AS signal ON nav.trade_date = signal.trade_date
LEFT JOIN attribution_results AS attribution ON signal.reason_code = attribution.attribution_key;

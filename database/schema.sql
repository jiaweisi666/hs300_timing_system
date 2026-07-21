-- 版本：v1.0
-- 最后更新：2026-07-19
-- 对应伪代码路径：pseudocode/hs300_timing_system/database/schema.md
-- 文件功能定位：定义项目数据库中的表结构、字段口径、主键规则和初始化建表顺序。

-- 步骤1.1 定义指数原始表与ETF原始表的字段和主键。
CREATE TABLE IF NOT EXISTS index_daily (
    trade_date DATE PRIMARY KEY,
    open DOUBLE,
    high DOUBLE,
    low DOUBLE,
    close DOUBLE,
    volume DOUBLE,
    amount DOUBLE,
    source_name VARCHAR,
    batch_id VARCHAR,
    updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS etf_daily (
    trade_date DATE PRIMARY KEY,
    open DOUBLE,
    high DOUBLE,
    low DOUBLE,
    close DOUBLE,
    volume DOUBLE,
    amount DOUBLE,
    source_name VARCHAR,
    batch_id VARCHAR,
    updated_at TIMESTAMP
);

-- 步骤1.2 定义辅助数据表的字段和时间口径。
CREATE TABLE IF NOT EXISTS auxiliary_daily (
    trade_date DATE,
    data_category VARCHAR,
    data_key VARCHAR,
    data_value VARCHAR,
    source_name VARCHAR,
    batch_id VARCHAR,
    updated_at TIMESTAMP,
    PRIMARY KEY (trade_date, data_category, data_key)
);

-- 步骤2.1 定义清洗后行情表的字段。
CREATE TABLE IF NOT EXISTS index_daily_clean (
    trade_date DATE PRIMARY KEY,
    open DOUBLE,
    high DOUBLE,
    low DOUBLE,
    close DOUBLE,
    volume DOUBLE,
    amount DOUBLE,
    is_valid BOOLEAN,
    updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS etf_daily_clean (
    trade_date DATE PRIMARY KEY,
    open DOUBLE,
    high DOUBLE,
    low DOUBLE,
    close DOUBLE,
    volume DOUBLE,
    amount DOUBLE,
    is_valid BOOLEAN,
    updated_at TIMESTAMP
);

-- 步骤2.2 定义特征表、状态表、信号表和目标仓位表的字段。
CREATE TABLE IF NOT EXISTS features_daily (
    trade_date DATE PRIMARY KEY,
    index_ma20 DOUBLE,
    index_ma60 DOUBLE,
    index_ma120 DOUBLE,
    index_ret20 DOUBLE,
    index_dd60 DOUBLE,
    index_hv20 DOUBLE,
    index_hv60 DOUBLE,
    etf_atr20 DOUBLE,
    etf_hh20 DOUBLE,
    etf_ll10 DOUBLE,
    updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS states_daily (
    trade_date DATE PRIMARY KEY,
    state_name VARCHAR,
    state_source VARCHAR,
    previous_state_name VARCHAR,
    updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS signals_daily (
    trade_date DATE,
    signal_type VARCHAR,
    action_type VARCHAR,
    target_units INTEGER,
    reason_code VARCHAR,
    execution_date DATE,
    updated_at TIMESTAMP,
    PRIMARY KEY (trade_date, signal_type)
);

CREATE TABLE IF NOT EXISTS target_positions_daily (
    trade_date DATE PRIMARY KEY,
    target_units INTEGER,
    target_shares BIGINT,
    position_ratio DOUBLE,
    action_type VARCHAR,
    execution_date DATE,
    updated_at TIMESTAMP
);

-- 步骤3.1 定义成交表、交易记录表、持仓明细表和净值表。
CREATE TABLE IF NOT EXISTS broker_trades (
    trade_date DATE,
    execution_date DATE,
    action_type VARCHAR,
    side_name VARCHAR,
    trade_price DOUBLE,
    trade_shares BIGINT,
    commission DOUBLE,
    slippage DOUBLE,
    updated_at TIMESTAMP,
    PRIMARY KEY (trade_date, execution_date, action_type)
);

CREATE TABLE IF NOT EXISTS trade_book (
    trade_date DATE,
    execution_date DATE,
    action_type VARCHAR,
    trade_price DOUBLE,
    trade_shares BIGINT,
    avg_cost DOUBLE,
    realized_pnl DOUBLE,
    updated_at TIMESTAMP,
    PRIMARY KEY (trade_date, execution_date, action_type)
);

CREATE TABLE IF NOT EXISTS positions_daily (
    trade_date DATE PRIMARY KEY,
    position_units INTEGER,
    position_shares BIGINT,
    avg_cost DOUBLE,
    market_value DOUBLE,
    cash_balance DOUBLE,
    updated_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS nav_daily (
    trade_date DATE PRIMARY KEY,
    nav DOUBLE,
    total_asset DOUBLE,
    daily_return DOUBLE,
    cumulative_return DOUBLE,
    drawdown DOUBLE,
    updated_at TIMESTAMP
);

-- 步骤3.2 定义参数搜索表、滚动验证表和结果摘要表。
CREATE TABLE IF NOT EXISTS param_search_results (
    run_id VARCHAR,
    param_name VARCHAR,
    param_value VARCHAR,
    metric_name VARCHAR,
    metric_value DOUBLE,
    updated_at TIMESTAMP,
    PRIMARY KEY (run_id, param_name, metric_name)
);

CREATE TABLE IF NOT EXISTS walk_forward_results (
    run_id VARCHAR,
    train_start_date DATE,
    train_end_date DATE,
    valid_start_date DATE,
    valid_end_date DATE,
    nav DOUBLE,
    max_drawdown DOUBLE,
    updated_at TIMESTAMP,
    PRIMARY KEY (run_id, valid_start_date, valid_end_date)
);

-- 步骤4.1 定义绩效表、风险表、归因表和报告索引表。
CREATE TABLE IF NOT EXISTS performance_metrics (
    run_id VARCHAR,
    metric_name VARCHAR,
    metric_value DOUBLE,
    updated_at TIMESTAMP,
    PRIMARY KEY (run_id, metric_name)
);

CREATE TABLE IF NOT EXISTS risk_metrics (
    run_id VARCHAR,
    metric_name VARCHAR,
    metric_value DOUBLE,
    updated_at TIMESTAMP,
    PRIMARY KEY (run_id, metric_name)
);

CREATE TABLE IF NOT EXISTS attribution_results (
    run_id VARCHAR,
    attribution_type VARCHAR,
    attribution_key VARCHAR,
    contribution_value DOUBLE,
    updated_at TIMESTAMP,
    PRIMARY KEY (run_id, attribution_type, attribution_key)
);

-- 步骤4.2 为后续视图和报告模块提供稳定字段基础。
CREATE TABLE IF NOT EXISTS report_index (
    run_id VARCHAR PRIMARY KEY,
    report_path VARCHAR,
    report_name VARCHAR,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

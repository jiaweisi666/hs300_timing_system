from __future__ import annotations

from pathlib import Path
from typing import Any

from hs300_timing_system_src.config.backtest_config import BacktestConfigBuilder
from hs300_timing_system_src.config.data_config import DataConfigBuilder
from hs300_timing_system_src.config.logging_config import LoggingConfigBuilder
from hs300_timing_system_src.config.path_config import PathConfigBuilder
from hs300_timing_system_src.config.strategy_config import StrategyConfigBuilder


def build_default_config(project_root: str | None = None) -> dict[str, Any]:
    """
    Build a complete default runtime configuration for the project.

    The returned dictionary can be passed directly into the run entry modules.
    """

    root_path = Path(project_root).resolve() if project_root else Path(__file__).resolve().parents[1]

    path_config = PathConfigBuilder().build_path_config(
        project_root=str(root_path),
        directory_rules={
            "config_dir": "config",
            "database_dir": "database",
            "data_layer_dir": "data_layer",
            "strategy_layer_dir": "strategy_layer",
            "backtest_layer_dir": "backtest_layer",
            "ascribe_layer_dir": "ascribe_layer",
            "run_dir": "run",
            "tests_dir": "tests",
        },
        output_rules={
            "output_dir": "outputs",
            "log_dir": "outputs/logs",
            "table_dir": "outputs/tables",
            "chart_dir": "outputs/charts",
            "trade_dir": "outputs/trades",
            "report_dir": "outputs/reports",
        },
    )
    path_config["paths"]["database_path"] = str(root_path / "database" / "hs300_timing_system_src.duckdb")
    path_config["paths"]["db_path"] = path_config["paths"]["database_path"]

    data_config = DataConfigBuilder().build_data_config(
        market_definition={
            "index_code": "000300",
            "etf_code": "510300",
        },
        field_whitelist={
            "market_fields": [
                "trade_date",
                "open",
                "high",
                "low",
                "close",
                "volume",
                "amount",
            ],
            "auxiliary_fields": [
                "weight",
                "industry_name",
                "component_code",
            ],
        },
        time_range={
            "start_date": "2014-01-01",
            "end_date": "2026-12-31",
            "full_update": True,
            "incremental_update": True,
        },
        auxiliary_switches={
            "categories": [
                "index_members",
                "index_weights",
                "industry_mapping",
            ]
        },
    )
    data_config.update(
        {
            "database_path": path_config["paths"]["database_path"],
            "validation_rules": {
                "required_fields": data_config["field_whitelist"]["market_fields"],
            },
            "clean_rules": {
                "fill_missing": False,
                "drop_duplicates": True,
                "sort_by_trade_date": True,
            },
            "repair_permissions": {
                "fill_missing": False,
                "clip_negative_prices": False,
            },
            "feature_config": {
                "ma_fast": 20,
                "ma_mid": 60,
                "ma_long": 120,
                "breakout_window": 20,
                "exit_window": 10,
                "atr_window": 20,
            },
        }
    )

    strategy_config = StrategyConfigBuilder().build_strategy_config(
        state_config={
            "ma_mid": 60,
            "ma_long": 120,
            "up_return_threshold": 0.03,
            "risk_drawdown_threshold": -0.08,
            "risk_volatility_threshold": 0.03,
        },
        trade_config={
            "breakout_window": 20,
            "exit_window": 10,
            "atr_window": 20,
            "add_unit_gap": 1.2,
        },
        position_config={
            "risk_budget": 0.01,
            "max_units": 4,
            "capital_limit": 1.0,
        },
        exit_config={
            "hard_stop_multiple": 1.2,
            "trail_stop_multiple": 3.0,
            "force_exit_on_risk_off": True,
        },
    )

    backtest_config = BacktestConfigBuilder().build_backtest_config(
        capital_config={
            "initial_capital": 1_000_000.0,
            "allow_full_position": True,
            "allow_margin": False,
        },
        cost_config={
            "commission": 0.0003,
            "slippage": 0.0002,
            "lot_size": 100,
        },
        sample_config={
            "train_years": 6,
            "valid_years": 2,
            "rolling_step_years": 1,
        },
        search_config={
            "breakout_window": [10, 20, 30],
        },
    )

    logging_config = LoggingConfigBuilder().build_logging_config(
        level_config={
            "debug": "debug",
            "info": "info",
            "warning": "warning",
            "error": "error",
        },
        format_config={
            "time_format": "%Y-%m-%d %H:%M:%S",
            "message_format": "[{asctime}] [{levelname}] [{module}] {message}",
        },
        output_config={
            "log_dir": path_config["paths"]["log_dir"],
            "fallback_log_dir": str(root_path / "outputs" / "fallback_logs"),
            "console_enabled": True,
        },
        event_whitelist={
            "data_pipeline": "data_pipeline",
            "strategy_debug": "strategy_debug",
            "backtest": "backtest",
            "report": "report",
        },
    )

    return {
        "project_name": "hs300_timing_system_src",
        "version": "v1.0",
        "path_config": path_config,
        "data_config": data_config,
        "strategy_config": strategy_config,
        "backtest_config": backtest_config,
        "logging_config": logging_config,
        "account_context": {
            "cash_balance": backtest_config["capital_config"]["initial_capital"],
            "net_asset": backtest_config["capital_config"]["initial_capital"],
            "initial_capital": backtest_config["capital_config"]["initial_capital"],
            "position_units": 0,
            "position_shares": 0,
        },
        "performance_config": {
            "annual_trading_days": 252,
        },
        "risk_config": {
            "risk_free_rate": 0.02,
        },
        "report_template": {
            "title": "HS300 Timing System Src Report",
            "author": "default",
        },
    }


def load_default_config(project_root: str | None = None) -> dict[str, Any]:
    """Alias for build_default_config."""

    return build_default_config(project_root=project_root)

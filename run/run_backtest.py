# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：作为回测执行入口，完成样本切分、参数搜索、交易仿真、净值生成和结果入库。

from __future__ import annotations

from typing import Any


def run_backtest(run_config: dict[str, Any], strategy_input_df: Any, strategy_context: dict[str, Any], output_context: dict[str, Any]) -> dict[str, Any]:
    """
    功能：
        作为回测执行入口，完成样本切分、参数搜索、交易仿真、净值生成和结果入库。
    """
    from hs300_timing_system_src.backtest_layer.backtest_engine import BacktestEngine
    from hs300_timing_system_src.backtest_layer.dataset_splitter import DatasetSplitter
    from hs300_timing_system_src.backtest_layer.param_searcher import ParamSearcher
    from hs300_timing_system_src.strategy_layer.strategy_runner import StrategyRunner

    # 步骤1.1 加载回测配置、路径配置和日志配置。
    # 步骤1.2 读取策略输入数据并校验样本完整性。
    split_result = DatasetSplitter().split_dataset(strategy_input_df, run_config["backtest_config"]["sample_config"], {"date_field": "trade_date"}, "固定")
    # 步骤2.1 调用样本切分模块生成训练集和验证集。
    # 步骤2.2 在训练集内执行参数搜索。
    # 步骤2.3 必要时执行滚动验证流程。
    search_result = ParamSearcher().search_parameters(split_result["train_df"], run_config["backtest_config"]["search_config"], {"score_field": "cumulative_return"}, run_config["backtest_config"]["cost_config"])
    # 步骤3.1 调用策略层主入口生成目标仓位。
    # 步骤3.2 调用交易仿真器和交易记录簿完成成交与持仓更新。
    strategy_result = StrategyRunner().run_strategy(split_result["valid_df"], run_config["strategy_config"], run_config["account_context"], output_context)
    # 步骤4.1 调用回测引擎生成每日净值和资金曲线。
    # 步骤4.2 同步保存交易记录和持仓明细。
    backtest_result = BacktestEngine().run_backtest(strategy_result["strategy_df"], strategy_context["etf_df"], strategy_context.get("trade_result_df"), run_config["backtest_config"])
    # 步骤5.1 将回测结果写入数据库与输出目录。
    # 步骤5.2 输出回测摘要，供解释归因层直接复用。
    return {"split_result": split_result, "search_result": search_result, "strategy_result": strategy_result, "backtest_result": backtest_result}


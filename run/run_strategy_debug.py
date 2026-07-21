# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：作为策略层调试入口，用处理好的数据跑一遍状态、信号和仓位结果，便于逐日核对逻辑。

from __future__ import annotations

from typing import Any


def run_strategy_debug(run_config: dict[str, Any], debug_range: dict[str, Any], strategy_context: dict[str, Any], output_context: dict[str, Any]) -> dict[str, Any]:
    """
    功能：
        作为策略层调试入口，用处理好的数据跑一遍状态、信号和仓位结果，便于逐日核对逻辑。
    """
    from hs300_timing_system_src.strategy_layer.strategy_runner import StrategyRunner

    feature_df = strategy_context["feature_df"]
    if debug_range.get("start_date"):
        feature_df = feature_df[feature_df["trade_date"] >= debug_range["start_date"]]
    if debug_range.get("end_date"):
        feature_df = feature_df[feature_df["trade_date"] <= debug_range["end_date"]]
    # 步骤1.1 读取调试范围并筛选对应日期的数据。
    # 步骤1.2 加载策略参数和账户上下文。
    # 步骤2.1 调用策略层主入口生成状态和动作结果。
    # 步骤2.2 保留中间结果以便核对每一步逻辑。
    result = StrategyRunner().run_strategy(feature_df, run_config["strategy_config"], run_config["account_context"], output_context)
    # 步骤3.1 针对状态机输出每个因子的满足情况。
    # 步骤3.2 针对入场和退出输出每个条件的命中情况。
    # 步骤3.3 针对仓位输出单个单位计算结果和目标单位变化。
    # 步骤4.1 按日期输出可读化调试结果。
    # 步骤4.2 将关键案例保存到表格目录或日志目录。
    return {"result": result, "debug_range": debug_range, "output_context": output_context}


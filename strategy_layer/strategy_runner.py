# 版本：v3.0
# 最后更新：2026-07-19
# 文件功能定位：作为策略层主入口，按顺序调用因子、状态、规则和仓位模块，产出完整的策略日频输出表。

from __future__ import annotations

from typing import Any

import pandas as pd


class StrategyRunner:
    """作为策略层主入口，按顺序调用因子、状态、规则和仓位模块，产出完整的策略日频输出表。"""

    def run_strategy(self, feature_df: pd.DataFrame, strategy_config: dict[str, Any], account_context: dict[str, Any], output_context: dict[str, Any], etf_df: pd.DataFrame | None = None) -> dict[str, Any]:
        from hs300_timing_system_src.strategy_layer.entry_rules import EntryRules
        from hs300_timing_system_src.strategy_layer.exit_rules import ExitRules
        from hs300_timing_system_src.strategy_layer.factor_library import FactorLibrary
        from hs300_timing_system_src.strategy_layer.position_sizer import PositionSizer
        from hs300_timing_system_src.strategy_layer.signal_engine import SignalEngine
        from hs300_timing_system_src.strategy_layer.state_engine import StateEngine

        factor_result = FactorLibrary().build_factor_table(feature_df, strategy_config, output_context.get("field_mapping", {}), output_context.get("availability_rules", {}))
        factor_df = factor_result["factor_df"]

        # 提取子配置
        state_config = strategy_config.get("state_config", {})
        trade_config = strategy_config.get("trade_config", {})
        exit_config = strategy_config.get("exit_config", {})

        # 交易日历（T+1执行日）
        sorted_dates = factor_df["trade_date"].sort_values().tolist()
        date_to_next: dict[str, str] = {}
        for i, d in enumerate(sorted_dates):
            if i + 1 < len(sorted_dates):
                date_to_next[str(d)] = str(sorted_dates[i + 1])

        history_state_df = pd.DataFrame()
        position_context = {"current_units": 0, "avg_cost": 0.0, "highest_close": 0.0, "last_trade_price": 0.0, "entry_type": None}
        result_rows: list[dict[str, Any]] = []

        state_engine = StateEngine()
        entry_rules = EntryRules()
        exit_rules = ExitRules()
        position_sizer = PositionSizer()
        signal_engine = SignalEngine()

        for _, row in factor_df.iterrows():
            trade_date = row["trade_date"]

            # 状态引擎
            state_result = state_engine.generate_state(factor_df, state_config, history_state_df, trade_date)
            state_row = state_result["state_df"].iloc[0].to_dict()

            # 入场规则
            entry_signal = entry_rules.generate_entry_signal(
                state_result["state_df"], factor_df, position_context, trade_date,
                trade_config=trade_config, etf_df=etf_df,
            )

            # 退出规则（传入 exit_config 以实现可配置的止损倍数）
            exit_signal = exit_rules.generate_exit_signal(
                position_context, factor_df, state_row, trade_date,
                exit_config=exit_config,
            )

            # 仓位计算
            position_plan = position_sizer.calculate_position_plan(
                account_context,
                {"etf_atr20": row["etf_atr20"]},
                position_context,
                {"state_name": state_row["state_name"], "close": row["close"],
                 "add_multiple": trade_config.get("add_multiple", trade_config.get("add_unit_gap", 1.2))},
            )

            # 信号合并
            signal_result = signal_engine.generate_signal(
                {"trade_date": trade_date, **state_row}, entry_signal, exit_signal, position_plan, position_context,
            )
            signal_row = signal_result["final_signal_df"].iloc[0].to_dict()
            action_type = signal_row["action_type"]
            target_units = int(signal_row["target_units"])

            # 保存更新前的仓位信息（用于 avg_cost 加权计算）
            prev_units = int(position_context.get("current_units", 0))
            prev_avg_cost = float(position_context.get("avg_cost", 0.0))

            position_context["current_units"] = target_units
            # highest_close：建仓以来最高收盘价（用于跟踪止盈 trail_stop）
            if target_units == 0:
                position_context["highest_close"] = 0.0
            elif prev_units == 0 and target_units > 0:
                # 新建仓 → 重置最高价
                position_context["highest_close"] = float(row["close"])
            else:
                position_context["highest_close"] = max(float(position_context.get("highest_close", 0.0)), float(row["close"]))

            # 仅在发生实际交易时更新最近成交价
            if action_type not in ("hold",):
                position_context["last_trade_price"] = float(row["close"])

            # 跟踪 avg_cost：用于价格退出规则中的 hard_stop = avg_cost - 2N
            if action_type == "buy":
                position_context["avg_cost"] = float(row["close"])
            elif action_type == "buy_more" and target_units > 0:
                new_units = target_units - prev_units
                if new_units > 0 and target_units > 0:
                    position_context["avg_cost"] = (prev_avg_cost * prev_units + float(row["close"]) * new_units) / target_units
            elif target_units == 0:
                position_context["avg_cost"] = 0.0

            if entry_signal.get("entry_type"):
                position_context["entry_type"] = entry_signal["entry_type"]
            if target_units == 0:
                position_context["entry_type"] = None

            # 计算目标股数
            unit_shares = position_plan["unit_shares"]
            if action_type in ("sell_all",):
                # 卖出信号 → 委托券商按当前持仓全部卖出，此处标记为 -1
                target_shares = -1
            elif action_type == "reduce":
                # 减仓到 target_units → 实际委托卖出由券商根据持仓计算
                target_shares = -1
            else:
                # 买入信号 → 按单位数计算
                target_shares = target_units * unit_shares

            execution_date = date_to_next.get(str(trade_date), trade_date)

            history_state_df = pd.concat([history_state_df, state_result["state_df"]], ignore_index=True)
            result_rows.append({
                "trade_date": trade_date,
                "execution_date": execution_date,
                "state_name": state_row["state_name"],
                "action_type": action_type,
                "target_units": target_units,
                "target_shares": target_shares,
                "unit_shares": unit_shares,
            })

        strategy_df = pd.DataFrame(result_rows)
        return {"strategy_df": strategy_df, "factor_df": factor_df, "state_df": history_state_df, "summary": {"row_count": len(strategy_df)}}

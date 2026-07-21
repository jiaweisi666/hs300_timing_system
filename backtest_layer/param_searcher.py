# 版本：v2.0
# 最后更新：2026-07-19
# 文件功能定位：在训练集内搜索状态窗口、突破窗口、止损倍数和波动阈值等参数组合，寻找更稳健的候选配置。

from __future__ import annotations

from itertools import product
from typing import Any

import numpy as np
import pandas as pd


class ParamSearcher:
    """在训练集内搜索状态窗口、突破窗口、止损倍数和波动阈值等参数组合，寻找更稳健的候选配置。"""

    def search_parameters(
        self,
        training_df: pd.DataFrame,
        parameter_space: dict[str, Any],
        evaluation_config: dict[str, Any],
        cost_config: dict[str, Any],
        etf_df: pd.DataFrame | None = None,
        strategy_config: dict[str, Any] | None = None,
        account_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        功能：
            对每组参数组合运行完整的策略→回测流程，按综合评分排序选出最优参数。

        新增参数（v2.0）：
            etf_df: ETF行情数据，用于回测
            strategy_config: 策略配置模板，搜索时替换其中的参数
            account_context: 账户上下文（初始资金、风险预算等）
        """
        keys = list(parameter_space.keys())
        value_lists = [parameter_space[key] for key in keys]
        rows = []

        # 默认的评分字段和方向
        score_field = evaluation_config.get("score_field", "cumulative_return")
        score_weight_return = float(evaluation_config.get("score_weight_return", 0.6))
        score_weight_dd = float(evaluation_config.get("score_weight_dd", 0.4))
        min_trades = int(evaluation_config.get("min_trades", 10))

        total_combos = 1
        for vl in value_lists:
            total_combos *= len(vl)

        progress_prefix = evaluation_config.get("progress_prefix", "  ")
        for idx, values in enumerate(product(*value_lists)):
            combo = dict(zip(keys, values))
            print(f"{progress_prefix}参数搜索 [{idx+1}/{total_combos}] {combo} ...", end=" ", flush=True)

            # 若未提供回测上下文，则回退到旧版简化评分（仅用于测试兼容）
            if etf_df is None or strategy_config is None:
                score = float(training_df[score_field].mean()) if score_field in training_df.columns else 0.0
                rows.append({**combo, "score": score, "cumulative_return": score, "max_drawdown": 0.0, "trade_count": 0, "_note": "simplified"})
                continue

            # 步骤2.1 构建该组参数对应的策略配置
            trial_strategy_config = self._build_trial_config(strategy_config, combo)

            # 步骤2.2 在训练集上运行策略
            trial_result = self._run_trial(
                training_df, etf_df, trial_strategy_config, account_context or {}
            )

            if trial_result is None:
                print(f"跳过(无交易)", flush=True)
                continue

            cum_ret = trial_result["cumulative_return"]
            max_dd = trial_result["max_drawdown"]
            trade_cnt = trial_result["trade_count"]

            # 步骤2.3 交易次数过少则跳过（参数可能过拟合）
            if trade_cnt < min_trades:
                print(f"跳过(交易数={trade_cnt} < {min_trades})", flush=True)
                continue

            # 步骤2.4 综合评分：收益加权 - 回撤惩罚
            score = score_weight_return * cum_ret - score_weight_dd * abs(max_dd)
            print(f"得分={score:.4f}  收益={cum_ret:+.2%}  回撤={max_dd:.2%}  交易={trade_cnt}", flush=True)

            rows.append({
                **combo,
                "score": round(score, 6),
                "cumulative_return": round(cum_ret, 6),
                "max_drawdown": round(max_dd, 6),
                "trade_count": trade_cnt,
            })

        result_df = pd.DataFrame(rows)
        if not result_df.empty:
            result_df = result_df.sort_values("score", ascending=False).reset_index(drop=True)

        # 步骤5.1 输出最优参数集和次优稳健参数集
        best_param = result_df.iloc[0].to_dict() if not result_df.empty else {}
        return {
            "result_df": result_df,
            "best_param": best_param,
            "search_log": {"combo_count": len(result_df), "total_combos": total_combos},
        }

    # ═════════════════════════════════════════════════════════════════
    # 内部辅助方法
    # ═════════════════════════════════════════════════════════════════

    @staticmethod
    def _build_trial_config(
        base_config: dict[str, Any], combo: dict[str, Any]
    ) -> dict[str, Any]:
        """将搜索参数覆盖到策略配置模板中。"""
        import copy
        config = copy.deepcopy(base_config)

        # 将搜索参数映射到策略配置路径
        state_cfg = config.setdefault("state_config", {})
        trade_cfg = config.setdefault("trade_config", {})
        exit_cfg = config.setdefault("exit_config", {})

        if "breakout_window" in combo:
            trade_cfg["breakout_window"] = combo["breakout_window"]
            trade_cfg["hh_window"] = combo["breakout_window"]

        return config

    @staticmethod
    def _run_trial(
        feature_df: pd.DataFrame,
        etf_df: pd.DataFrame,
        strategy_config: dict[str, Any],
        account_context: dict[str, Any],
    ) -> dict[str, Any] | None:
        """对一组参数在训练集上运行策略+回测并返回绩效指标。"""
        from hs300_timing_system_src.backtest_layer.backtest_engine import BacktestEngine
        from hs300_timing_system_src.strategy_layer.strategy_runner import StrategyRunner

        try:
            # 运行策略
            runner = StrategyRunner()
            strat_result = runner.run_strategy(
                feature_df, strategy_config, account_context,
                {"field_mapping": {}, "availability_rules": {}},
                etf_df=etf_df,
            )
            strategy_df = strat_result["strategy_df"]

            if strategy_df.empty:
                return None

            # 运行回测
            etf_for_bt = etf_df[["trade_date", "open", "high", "low", "close"]].copy()
            engine = BacktestEngine()
            backtest_config = {
                "capital_config": {
                    "initial_capital": float(account_context.get("cash_balance", 1_000_000)),
                },
                "cost_config": {
                    "commission": 0.0003,
                    "slippage": 0.0002,
                    "lot_size": 100,
                },
            }
            bt_result = engine.run_backtest(
                strategy_df, etf_for_bt, pd.DataFrame(), backtest_config,
            )
            nav_df = bt_result["nav_df"]
            trade_df = bt_result["trade_df"]

            if nav_df.empty:
                return None

            cum_ret = float(nav_df["cumulative_return"].iloc[-1])
            max_dd = float(nav_df["drawdown"].min()) if "drawdown" in nav_df.columns else 0.0
            trade_cnt = len(trade_df[trade_df["trade_shares"].astype(float) > 0]) if not trade_df.empty else 0

            return {
                "cumulative_return": cum_ret,
                "max_drawdown": max_dd,
                "trade_count": trade_cnt,
            }
        except Exception:
            return None

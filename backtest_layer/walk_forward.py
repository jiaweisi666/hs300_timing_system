# 版本：v2.0
# 最后更新：2026-07-19
# 文件功能定位：执行滚动训练与验证流程，用更稳健的方式检验参数和策略在不同时间段的稳定性。

from __future__ import annotations

from typing import Any

import pandas as pd


class WalkForward:
    """执行滚动训练与验证流程，用更稳健的方式检验参数和策略在不同时间段的稳定性。"""

    def run_walk_forward(
        self,
        dataset_df: pd.DataFrame,
        window_config: dict[str, Any],
        search_config: dict[str, Any],
        summary_config: dict[str, Any],
        etf_df: pd.DataFrame | None = None,
        strategy_config: dict[str, Any] | None = None,
        account_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        功能：
            执行滚动训练与验证流程：逐段窗口进行参数搜索 → 样本外回测 → 汇总表现。

        新增参数（v2.0）：
            etf_df: ETF行情数据
            strategy_config: 策略配置模板
            account_context: 账户上下文
        """
        train_size = int(window_config.get("train_size", 0))
        valid_size = int(window_config.get("valid_size", 0))
        step_size = int(window_config.get("step_size", valid_size if valid_size > 0 else 1))
        if train_size <= 0 or valid_size <= 0:
            raise ValueError("滚动窗口参数必须大于零。")

        dataset_df = dataset_df.sort_values("trade_date").reset_index(drop=True)
        total_len = len(dataset_df)
        score_field = summary_config.get("score_field", "cumulative_return")

        rows: list[dict[str, Any]] = []
        # 计算总窗口数
        max_start = max(total_len - train_size - valid_size + 1, 0)
        total_windows = len(range(0, max_start, step_size))
        win_idx = 0

        print(f"  滚动验证: {total_windows} 个窗口 (每窗口搜索 {self._count_combos(search_config)} 组参数)")
        # 步骤1.1 从样本起点切出第一段训练窗口和验证窗口。
        for start_index in range(0, max_start, step_size):
            win_idx += 1
            train_end = start_index + train_size
            valid_end = train_end + valid_size
            if valid_end > total_len:
                break

            train_df = dataset_df.iloc[start_index:train_end].copy()
            valid_df = dataset_df.iloc[train_end:valid_end].copy()

            if train_df.empty or valid_df.empty:
                continue

            train_start_date = str(train_df["trade_date"].iloc[0])
            train_end_date = str(train_df["trade_date"].iloc[-1])
            valid_start_date = str(valid_df["trade_date"].iloc[0])
            valid_end_date = str(valid_df["trade_date"].iloc[-1])

            print(f"  --- 窗口 {win_idx}/{total_windows}: "
                  f"训练 [{train_start_date}~{train_end_date}] → "
                  f"验证 [{valid_start_date}~{valid_end_date}] ---")

            # 步骤2.1 在训练窗口内执行参数搜索。
            best_result = self._search_and_validate(
                train_df, valid_df, etf_df, search_config,
                strategy_config, account_context, score_field,
                progress_prefix=f"    [窗口{win_idx}] "
            )

            if best_result is None:
                rows.append({
                    "train_start_date": train_start_date,
                    "train_end_date": train_end_date,
                    "valid_start_date": valid_start_date,
                    "valid_end_date": valid_end_date,
                    "valid_score": 0.0,
                    "best_param": {},
                    "_note": "no_valid_trades",
                })
                continue

            rows.append({
                "train_start_date": train_start_date,
                "train_end_date": train_end_date,
                "valid_start_date": valid_start_date,
                "valid_end_date": valid_end_date,
                **best_result,
            })

        result_df = pd.DataFrame(rows)

        # 步骤5.1 汇总所有验证窗口的表现。
        summary = {
            "window_count": len(result_df),
        }
        if not result_df.empty and "valid_score" in result_df.columns:
            summary["avg_score"] = float(result_df["valid_score"].mean())
            summary["score_std"] = float(result_df["valid_score"].std())
            summary["positive_windows"] = int((result_df["valid_score"] > 0).sum())

        return {
            "walk_forward_df": result_df,
            "param_df": result_df.copy(),
            "summary": summary,
        }

    # ═════════════════════════════════════════════════════════════════
    # 内部辅助方法
    # ═════════════════════════════════════════════════════════════════

    @staticmethod
    def _count_combos(search_config: dict[str, Any]) -> int:
        """计算搜索空间的参数组合数。"""
        total = 1
        for v in search_config.values():
            if isinstance(v, list):
                total *= len(v)
        return total

    @staticmethod
    def _search_and_validate(
        train_df: pd.DataFrame,
        valid_df: pd.DataFrame,
        etf_df: pd.DataFrame | None,
        search_config: dict[str, Any],
        strategy_config: dict[str, Any] | None,
        account_context: dict[str, Any] | None,
        score_field: str,
        progress_prefix: str = "    ",
    ) -> dict[str, Any] | None:
        """在训练窗口搜索参数，在验证窗口应用最优参数回测。"""
        from hs300_timing_system_src.backtest_layer.backtest_engine import BacktestEngine
        from hs300_timing_system_src.backtest_layer.param_searcher import ParamSearcher
        from hs300_timing_system_src.strategy_layer.strategy_runner import StrategyRunner

        try:
            # 步骤2.1 在训练窗口内搜索最优参数
            searcher = ParamSearcher()
            search_result = searcher.search_parameters(
                train_df,
                search_config,
                {"score_field": score_field, "progress_prefix": progress_prefix},
                {"commission": 0.0003, "slippage": 0.0002, "lot_size": 100},
                etf_df=etf_df,
                strategy_config=strategy_config,
                account_context=account_context,
            )
            best_param = search_result.get("best_param", {})

            # 步骤3.1 在验证窗口应用搜索到的最优参数
            trial_config = ParamSearcher._build_trial_config(
                strategy_config or {}, best_param
            ) if best_param else (strategy_config or {})

            runner = StrategyRunner()
            strat_result = runner.run_strategy(
                valid_df, trial_config, account_context or {},
                {"field_mapping": {}, "availability_rules": {}},
            )
            strategy_df = strat_result["strategy_df"]

            if strategy_df.empty:
                return None

            # 步骤3.2 执行样本外回测
            if etf_df is not None:
                etf_for_bt = etf_df[["trade_date", "open", "high", "low", "close"]].copy()
            else:
                etf_for_bt = pd.DataFrame()

            engine = BacktestEngine()
            bt_result = engine.run_backtest(
                strategy_df, etf_for_bt, pd.DataFrame(),
                {
                    "capital_config": {
                        "initial_capital": float((account_context or {}).get("cash_balance", 1_000_000)),
                    },
                    "cost_config": {
                        "commission": 0.0003,
                        "slippage": 0.0002,
                        "lot_size": 100,
                    },
                },
            )
            nav_df = bt_result["nav_df"]

            if nav_df.empty:
                return None

            valid_score = float(nav_df["cumulative_return"].iloc[-1])
            valid_dd = float(nav_df["drawdown"].min()) if "drawdown" in nav_df.columns else 0.0

            return {
                "valid_score": round(valid_score, 6),
                "valid_drawdown": round(valid_dd, 6),
                "best_param": best_param,
            }
        except Exception:
            return None

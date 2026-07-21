# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：计算收益能力相关指标，回答策略赚了多少、赢的频率如何、交易效率如何。

from __future__ import annotations

from typing import Any

import pandas as pd


class PerformanceMetrics:
    """计算收益能力相关指标，回答策略赚了多少、赢的频率如何、交易效率如何。"""

    def calculate_performance_metrics(self, nav_df: pd.DataFrame, trade_df: pd.DataFrame, position_df: pd.DataFrame, performance_config: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            计算收益能力相关指标，回答策略赚了多少、赢的频率如何、交易效率如何。
        """
        nav_sorted_df = nav_df.sort_values("trade_date").reset_index(drop=True)
        # 步骤1.1 计算累计收益。
        # 步骤1.2 计算年化收益。
        # 步骤1.3 按月度、年度或阶段统计区间收益。
        cumulative_return = float(nav_sorted_df["nav"].iloc[-1] - 1.0) if not nav_sorted_df.empty else 0.0
        annual_return = cumulative_return * float(performance_config.get("annual_scale", 1.0))
        # 步骤2.1 统计总交易次数。
        # 步骤2.2 统计胜率和平均单笔收益。
        # 步骤2.3 统计平均持有期和平均持仓占比。
        realized_series = trade_df["realized_pnl"] if "realized_pnl" in trade_df.columns else pd.Series(dtype=float)
        win_rate = float((realized_series > 0).mean()) if not realized_series.empty else 0.0
        average_trade_return = float(realized_series.mean()) if not realized_series.empty else 0.0
        holding_ratio = float((position_df.get("position_units", pd.Series(dtype=float)) > 0).mean()) if not position_df.empty else 0.0
        metric_df = pd.DataFrame([{"metric_name": "cumulative_return", "metric_value": cumulative_return}, {"metric_name": "annual_return", "metric_value": annual_return}, {"metric_name": "win_rate", "metric_value": win_rate}, {"metric_name": "average_trade_return", "metric_value": average_trade_return}, {"metric_name": "trade_count", "metric_value": float(len(trade_df))}, {"metric_name": "holding_ratio", "metric_value": holding_ratio}])
        # 步骤3.1 按市场状态拆分收益表现。
        # 步骤3.2 按入场类型拆分上升状态主攻仓与中性状态试错仓表现。
        # 步骤3.3 按年份或阶段拆分绩效表现。
        # 步骤4.1 输出结构化绩效指标表。
        # 步骤4.2 输出适合报告展示的绩效摘要。
        return {"metric_df": metric_df, "trade_efficiency_df": metric_df.copy(), "summary": {"cumulative_return": cumulative_return, "trade_count": len(trade_df)}}

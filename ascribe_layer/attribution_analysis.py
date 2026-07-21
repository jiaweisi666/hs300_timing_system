# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：解释收益和回撤来自哪些市场状态、哪些入场类型、哪些加仓动作和哪些阶段。

from __future__ import annotations

from typing import Any

import pandas as pd


class AttributionAnalysis:
    """解释收益和回撤来自哪些市场状态、哪些入场类型、哪些加仓动作和哪些阶段。"""

    def run_attribution_analysis(self, nav_df: pd.DataFrame, trade_df: pd.DataFrame, state_df: pd.DataFrame, action_df: pd.DataFrame) -> dict[str, Any]:
        """
        功能：
            解释收益和回撤来自哪些市场状态、哪些入场类型、哪些加仓动作和哪些阶段。
        """
        merged_df = nav_df.merge(state_df[["trade_date", "state_name"]], on="trade_date", how="left") if not state_df.empty else nav_df.copy()
        # 步骤1.1 按上升状态、中性状态和风险状态拆分收益来源。
        # 步骤1.2 统计各状态下的持仓暴露、收益贡献和回撤贡献。
        state_group_df = merged_df.groupby("state_name", dropna=False)["daily_return"].sum().reset_index() if "daily_return" in merged_df.columns else pd.DataFrame(columns=["state_name", "daily_return"])
        # 步骤2.1 拆分上升状态主攻入场与中性状态试错入场。
        # 步骤2.2 比较两类入场的收益率、胜率和后续加仓表现。
        action_group_df = action_df.groupby("action_type").size().reset_index(name="action_count") if not action_df.empty else pd.DataFrame(columns=["action_type", "action_count"])
        # 步骤3.1 拆分加仓、减仓和清仓动作的收益贡献。
        # 步骤3.2 观察哪些退出动作更常用于保护收益或控制回撤。
        entry_group_df = trade_df.groupby("action_type").agg(realized_pnl=("realized_pnl", "sum")).reset_index() if "action_type" in trade_df.columns and "realized_pnl" in trade_df.columns else pd.DataFrame(columns=["action_type", "realized_pnl"])
        # 步骤4.1 按年份、行情阶段或回撤区间拆分策略表现。
        # 步骤4.2 标记主要盈利阶段和主要失利阶段。
        # 步骤5.1 输出结构化归因结果表。
        # 步骤5.2 输出适合图表和报告使用的归因摘要。
        attribution_df = state_group_df.rename(columns={"state_name": "attribution_key", "daily_return": "contribution_value"})
        attribution_df["attribution_type"] = "state"
        return {"attribution_df": attribution_df, "state_group_df": state_group_df, "action_group_df": action_group_df, "summary": {"state_count": len(state_group_df), "action_count": len(action_group_df), "entry_count": len(entry_group_df)}}

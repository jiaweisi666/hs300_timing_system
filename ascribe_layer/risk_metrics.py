# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：计算策略风险暴露与回撤相关指标，回答策略风险多大、回撤多久、收益是否足以覆盖风险。

from __future__ import annotations

from typing import Any

import pandas as pd


class RiskMetrics:
    """计算策略风险暴露与回撤相关指标，回答策略风险多大、回撤多久、收益是否足以覆盖风险。"""

    def calculate_risk_metrics(self, nav_df: pd.DataFrame, return_df: pd.DataFrame, position_df: pd.DataFrame, risk_config: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            计算策略风险暴露与回撤相关指标，回答策略风险多大、回撤多久、收益是否足以覆盖风险。
        """
        returns = return_df["daily_return"] if "daily_return" in return_df.columns else nav_df.get("daily_return", pd.Series(dtype=float))
        nav_sorted_df = nav_df.sort_values("trade_date").reset_index(drop=True)
        # 步骤1.1 计算每日收益波动。
        # 步骤1.2 计算年化波动。
        # 步骤1.3 计算最大回撤和回撤持续时间。
        annual_volatility = float(returns.std() * risk_config.get("annual_factor", 1.0)) if not returns.empty else 0.0
        max_drawdown = float(nav_sorted_df["drawdown"].min()) if "drawdown" in nav_sorted_df.columns and not nav_sorted_df.empty else 0.0
        # 步骤2.1 计算夏普比率。
        # 步骤2.2 计算卡玛比率。
        # 步骤2.3 按需要计算其他风险调整后指标。
        annual_return = float(nav_sorted_df["cumulative_return"].iloc[-1] * risk_config.get("annual_factor", 1.0)) if "cumulative_return" in nav_sorted_df.columns and not nav_sorted_df.empty else 0.0
        sharpe_ratio = annual_return / annual_volatility if annual_volatility else 0.0
        calmar_ratio = annual_return / abs(max_drawdown) if max_drawdown else 0.0
        # 步骤3.1 统计持仓暴露时间和空仓比例。
        # 步骤3.2 观察风险状态下的回避效果。
        exposure_ratio = float((position_df.get("position_units", pd.Series(dtype=float)) > 0).mean()) if not position_df.empty else 0.0
        # 步骤4.1 识别主要回撤区间。
        # 步骤4.2 记录每个回撤区间的开始日期、最低点日期和恢复日期。
        metric_df = pd.DataFrame([{"metric_name": "annual_volatility", "metric_value": annual_volatility}, {"metric_name": "max_drawdown", "metric_value": max_drawdown}, {"metric_name": "sharpe_ratio", "metric_value": sharpe_ratio}, {"metric_name": "calmar_ratio", "metric_value": calmar_ratio}, {"metric_name": "exposure_ratio", "metric_value": exposure_ratio}])
        # 步骤5.1 输出结构化风险指标表。
        # 步骤5.2 输出适合报告使用的风险摘要。
        return {"metric_df": metric_df, "drawdown_df": nav_sorted_df[["trade_date", "drawdown"]].copy() if "drawdown" in nav_sorted_df.columns else pd.DataFrame(), "summary": {"max_drawdown": max_drawdown, "annual_volatility": annual_volatility}}

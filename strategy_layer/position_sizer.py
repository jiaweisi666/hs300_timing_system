# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：基于波动单位计算单个仓位单位大小，控制总仓位不超过四个单位且不使用融资。

from __future__ import annotations

from typing import Any


class PositionSizer:
    """基于波动单位计算单个仓位单位大小，控制总仓位不超过四个单位且不使用融资。"""

    def calculate_position_plan(self, account_context: dict[str, Any], volatility_context: dict[str, Any], position_context: dict[str, Any], market_context: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            基于波动单位计算单个仓位单位大小，控制总仓位不超过四个单位且不使用融资。
        """
        # 步骤1.1 读取账户净值和当前波动单位。
        net_asset = float(account_context.get("net_asset", account_context.get("cash_balance", account_context.get("initial_capital", 0.0))))
        atr_value = float(volatility_context.get("etf_atr20", 0.0))
        if atr_value <= 0:
            raise ValueError("波动单位必须大于零。")
        # 步骤1.2 按账户净值乘百分之一再除以波动单位，计算单个单位的标准股数。
        # 步骤1.3 将结果向下取整，避免超出风险预算。
        unit_shares = int((net_asset * float(account_context.get("risk_budget", 0.01))) / atr_value)
        # 步骤2.1 估算单个单位对应的持仓金额。
        # 步骤2.2 检查新增仓位后总持仓金额是否会超过账户净值。
        price_value = float(market_context.get("close", 0.0))
        unit_amount = unit_shares * price_value
        # 步骤2.3 若超过资金约束，则下调目标数量或放弃交易。
        capital_limit = float(account_context.get("capital_limit", 1.0))
        current_units = int(position_context.get("current_units", 0))
        target_units = current_units
        # 步骤3.1 检查当前是否已经持仓。
        # 步骤3.2 检查当日市场状态是否为上升状态。
        # 步骤3.3 检查当前总单位数是否小于四个单位。
        # 步骤3.4 检查ETF收盘价是否达到最近一次成交价加1.2个波动单位。
        # 步骤3.5 若首笔来自中性状态试错，则必须先确认当前状态已经转为上升状态。
        add_allowed = current_units > 0 and market_context.get("state_name") == "UP" and current_units < int(account_context.get("max_units", 4)) and price_value >= float(position_context.get("last_trade_price", price_value)) + atr_value * float(market_context.get("add_multiple", 1.2))
        if position_context.get("entry_type") == "NEUTRAL_TRIAL" and market_context.get("state_name") != "UP":
            add_allowed = False
        # 步骤4.1 若加仓资格全部满足，则目标单位数在原基础上加一个单位。
        # 步骤4.2 若不满足，则维持原单位数。
        # 步骤4.3 任何情况下都不得超过四个单位。
        if add_allowed and unit_amount * (current_units + 1) <= net_asset * capital_limit:
            target_units = min(current_units + 1, int(account_context.get("max_units", 4)))
        return {"unit_shares": unit_shares, "target_units": target_units, "add_allowed": add_allowed}

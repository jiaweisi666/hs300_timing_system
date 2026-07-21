# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：记录每笔开仓、加仓、减仓、平仓交易及其持仓成本、持仓单位和盈亏变化。

from __future__ import annotations

from typing import Any

import pandas as pd


class TradeBook:
    """记录每笔开仓、加仓、减仓、平仓交易及其持仓成本、持仓单位和盈亏变化。"""

    def update_trade_book(self, trade_result: dict[str, Any], position_context: dict[str, Any], account_context: dict[str, Any], action_label: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            记录每笔开仓、加仓、减仓、平仓交易及其持仓成本、持仓单位和盈亏变化。
        """
        # 步骤1.1 根据成交方向更新持仓数量。
        # 步骤1.2 根据成交数量和方向更新剩余现金。
        shares = int(position_context.get("position_shares", 0))
        avg_cost = float(position_context.get("avg_cost", 0.0))
        cash_balance = float(account_context.get("cash_balance", 0.0))
        trade_shares = int(trade_result.get("trade_shares", 0))
        trade_price = float(trade_result.get("trade_price", 0.0))
        trade_fee = float(trade_result.get("commission", 0.0)) + float(trade_result.get("slippage", 0.0))
        is_buy = trade_result.get("action_type") in {"buy", "buy_more"}
        shares = shares + trade_shares if is_buy else max(shares - trade_shares, 0)
        cash_balance = cash_balance - trade_price * trade_shares - trade_fee if is_buy else cash_balance + trade_price * trade_shares - trade_fee
        # 步骤2.1 开仓和加仓时重新计算加权平均持仓成本。
        # 步骤2.2 减仓和清仓时结转已实现盈亏。
        realized_pnl = 0.0 if is_buy else (trade_price - avg_cost) * trade_shares - trade_fee
        # 保存卖出交易的实际入场成本（必须在 avg_cost 更新前保存）
        entry_cost = avg_cost if not is_buy else 0.0
        avg_cost = ((avg_cost * position_context.get("position_shares", 0)) + trade_price * trade_shares) / shares if is_buy and shares else 0.0 if shares == 0 else avg_cost
        # 步骤3.1 更新最近一次成交价。
        # 步骤3.2 更新建仓以来最高收盘价。
        # 步骤3.3 在首次建仓时记录建仓日期，在清仓后清空持仓上下文。
        updated_position = {"position_shares": shares, "position_units": int(action_label.get("target_units", position_context.get("position_units", 0))), "avg_cost": avg_cost, "last_trade_price": trade_price, "highest_close": max(float(position_context.get("highest_close", 0.0)), trade_price) if shares else 0.0}
        updated_account = {"cash_balance": cash_balance, "realized_pnl": float(account_context.get("realized_pnl", 0.0)) + realized_pnl}
        # 步骤4.1 将每笔交易写入交易记录簿。
        # 步骤4.2 将每个交易日的持仓和盈亏状态写入持仓状态表。
        trade_df = pd.DataFrame([{**trade_result, "avg_cost": avg_cost, "cost_price": entry_cost, "realized_pnl": realized_pnl}])
        position_df = pd.DataFrame([{"trade_date": trade_result.get("execution_date"), **updated_position, "cash_balance": cash_balance}])
        return {"trade_df": trade_df, "position_df": position_df, "position_context": updated_position, "account_context": updated_account}

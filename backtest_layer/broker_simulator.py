# 版本：v2.0
# 最后更新：2026-07-19
# 文件功能定位：按ETF下一交易日开盘价模拟成交，并纳入手续费、滑点和最小交易单位等现实约束。
# v2.0: 按执行日排序处理成交，跟踪运行持仓以正确处理卖出操作。

from __future__ import annotations

from typing import Any

import pandas as pd


class BrokerSimulator:
    """按ETF下一交易日开盘价模拟成交，并纳入手续费、滑点和最小交易单位等现实约束。"""

    def simulate_broker(
        self,
        action_df: pd.DataFrame,
        etf_df: pd.DataFrame,
        cost_config: dict[str, Any],
        account_context: dict[str, Any],
    ) -> dict[str, Any]:
        etf_sorted_df = etf_df.sort_values("trade_date").reset_index(drop=True)
        execution_map = etf_sorted_df.set_index("trade_date")["open"].to_dict()
        trade_records: list[dict[str, Any]] = []

        # 按执行日排序，确保成交顺序正确
        action_df = action_df.copy()
        if "execution_date" not in action_df.columns:
            action_df["execution_date"] = action_df["trade_date"]
        action_df = action_df.sort_values("execution_date").reset_index(drop=True)

        # 跟踪运行中的持仓股数
        running_shares = 0
        running_cash = float(account_context.get("cash_balance", 0.0))

        for _, row in action_df.iterrows():
            execution_date = row.get("execution_date") or row["trade_date"]
            if execution_date not in execution_map:
                continue

            action_type = row["action_type"]
            if action_type == "hold":
                continue

            theoretical_price = float(execution_map[execution_date])
            target_units = int(row.get("target_units", 0))
            target_shares = int(row.get("target_shares", 0))
            unit_shares = int(row.get("unit_shares", 100))
            lot_size = int(cost_config.get("lot_size", 100))
            slippage_rate = float(cost_config.get("slippage", 0.0))
            commission_rate = float(cost_config.get("commission", 0.0))

            # ── 确定买卖方向和股数 ──
            side_name = "hold"
            trade_shares = 0

            if action_type in ("buy", "buy_more"):
                side_name = "buy"
                if target_shares > 0:
                    trade_shares = (target_shares // lot_size) * lot_size
                else:
                    trade_shares = (target_units * unit_shares // lot_size) * lot_size

            elif action_type == "sell_all":
                side_name = "sell"
                # 卖出全部当前持仓
                trade_shares = running_shares

            elif action_type == "reduce":
                side_name = "sell"
                # 减仓到 target_units：需要卖出 running_shares - target_units * unit_shares
                if target_shares < 0:
                    # sentinel 模式：减到 target_units 个单位
                    target_total_shares = target_units * unit_shares
                    trade_shares = max(running_shares - target_total_shares, 0)
                else:
                    trade_shares = target_shares

            # 取整
            trade_shares = (trade_shares // lot_size) * lot_size
            if trade_shares <= 0:
                continue

            # ── 滑点 ──
            slippage_value = theoretical_price * slippage_rate
            trade_price = theoretical_price + slippage_value if side_name == "buy" else max(theoretical_price - slippage_value, 0.0)

            # ── 买入资金检查 ──
            if side_name == "buy":
                est_cost = trade_price * trade_shares
                est_commission = est_cost * commission_rate
                total_cost = est_cost + est_commission
                if total_cost > running_cash and running_cash > 0:
                    max_shares = int(running_cash // (trade_price * (1.0 + commission_rate)))
                    max_shares = max(max_shares, 0)
                    trade_shares = (max_shares // lot_size) * lot_size
                if trade_shares <= 0:
                    continue

            # ── 佣金 ──
            commission = trade_price * trade_shares * commission_rate

            # ── 更新运行中持仓和现金 ──
            if side_name == "buy":
                running_shares += trade_shares
                running_cash -= trade_price * trade_shares + commission
            else:
                running_shares = max(running_shares - trade_shares, 0)
                running_cash += trade_price * trade_shares - commission

            trade_records.append({
                "trade_date": row["trade_date"],
                "execution_date": execution_date,
                "action_type": action_type,
                "side_name": side_name,
                "trade_price": trade_price,
                "trade_shares": trade_shares,
                "commission": commission,
                "slippage": slippage_value,
            })

        trade_result_df = pd.DataFrame(trade_records)
        return {
            "trade_result_df": trade_result_df,
            "failed_reason": {},
            "summary": {
                "trade_count": len(trade_result_df),
                "buy_count": int((trade_result_df["side_name"] == "buy").sum()) if not trade_result_df.empty else 0,
                "sell_count": int((trade_result_df["side_name"] == "sell").sum()) if not trade_result_df.empty else 0,
            },
        }

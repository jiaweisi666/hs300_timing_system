# 版本：v2.0
# 最后更新：2026-07-19
# 文件功能定位：根据市场状态、突破条件和空仓约束判断是否生成首笔开仓信号，并区分主攻仓与试错仓。

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


class EntryRules:
    """根据市场状态、突破条件和空仓约束判断是否生成首笔开仓信号，并区分主攻仓与试错仓。"""

    def generate_entry_signal(
        self,
        state_df: pd.DataFrame,
        trade_factor_df: pd.DataFrame,
        position_context: dict[str, Any],
        trade_date: str,
        trade_config: dict[str, Any] | None = None,
        etf_df: pd.DataFrame | None = None,
    ) -> dict[str, Any]:
        """
        功能：
            根据市场状态、突破条件和成交量放大判断是否生成首笔开仓信号。

        参数：
            trade_config: 交易配置，包含 hh_window / breakout_window（突破窗口，默认 20）
            etf_df: ETF 日线行情数据（需含 volume 列），用于计算 vol_ma5
        """
        if trade_config is None:
            trade_config = {}
        hh_window = int(trade_config.get("hh_window", trade_config.get("breakout_window", 20)))

        state_row = state_df[state_df["trade_date"] == trade_date]
        factor_row = trade_factor_df[trade_factor_df["trade_date"] == trade_date]
        if state_row.empty or factor_row.empty:
            raise ValueError(f"缺少指定日期的状态或因子：{trade_date}")
        state_name = state_row.iloc[0]["state_name"]
        row = factor_row.iloc[0]
        current_units = int(position_context.get("current_units", 0))

        # 步骤1.1 若当前已有持仓，禁止再次触发首笔入场。
        if current_units != 0:
            return {"entry_signal_df": pd.DataFrame(), "entry_type": None, "reason": "not_flat"}

        # 步骤1.2 动态计算前N日最高价（不含当天，用 shift(1) 排除当天）
        close_series = trade_factor_df["close"].astype(float)
        close_idx = trade_factor_df.set_index("trade_date")["close"].astype(float)
        date_pos = close_idx.index.get_loc(trade_date)
        if isinstance(date_pos, int) and date_pos >= hh_window:
            prev_N = close_idx.iloc[date_pos - hh_window:date_pos]
            etf_hh = float(prev_N.max())
        elif isinstance(date_pos, int) and date_pos > 0:
            prev_N = close_idx.iloc[0:date_pos]
            etf_hh = float(prev_N.max()) if len(prev_N) > 0 else 0.0
        else:
            etf_hh = 0.0

        # 步骤1.3 成交量放大筛选
        volume_ok = True
        if etf_df is not None and not etf_df.empty:
            etf_sorted = etf_df.sort_values("trade_date")
            etf_mask = etf_sorted["trade_date"] <= trade_date
            etf_hist = etf_sorted[etf_mask]
            if "volume" in etf_hist.columns and not etf_hist.empty:
                current_vol = float(etf_hist.iloc[-1]["volume"])
                prev_vols = etf_hist["volume"].astype(float).iloc[-6:-1] if len(etf_hist) >= 6 else etf_hist["volume"].astype(float).iloc[:-1]
                if len(prev_vols) >= 1:
                    vol_ma5 = prev_vols.mean()
                    if vol_ma5 > 0:
                        volume_ok = current_vol > vol_ma5 * 1.2

        close_val = float(row["close"])

        # 步骤2 UP状态入场：state==UP AND close > HH_N AND vol放大 AND 空仓 → 买入 1U
        if state_name == "UP" and etf_hh > 0 and close_val > etf_hh and volume_ok:
            signal_df = pd.DataFrame([{"trade_date": trade_date, "signal_type": "entry", "action_type": "buy", "target_units": 1, "entry_type": "UP_BREAKOUT"}])
            return {"entry_signal_df": signal_df, "entry_type": "UP_BREAKOUT", "reason": "state_up_breakout"}

        # 步骤3 NEUTRAL状态入场：state==NEUTRAL AND close > HH_N AND vol放大 AND index>ma60 AND 空仓 → 买入 1U
        if state_name == "NEUTRAL" and etf_hh > 0 and close_val > etf_hh and volume_ok and row["index_close"] > row["index_ma60"]:
            signal_df = pd.DataFrame([{"trade_date": trade_date, "signal_type": "entry", "action_type": "buy", "target_units": 1, "entry_type": "NEUTRAL_TRIAL"}])
            return {"entry_signal_df": signal_df, "entry_type": "NEUTRAL_TRIAL", "reason": "state_neutral_breakout"}

        return {"entry_signal_df": pd.DataFrame(), "entry_type": None, "reason": "no_entry"}

# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：计算策略所需全部特征，包括均线、收益率、回撤、波动率、波动单位、突破高点和通道低点。

from __future__ import annotations

from typing import Any

import pandas as pd


class FeatureBuilder:
    """计算策略所需全部特征，包括均线、收益率、回撤、波动率、波动单位、突破高点和通道低点。"""

    def build_features(self, index_df: pd.DataFrame, etf_df: pd.DataFrame, feature_config: dict[str, Any], trade_calendar: list[str]) -> dict[str, Any]:
        """
        功能：
            计算策略所需全部特征，包括均线、收益率、回撤、波动率、波动单位、突破高点和通道低点。
        """
        # 步骤1.1 计算二十日均线、六十日均线和一百二十日均线。
        index_feature_df = index_df.sort_values("trade_date").copy()
        index_feature_df["index_ma20"] = index_feature_df["close"].rolling(feature_config.get("ma_fast", 20)).mean()
        index_feature_df["index_ma60"] = index_feature_df["close"].rolling(feature_config.get("ma_mid", 60)).mean()
        index_feature_df["index_ma120"] = index_feature_df["close"].rolling(feature_config.get("ma_long", 120)).mean()
        # 步骤1.2 计算二十日收益率。
        index_feature_df["index_ret20"] = index_feature_df["close"].pct_change(feature_config.get("ret_window", 20))
        # 步骤1.3 计算六十日最大回撤。
        rolling_peak = index_feature_df["close"].rolling(feature_config.get("dd_window", 60)).max()
        index_feature_df["index_dd60"] = index_feature_df["close"] / rolling_peak - 1.0
        # 步骤2.1 计算二十日波动率。
        return_df = index_feature_df["close"].pct_change()
        index_feature_df["index_hv20"] = return_df.rolling(feature_config.get("hv_fast", 20)).std()
        # 步骤2.2 计算六十日波动率。
        index_feature_df["index_hv60"] = return_df.rolling(feature_config.get("hv_slow", 60)).std()
        # 步骤2.3 保留后续状态判定所需的全部风险字段。
        etf_feature_df = etf_df.sort_values("trade_date").copy()
        prev_close = etf_feature_df["close"].shift(1)
        # 步骤3.1 基于ETF行情计算二十日波动单位。
        true_range = pd.concat([(etf_feature_df["high"] - etf_feature_df["low"]).abs(), (etf_feature_df["high"] - prev_close).abs(), (etf_feature_df["low"] - prev_close).abs()], axis=1).max(axis=1)
        etf_feature_df["etf_atr20"] = true_range.rolling(feature_config.get("atr_window", 20)).mean()
        # 步骤3.2 计算前二十日最高价，且不包含当天。
        etf_feature_df["etf_hh20"] = etf_feature_df["close"].shift(1).rolling(feature_config.get("hh_window", 20)).max()
        # 步骤3.3 计算前十日最低价，且不包含当天。
        etf_feature_df["etf_ll10"] = etf_feature_df["close"].shift(1).rolling(feature_config.get("ll_window", 10)).min()
        # 步骤4.1 检查每个日期是否满足窗口长度要求。
        # 步骤4.2 对窗口不足的日期标记为暂不可交易。
        feature_df = index_feature_df.merge(etf_feature_df[["trade_date", "open", "high", "low", "close", "etf_atr20", "etf_hh20", "etf_ll10"]], on="trade_date", suffixes=("_index", ""))
        feature_df["is_trade_ready"] = feature_df["trade_date"].isin(trade_calendar) & feature_df[["index_ma120", "etf_atr20", "etf_hh20", "etf_ll10"]].notna().all(axis=1)
        # 步骤5.1 按交易日合并指数特征和ETF特征。
        # 步骤5.2 输出策略层可直接消费的特征总表。
        return {"index_feature_df": index_feature_df, "etf_feature_df": etf_feature_df, "feature_df": feature_df}

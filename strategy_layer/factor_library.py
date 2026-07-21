# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：封装策略层直接使用的趋势、动量、回撤、波动和突破因子，统一状态判断与交易规则的输入口径。

from __future__ import annotations

from typing import Any

import pandas as pd


class FactorLibrary:
    """封装策略层直接使用的趋势、动量、回撤、波动和突破因子，统一状态判断与交易规则的输入口径。"""

    def build_factor_table(self, feature_df: pd.DataFrame, strategy_config: dict[str, Any], field_mapping: dict[str, str], availability_rules: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            封装策略层直接使用的趋势、动量、回撤、波动和突破因子，统一状态判断与交易规则的输入口径。
        """
        # 步骤1.1 提取收盘价与长期均线关系。
        # 步骤1.2 提取短中期均线关系。
        # 步骤1.3 提取收益率、回撤和波动率等状态判断因子。
        factor_df = feature_df.copy().rename(columns=field_mapping)
        if "close_index" in factor_df.columns:
            factor_df = factor_df.rename(columns={"close_index": "index_close", "open_index": "index_open", "high_index": "index_high", "low_index": "index_low"})
        # 步骤2.1 提取ETF收盘价和开盘价相关字段。
        # 步骤2.2 提取波动单位、突破高点和退出低点等交易因子。
        required_fields = availability_rules.get("required_fields", ["trade_date", "index_close", "index_ma20", "index_ma60", "index_ma120", "index_ret20", "index_dd60", "index_hv20", "index_hv60", "close", "etf_atr20", "etf_hh20", "etf_ll10"])
        missing_fields = [field for field in required_fields if field not in factor_df.columns]
        if missing_fields:
            raise ValueError(f"因子字段缺失：{missing_fields}")
        # 步骤3.1 按统一命名规则重命名各类因子。
        # 步骤3.2 保证状态引擎、入场规则、出场规则和仓位模块引用一致。
        factor_df = factor_df.sort_values("trade_date").reset_index(drop=True)
        # 步骤4.1 逐日检查因子是否齐全。
        # 步骤4.2 为因子不完整的日期打上不可交易标记。
        factor_df["is_factor_ready"] = factor_df[required_fields].notna().all(axis=1)
        return {"factor_df": factor_df, "field_description": {"required_fields": required_fields}, "availability": factor_df[["trade_date", "is_factor_ready"]].copy()}

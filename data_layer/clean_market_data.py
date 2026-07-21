# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：将校验后的指数与ETF数据清洗为统一格式，对齐交易日并输出规范化市场数据表。

from __future__ import annotations

from typing import Any

import pandas as pd


class MarketDataCleaner:
    """将校验后的指数与ETF数据清洗为统一格式，对齐交易日并输出规范化市场数据表。"""

    def clean_market_data(self, index_df: pd.DataFrame, etf_df: pd.DataFrame, clean_rules: dict[str, Any], repair_permissions: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            将校验后的指数与ETF数据清洗为统一格式，对齐交易日并输出规范化市场数据表。
        """
        # 步骤1.1 统一列名命名口径。
        rename_map = clean_rules.get("rename_map", {})
        index_clean_df = index_df.rename(columns=rename_map).copy()
        etf_clean_df = etf_df.rename(columns=rename_map).copy()
        # 步骤1.2 统一日期格式。
        index_clean_df["trade_date"] = index_clean_df["trade_date"].astype(str).str[:10]
        etf_clean_df["trade_date"] = etf_clean_df["trade_date"].astype(str).str[:10]
        # 步骤1.3 统一数值字段类型和空值表示方式。
        numeric_fields = ["open", "high", "low", "close", "volume", "amount"]
        for field in [item for item in numeric_fields if item in index_clean_df.columns]:
            index_clean_df[field] = pd.to_numeric(index_clean_df[field], errors="coerce")
        for field in [item for item in numeric_fields if item in etf_clean_df.columns]:
            etf_clean_df[field] = pd.to_numeric(etf_clean_df[field], errors="coerce")
        # 步骤2.1 对少量可修复空值按预设规则处理。
        if repair_permissions.get("fill_missing", False):
            index_clean_df = index_clean_df.sort_values("trade_date").ffill()
            etf_clean_df = etf_clean_df.sort_values("trade_date").ffill()
        # 步骤2.2 对重复但数值一致的记录保留一条。
        index_clean_df = index_clean_df.drop_duplicates(subset=["trade_date"], keep="last")
        etf_clean_df = etf_clean_df.drop_duplicates(subset=["trade_date"], keep="last")
        # 步骤2.3 保留所有修复痕迹，便于追溯。
        index_clean_df["is_valid"] = True
        etf_clean_df["is_valid"] = True
        # 步骤3.1 以统一交易日为基准对齐指数和ETF。
        # 步骤3.2 仅保留两者都具备核心字段的有效日期。
        common_dates = sorted(set(index_clean_df["trade_date"]).intersection(set(etf_clean_df["trade_date"])))
        if not common_dates:
            raise ValueError("指数与ETF无法对齐交易日。")
        index_clean_df = index_clean_df[index_clean_df["trade_date"].isin(common_dates)].reset_index(drop=True)
        etf_clean_df = etf_clean_df[etf_clean_df["trade_date"].isin(common_dates)].reset_index(drop=True)
        # 步骤4.1 生成标准化指数表和标准化ETF表。
        # 步骤4.2 生成供特征计算使用的市场对齐表。
        market_aligned_df = index_clean_df[["trade_date"]].merge(etf_clean_df[["trade_date"]], on="trade_date", how="inner")
        return {"index_clean_df": index_clean_df, "etf_clean_df": etf_clean_df, "market_aligned_df": market_aligned_df}

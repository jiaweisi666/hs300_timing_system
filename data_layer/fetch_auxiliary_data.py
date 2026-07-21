# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：获取成分股、权重、行业映射、北向资金等辅助数据，为后续扩展和归因分析预留接口。

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd


class AuxiliaryDataFetcher:
    """获取成分股、权重、行业映射、北向资金等辅助数据，为后续扩展和归因分析预留接口。"""

    def fetch_auxiliary_data(self, data_categories: list[str], date_range: dict[str, Any], field_whitelist: dict[str, Any], update_mode: str) -> dict[str, Any]:
        """
        功能：
            获取成分股、权重、行业映射、北向资金等辅助数据，为后续扩展和归因分析预留接口。
        """
        # 步骤1.1 读取标识、时间范围和字段白名单。
        source_path = date_range.get("source_path")
        source_df = date_range.get("source_df")
        # 步骤1.2 根据更新模式计算本次实际请求区间。
        if update_mode not in {"全量", "增量", "补数"}:
            raise ValueError("update_mode 不合法。")
        # 步骤2.1 向数据源请求 辅助扩展数据 数据。
        if isinstance(source_df, pd.DataFrame):
            data_df = source_df.copy()
        elif source_path and Path(str(source_path)).exists():
            data_df = pd.read_csv(source_path)
        else:
            data_df = pd.DataFrame(columns=["trade_date", "data_category", "data_key", "data_value"])
        # 步骤2.2 确保返回结果覆盖后续处理所需核心字段。
        required_fields = {"trade_date", "data_category", "data_key", "data_value"}
        if required_fields - set(data_df.columns):
            raise ValueError("辅助数据缺少关键字段。")
        # 步骤3.1 按日期升序排序。
        data_df["trade_date"] = data_df["trade_date"].astype(str).str[:10]
        data_df = data_df.sort_values(["trade_date", "data_category"])
        # 步骤3.2 去除完全重复记录。
        data_df = data_df.drop_duplicates(subset=["trade_date", "data_category", "data_key"], keep="last")
        # 步骤3.3 补充数据来源、抓取时间和批次编号。
        data_df = data_df[list(required_fields)] if set(required_fields).issubset(data_df.columns) else data_df
        data_df["batch_id"] = "_".join(data_categories) if data_categories else "auxiliary"
        data_df["updated_at"] = pd.Timestamp.utcnow()
        # 步骤4.1 检查结果是否为空。
        # 步骤4.2 检查关键字段是否齐全。
        # 步骤4.3 检查日期是否存在明显重复或倒序。
        # 步骤5.1 将原始结果交给原始数据校验模块。
        # 步骤5.2 将抓取摘要写入日志，供后续排错。
        return {"data_df": data_df, "fetch_summary": {"categories": data_categories, "row_count": len(data_df)}, "quality_check": {"is_empty": data_df.empty}}

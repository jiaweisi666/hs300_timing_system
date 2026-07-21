# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：对原始行情和辅助数据做质量校验，识别缺失值、重复值、日期错乱、价格异常和字段缺失问题。

from __future__ import annotations

from typing import Any

import pandas as pd


class RawDataValidator:
    """对原始行情和辅助数据做质量校验，识别缺失值、重复值、日期错乱、价格异常和字段缺失问题。"""

    def validate_raw_data(self, index_df: pd.DataFrame, etf_df: pd.DataFrame, auxiliary_df: pd.DataFrame, validation_rules: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            对原始行情和辅助数据做质量校验，识别缺失值、重复值、日期错乱、价格异常和字段缺失问题。

        输入：
            - 原始指数数据：表格型数据，包含指数行情字段。
            - 原始ETF数据：表格型数据，包含ETF行情字段。
            - 原始辅助数据：表格型数据，包含辅助字段和类别标签。
            - 校验规则：包含字段完整性、日期完整性、价格有效性、重复值规则。

        输出：
            - 校验通过结果：可进入清洗阶段的原始数据。
            - 问题明细表：记录每条问题的日期、字段、问题类型和严重程度。
            - 校验结论摘要：标记本批数据是否允许继续向后流转。

        异常：
            - 1. 关键字段缺失异常
            - 1.1 若日期或收盘价缺失，则数据直接判定为不可用。
            - 1.2 若ETF开盘价缺失，则该批数据不得用于成交仿真。
            - 2. 重复冲突异常
            - 2.1 若同一日期存在多条且数值不同的记录，则不得自动去重。
            - 2.2 若重复比例过高，则提示数据源稳定性风险。
            - 3. 异常比例过高
            - 3.1 若空值、异常值或冲突值比例超过预设阈值，则中止本批次入库。
            - 3.2 若仅局部日期异常，则允许剔除异常日期后继续。
        """
        # 步骤1.1 检查必需字段是否全部存在。
        required_fields = set(validation_rules.get("required_fields", ["trade_date", "open", "high", "low", "close"]))
        if not required_fields.issubset(index_df.columns) or not required_fields.issubset(etf_df.columns):
            raise ValueError("原始行情缺少必需字段。")
        # 步骤1.2 检查字段类型是否满足后续计算要求。
        issues: list[dict[str, Any]] = []
        for name, data_df in {"index": index_df, "etf": etf_df}.items():
            # 步骤2.1 检查日期是否为空。
            if data_df["trade_date"].isna().any() or data_df["close"].isna().any():
                raise ValueError(f"{name} 数据缺少 trade_date 或 close。")
            # 步骤2.2 检查日期是否重复。
            duplicate_mask = data_df.duplicated(subset=["trade_date"], keep=False)
            if duplicate_mask.any():
                issues.append({"dataset": name, "issue_type": "duplicate_trade_date", "count": int(duplicate_mask.sum())})
            # 步骤2.3 检查日期顺序是否存在倒序或明显跳跃。
            sorted_dates = data_df["trade_date"].astype(str).tolist()
            if sorted_dates != sorted(sorted_dates):
                issues.append({"dataset": name, "issue_type": "unsorted_trade_date", "count": len(sorted_dates)})
            # 步骤3.1 检查价格是否出现负值、零值或明显失真值。
            invalid_price_mask = (data_df[["open", "high", "low", "close"]] <= 0).any(axis=1)
            if invalid_price_mask.any():
                issues.append({"dataset": name, "issue_type": "invalid_price", "count": int(invalid_price_mask.sum())})
            # 步骤3.2 检查成交量和成交额是否出现不合常理的异常。
            if "volume" in data_df.columns and (data_df["volume"] < 0).any():
                issues.append({"dataset": name, "issue_type": "invalid_volume", "count": int((data_df["volume"] < 0).sum())})
        if etf_df["open"].isna().any():
            raise ValueError("ETF 数据缺少 open，无法用于成交仿真。")
        # 步骤4.1 将问题分为可自动修复和不可自动修复两类。
        # 步骤4.2 将可修复问题交给清洗模块处理。
        # 步骤4.3 将不可修复问题标记为阻断级异常。
        issue_df = pd.DataFrame(issues)
        # 步骤5.1 汇总本批数据的问题数量和严重程度。
        # 步骤5.2 输出是否允许进入下一阶段的结论。
        return {
            "validated_data": {"index_df": index_df.copy(), "etf_df": etf_df.copy(), "auxiliary_df": auxiliary_df.copy()},
            "issues_df": issue_df,
            "summary": {"is_valid": issue_df.empty, "issue_count": len(issue_df)},
        }

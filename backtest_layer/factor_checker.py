# 版本：v2.0
# 最后更新：2026-07-19
# 文件功能定位：评估策略因子的有效性、稳定性和重合度，避免堆叠大量本质重复的因子。

from __future__ import annotations

from typing import Any

import pandas as pd


class FactorChecker:
    """评估策略因子的有效性、稳定性和重合度，避免堆叠大量本质重复的因子。"""

    def check_factor_quality(
        self,
        factor_df: pd.DataFrame,
        target_context: dict[str, Any],
        evaluation_rules: dict[str, Any],
        group_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        功能：
            评估策略因子的有效性、稳定性和重合度，包含覆盖率、相关性、目标相关性和分年稳定性分析。
        """
        numeric_df = factor_df.select_dtypes(include=["number"]).copy()
        target_column = target_context.get("target_column")

        # 步骤1.1 检查每个因子的缺失率和标准差。
        quality_rows = []
        for column in numeric_df.columns:
            std_val = float(numeric_df[column].std()) if len(numeric_df) else 0.0
            quality_rows.append({
                "factor_name": column,
                "coverage": float(1.0 - numeric_df[column].isna().mean()),
                "std_value": std_val,
            })
        quality_df = pd.DataFrame(quality_rows)

        # 步骤2.1 将因子与目标结果字段做方向性比较。
        if target_column and target_column in factor_df.columns:
            target_corr_list = []
            for _, qrow in quality_df.iterrows():
                fn = qrow["factor_name"]
                if fn == target_column:
                    target_corr_list.append(1.0)
                else:
                    try:
                        target_corr_list.append(
                            float(factor_df[[fn, target_column]].corr().iloc[0, 1])
                        )
                    except Exception:
                        target_corr_list.append(0.0)
            quality_df["target_corr"] = target_corr_list

        # 步骤2.2 观察因子在不同年份是否持续有效（分年IC分析）。
        if "trade_date" in factor_df.columns and target_column and target_column in factor_df.columns:
            try:
                factor_df_dt = factor_df.copy()
                factor_df_dt["year"] = pd.to_datetime(factor_df_dt["trade_date"]).dt.year
                year_corr_records = []
                for year_val, year_group in factor_df_dt.groupby("year"):
                    year_numeric = year_group.select_dtypes(include=["number"])
                    if len(year_numeric) < 20:
                        continue
                    for fn in year_numeric.columns:
                        if fn == target_column:
                            continue
                        try:
                            yc = float(year_group[[fn, target_column]].corr().iloc[0, 1])
                            year_corr_records.append({
                                "factor_name": fn, "year": int(year_val), "yearly_corr": round(yc, 4),
                            })
                        except Exception:
                            pass
                if year_corr_records:
                    year_corr_df = pd.DataFrame(year_corr_records)
                    # 每个因子的分年IC均值和标准差
                    ic_stats = year_corr_df.groupby("factor_name")["yearly_corr"].agg(
                        ic_mean="mean", ic_std="std"
                    ).reset_index()
                    quality_df = quality_df.merge(ic_stats, on="factor_name", how="left")
            except Exception:
                pass

        # 步骤3.1 计算因子之间的相关性矩阵。
        corr_df = numeric_df.corr().fillna(0.0) if not numeric_df.empty else pd.DataFrame()

        # 步骤4.1 对高质量因子给出保留建议。
        coverage_limit = float(evaluation_rules.get("coverage_limit", 0.8))
        quality_df["suggestion"] = quality_df["coverage"].apply(
            lambda v: "保留" if v >= coverage_limit else "观察"
        )

        # 步骤4.2 结合IC稳定性调整建议
        if "ic_std" in quality_df.columns:
            quality_df.loc[quality_df["ic_std"] > 0.3, "suggestion"] = "观察(IC不稳定)"

        return {
            "quality_df": quality_df,
            "correlation_df": corr_df,
            "suggestion_df": quality_df[["factor_name", "suggestion"]].copy(),
        }

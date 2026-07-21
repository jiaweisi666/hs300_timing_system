# 版本：v2.0
# 最后更新：2026-07-19
# 文件功能定位：按时间顺序对样本进行训练集和验证集切分，为参数搜索和样本外验证建立统一输入。

from __future__ import annotations

from typing import Any

import pandas as pd


class DatasetSplitter:
    """按时间顺序对样本进行训练集和验证集切分，为参数搜索和样本外验证建立统一输入。"""

    def split_dataset(
        self,
        dataset_df: pd.DataFrame,
        split_config: dict[str, Any],
        date_field_config: dict[str, Any],
        split_mode: str,
    ) -> dict[str, Any]:
        """
        功能：
            按时间顺序对样本进行训练集和验证集切分，支持单次切分和滚动窗口两种模式。
        """
        date_field = date_field_config.get("date_field", "trade_date")
        dataset_df = dataset_df.sort_values(date_field).reset_index(drop=True)
        total_len = len(dataset_df)

        # 步骤1.1 按交易日期对完整历史样本升序排序。
        train_ratio = float(split_config.get("train_ratio", 0.75))
        split_index = int(total_len * train_ratio)

        # 步骤2.1 生成基础切分。
        train_df = dataset_df.iloc[:split_index].copy()
        valid_df = dataset_df.iloc[split_index:].copy()

        if train_df.empty or valid_df.empty:
            raise ValueError("训练集或验证集为空。")

        # 步骤3.1 滚动窗口模式：按步长滑动生成多段训练/验证窗口
        rolling_windows: list[dict[str, Any]] = []
        if split_mode == "rolling":
            train_size = int(split_config.get("train_size", split_index))
            valid_size = int(split_config.get("valid_size", total_len - split_index))
            step_size = int(split_config.get("step_size", valid_size))

            for start in range(0, max(total_len - train_size - valid_size + 1, 0), step_size):
                train_end = start + train_size
                valid_end = train_end + valid_size
                if valid_end > total_len:
                    break
                w_train = dataset_df.iloc[start:train_end].copy()
                w_valid = dataset_df.iloc[train_end:valid_end].copy()
                if w_train.empty or w_valid.empty:
                    continue
                rolling_windows.append({
                    "train_df": w_train,
                    "valid_df": w_valid,
                    "train_start": str(w_train[date_field].iloc[0]),
                    "train_end": str(w_train[date_field].iloc[-1]),
                    "valid_start": str(w_valid[date_field].iloc[0]),
                    "valid_end": str(w_valid[date_field].iloc[-1]),
                })

        # 步骤4.1 输出训练集、验证集和切分摘要。
        return {
            "train_df": train_df,
            "valid_df": valid_df,
            "split_summary": {
                "train_rows": len(train_df),
                "valid_rows": len(valid_df),
                "train_start": str(train_df[date_field].iloc[0]) if not train_df.empty else "",
                "train_end": str(train_df[date_field].iloc[-1]) if not train_df.empty else "",
                "valid_start": str(valid_df[date_field].iloc[0]) if not valid_df.empty else "",
                "valid_end": str(valid_df[date_field].iloc[-1]) if not valid_df.empty else "",
            },
            "rolling_windows": rolling_windows,
        }

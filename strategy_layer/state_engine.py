# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：根据指数特征计算上升状态、中性状态和风险状态，并生成状态切换标记。

from __future__ import annotations

from typing import Any

import pandas as pd


class StateEngine:
    """根据指数特征计算上升状态、中性状态和风险状态，并生成状态切换标记。"""

    def generate_state(self, factor_df: pd.DataFrame, state_config: dict[str, Any], history_state_df: pd.DataFrame, trade_date: str) -> dict[str, Any]:
        """
        功能：
            根据指数特征计算上升状态、中性状态和风险状态，并生成状态切换标记。
        """
        row_df = factor_df[factor_df["trade_date"] == trade_date]
        if row_df.empty:
            raise ValueError(f"指定 trade_date 不存在：{trade_date}")
        row = row_df.iloc[0]
        # 步骤1.1 因子一：指数收盘价大于一百二十日均线。
        # 步骤1.2 因子二：二十日均线大于六十日均线。
        # 步骤1.3 因子三：二十日收益率大于零。
        # 步骤1.4 因子四：六十日最大回撤大于负百分之八。
        # 步骤1.5 因子五：二十日波动率小于六十日波动率的一点二倍。
        up_flags = {"1.1": row["index_close"] > row["index_ma120"], "1.2": row["index_ma20"] > row["index_ma60"], "1.3": row["index_ret20"] > 0, "1.4": row["index_dd60"] > state_config.get("up_dd_limit", -0.08), "1.5": row["index_hv20"] < row["index_hv60"] * state_config.get("up_hv_ratio", 1.2)}
        # 步骤2.1 统计五项上升因子的满足数量。
        # 步骤2.2 若满足数量大于等于四，则将当日标记为上升状态候选。
        up_count = sum(bool(value) for value in up_flags.values())
        # 步骤3.1 因子甲：指数收盘价小于一百二十日均线。
        # 步骤3.2 因子乙：二十日均线小于六十日均线。
        # 步骤3.3 因子丙：二十日收益率小于负百分之三。
        # 步骤3.4 因子丁：六十日最大回撤小于等于负百分之十。
        risk_flags = {"3.1": row["index_close"] < row["index_ma120"], "3.2": row["index_ma20"] < row["index_ma60"], "3.3": row["index_ret20"] < state_config.get("risk_ret_limit", -0.03), "3.4": row["index_dd60"] <= state_config.get("risk_dd_limit", -0.10)}
        # 步骤3.5 统计四项风险因子的满足数量。
        # 步骤3.6 若满足数量大于等于二，则当日直接判定为风险状态，并终止后续状态竞争。
        risk_count = sum(bool(value) for value in risk_flags.values())
        # 步骤4.1 若已命中风险状态，则当日最终状态记为风险状态。
        # 步骤4.2 若未命中风险状态、但命中上升状态候选，则当日最终状态记为上升状态。
        # 步骤4.3 若两类条件都未命中，则当日最终状态记为中性状态。
        previous_state = history_state_df.iloc[-1]["state_name"] if not history_state_df.empty else None
        state_name = "RISK_OFF" if risk_count >= 2 else "UP" if up_count >= 3 else "NEUTRAL"
        # 步骤5.1 读取前一交易日最终状态作为对比基准。
        # 步骤5.2 若当日状态不同于前一日状态，则标记为状态切换，并记录切换前后状态。
        # 步骤5.3 若当日状态与前一日一致，则标记为状态延续。
        state_df = pd.DataFrame([{"trade_date": trade_date, "state_name": state_name, "state_source": "state_engine", "previous_state_name": previous_state, "is_state_switch": previous_state is not None and previous_state != state_name}])
        return {"state_df": state_df, "switch_df": state_df[["trade_date", "previous_state_name", "state_name", "is_state_switch"]].copy(), "detail": {"up_flags": up_flags, "risk_flags": risk_flags, "up_count": up_count, "risk_count": risk_count}}

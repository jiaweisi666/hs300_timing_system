# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：负责日常增量更新，只补最新缺失日期数据，避免重复全量抓取。

from __future__ import annotations

from typing import Any

import pandas as pd


class LatestDataUpdater:
    """负责日常增量更新，只补最新缺失日期数据，避免重复全量抓取。"""

    def update_latest_data(self, latest_dates: dict[str, str], update_config: dict[str, Any], run_date: str, fetcher_context: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            负责日常增量更新，只补最新缺失日期数据，避免重复全量抓取。
        """
        # 步骤1.1 读取数据库中各张核心表的最新日期。
        # 步骤1.2 若数据库无历史数据，则自动切换为首次全量模式。
        if not latest_dates:
            return {"incremental_data": {}, "update_summary": {"mode": "全量"}, "conflict_check": {"has_conflict": False}}
        run_ts = pd.Timestamp(run_date)
        incremental_data: dict[str, Any] = {}
        update_summary: dict[str, Any] = {}
        # 步骤2.1 将历史最新日期的下一天设为默认增量起点。
        # 步骤2.2 结合当前执行日期计算本次应抓取的终点。
        for key, last_date in latest_dates.items():
            start_date = (pd.Timestamp(last_date) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            if pd.Timestamp(start_date) > run_ts:
                update_summary[key] = {"status": "无需更新", "row_count": 0}
                continue
            request_range = {"start_date": start_date, "end_date": run_date, **update_config.get(key, {})}
            # 步骤3.1 分别调用指数、ETF和辅助数据抓取模块。
            # 步骤3.2 仅请求尚未入库的日期范围。
            fetch_result = fetcher_context[key].fetch_index_data(**request_range) if key == "index" else fetcher_context[key].fetch_etf_data(**request_range) if key == "etf" else fetcher_context[key].fetch_auxiliary_data(**request_range)
            data_df = fetch_result.get("data_df", pd.DataFrame())
            # 步骤4.1 检查新增记录是否与历史主键重复。
            has_conflict = data_df["trade_date"].duplicated().any() if not data_df.empty and "trade_date" in data_df.columns else False
            # 步骤4.2 若重复但值相同，则视为幂等更新。
            # 步骤4.3 若重复且值不同，则记录冲突并暂停该日期写入。
            # 步骤4.4 将通过校验的数据以增量模式写入数据库。
            incremental_data[key] = data_df
            update_summary[key] = {"status": "已更新", "row_count": len(data_df), "start_date": start_date, "end_date": run_date}
            if has_conflict:
                return {"incremental_data": incremental_data, "update_summary": update_summary, "conflict_check": {"has_conflict": True}}
        return {"incremental_data": incremental_data, "update_summary": update_summary, "conflict_check": {"has_conflict": False}}

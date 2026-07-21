# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：获取沪深300指数日线数据，为市场状态识别和状态切换分析提供原始输入。

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd


class IndexDataFetcher:
    """获取沪深300指数日线数据，为市场状态识别和状态切换分析提供原始输入。"""

    def fetch_index_data(self, index_code: str, date_range: dict[str, Any], field_whitelist: list[str], update_mode: str) -> dict[str, Any]:
        """
        功能：
            获取沪深300指数日线数据，为市场状态识别和状态切换分析提供原始输入。
        """
        # 步骤1.1 读取标识、时间范围和字段白名单。
        start_date = str(date_range.get("start_date", ""))
        end_date = str(date_range.get("end_date", ""))
        source_type = date_range.get("source_type", "")
        source_path = date_range.get("source_path")
        source_df = date_range.get("source_df")
        # 步骤1.2 根据更新模式计算本次实际请求区间。
        if update_mode not in {"全量", "增量", "补数"}:
            raise ValueError("update_mode 不合法。")
        # 步骤2.1 向数据源请求 沪深300指数日线 数据。
        if isinstance(source_df, pd.DataFrame):
            data_df = source_df.copy()
        elif source_path and Path(str(source_path)).exists():
            data_df = pd.read_csv(source_path)
        elif source_type == "akshare":
            import requests as _requests
            _orig_get = _requests.get
            def _no_proxy_get(url, **kwargs):
                kwargs["proxies"] = {"http": None, "https": None}
                kwargs["verify"] = False
                return _orig_get(url, **kwargs)
            _requests.get = _no_proxy_get
            try:
                import akshare as ak
                raw_df = ak.stock_zh_index_daily(symbol=f"sh{index_code}")
            finally:
                _requests.get = _orig_get
            raw_df = raw_df.rename(columns={
                "date": "trade_date",
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "volume",
            })
            raw_df["trade_date"] = raw_df["trade_date"].astype(str).str[:10]
            if start_date:
                raw_df = raw_df[raw_df["trade_date"] >= start_date]
            if end_date:
                raw_df = raw_df[raw_df["trade_date"] <= end_date]
            data_df = raw_df[["trade_date", "open", "high", "low", "close", "volume"]].copy()
        elif source_type == "baostock":
            import pandas as _pd
            if not hasattr(_pd.DataFrame, "append"):
                _pd.DataFrame.append = lambda self, other, **kw: _pd.concat([self, other], **kw)
            import baostock as bs
            bs.login()
            try:
                rs = bs.query_history_k_data_plus(
                    f"sh.{index_code}",
                    "date,open,high,low,close,volume,amount",
                    start_date=start_date if start_date else "2018-01-01",
                    end_date=end_date if end_date else "2026-12-31",
                    frequency="d",
                    adjustflag="3",
                )
                raw_df = rs.get_data()
            finally:
                bs.logout()
            if not raw_df.empty:
                raw_df = raw_df.rename(columns={
                    "date": "trade_date",
                    "open": "open",
                    "high": "high",
                    "low": "low",
                    "close": "close",
                    "volume": "volume",
                    "amount": "amount",
                })
                raw_df["trade_date"] = raw_df["trade_date"].astype(str).str[:10]
                for col in ["open", "high", "low", "close", "volume", "amount"]:
                    raw_df[col] = raw_df[col].astype(float)
            data_df = raw_df[field_whitelist].copy() if not raw_df.empty else raw_df
        else:
            data_df = pd.DataFrame(columns=field_whitelist)
        # 步骤2.2 确保返回结果覆盖后续处理所需核心字段。
        if data_df.empty and update_mode == "全量":
            raise ValueError("指数全量抓取结果为空。")
        if set(["trade_date", "close"]) - set(data_df.columns):
            raise ValueError("指数数据缺少关键字段。")
        # 步骤3.1 按日期升序排序。
        data_df["trade_date"] = data_df["trade_date"].astype(str).str[:10]
        data_df = data_df.sort_values("trade_date")
        # 步骤3.2 去除完全重复记录。
        data_df = data_df.drop_duplicates(subset=["trade_date"], keep="last")
        # 步骤3.3 补充数据来源、抓取时间和批次编号。
        data_df = data_df[field_whitelist] if set(field_whitelist).issubset(data_df.columns) else data_df
        data_df["source_name"] = "local_source"
        data_df["batch_id"] = f"{index_code}_{start_date}_{end_date}"
        data_df["updated_at"] = pd.Timestamp.utcnow()
        # 步骤4.1 检查结果是否为空。
        # 步骤4.2 检查关键字段是否齐全。
        # 步骤4.3 检查日期是否存在明显重复或倒序。
        # 步骤5.1 将原始结果交给原始数据校验模块。
        # 步骤5.2 将抓取摘要写入日志，供后续排错。
        return {"data_df": data_df, "fetch_summary": {"index_code": index_code, "row_count": len(data_df)}, "quality_check": {"is_empty": data_df.empty}}

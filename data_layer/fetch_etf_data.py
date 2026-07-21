# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：获取沪深300ETF日线数据，为突破判定、波动单位计算、仓位管理和成交仿真提供原始输入。

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd


class ETFDataFetcher:
    """获取沪深300ETF日线数据，为突破判定、波动单位计算、仓位管理和成交仿真提供原始输入。"""

    def fetch_etf_data(self, etf_code: str, date_range: dict[str, Any], field_whitelist: list[str], update_mode: str) -> dict[str, Any]:
        """
        功能：
            获取沪深300ETF日线数据，为突破判定、波动单位计算、仓位管理和成交仿真提供原始输入。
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
        # 步骤2.1 向数据源请求 ETF 日线 数据。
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
                raw_df = ak.fund_etf_hist_em(symbol=etf_code, period="daily", adjust="qfq")
            finally:
                _requests.get = _orig_get
            raw_df = raw_df.rename(columns={
                "日期": "trade_date",
                "开盘": "open",
                "最高": "high",
                "最低": "low",
                "收盘": "close",
                "成交量": "volume",
                "成交额": "amount",
            })
            raw_df["trade_date"] = raw_df["trade_date"].astype(str).str[:10]
            if start_date:
                raw_df = raw_df[raw_df["trade_date"] >= start_date]
            if end_date:
                raw_df = raw_df[raw_df["trade_date"] <= end_date]
            data_df = raw_df[field_whitelist].copy()
        elif source_type == "sina":
            import akshare as ak
            raw_df = ak.fund_etf_hist_sina(symbol=f"sh{etf_code}")
            if not raw_df.empty:
                raw_df = raw_df.rename(columns={
                    "date": "trade_date",
                    "open": "open",
                    "high": "high",
                    "low": "low",
                    "close": "close",
                    "volume": "volume",
                })
                raw_df["trade_date"] = raw_df["trade_date"].astype(str).str[:10]
                if "amount" not in raw_df.columns:
                    raw_df["amount"] = raw_df["close"].astype(float) * raw_df["volume"].astype(float)
                if start_date:
                    raw_df = raw_df[raw_df["trade_date"] >= start_date]
                if end_date:
                    raw_df = raw_df[raw_df["trade_date"] <= end_date]
            data_df = raw_df[field_whitelist].copy() if not raw_df.empty else raw_df
        else:
            data_df = pd.DataFrame(columns=field_whitelist)
        # 步骤2.2 确保返回结果覆盖后续处理所需核心字段。
        required_fields = {"trade_date", "open", "high", "low", "close"}
        if data_df.empty and update_mode == "全量":
            raise ValueError("ETF 全量抓取结果为空。")
        if required_fields - set(data_df.columns):
            raise ValueError("ETF 数据缺少关键字段。")
        # 步骤3.1 按日期升序排序。
        data_df["trade_date"] = data_df["trade_date"].astype(str).str[:10]
        data_df = data_df.sort_values("trade_date")
        # 步骤3.2 去除完全重复记录。
        data_df = data_df.drop_duplicates(subset=["trade_date"], keep="last")
        # 步骤3.3 补充数据来源、抓取时间和批次编号。
        data_df = data_df[field_whitelist] if set(field_whitelist).issubset(data_df.columns) else data_df
        data_df["source_name"] = "local_source"
        data_df["batch_id"] = f"{etf_code}_{start_date}_{end_date}"
        data_df["updated_at"] = pd.Timestamp.utcnow()
        # 步骤4.1 检查结果是否为空。
        # 步骤4.2 检查关键字段是否齐全。
        # 步骤4.3 检查日期是否存在明显重复或倒序。
        # 步骤5.1 将原始结果交给原始数据校验模块。
        # 步骤5.2 将抓取摘要写入日志，供后续排错。
        return {"data_df": data_df, "fetch_summary": {"etf_code": etf_code, "row_count": len(data_df)}, "quality_check": {"is_empty": data_df.empty}}

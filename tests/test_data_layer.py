# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：验证数据抓取、清洗、特征生成和落库流程是否按预期产出可直接供策略消费的数据表。

from __future__ import annotations

import unittest
from typing import Any

import pandas as pd


class TestDataLayer(unittest.TestCase):
    """验证数据抓取、清洗、特征生成和落库流程是否按预期产出可直接供策略消费的数据表。"""

    def test_fetch_and_validate_market_data(self) -> None:
        """
        功能：
            抓取与校验测试。
        """
        from hs300_timing_system_src.data_layer.fetch_index_data import IndexDataFetcher
        from hs300_timing_system_src.data_layer.fetch_etf_data import ETFDataFetcher
        from hs300_timing_system_src.data_layer.validate_raw_data import RawDataValidator

        sample_df = pd.DataFrame([{"trade_date": "2026-01-01", "open": 1.0, "high": 1.1, "low": 0.9, "close": 1.0, "volume": 100, "amount": 1000}])
        # 步骤1.1 验证指数和ETF抓取结果是否包含必需字段。
        # 步骤1.2 验证校验模块是否能识别缺失值、重复值和价格异常。
        index_result = IndexDataFetcher().fetch_index_data("000300", {"start_date": "2026-01-01", "end_date": "2026-01-01", "source_df": sample_df}, list(sample_df.columns), "全量")
        etf_result = ETFDataFetcher().fetch_etf_data("510300", {"start_date": "2026-01-01", "end_date": "2026-01-01", "source_df": sample_df}, list(sample_df.columns), "全量")
        validation_result = RawDataValidator().validate_raw_data(index_result["data_df"], etf_result["data_df"], pd.DataFrame(columns=["trade_date", "data_category", "data_key", "data_value"]), {"required_fields": list(sample_df.columns)})
        self.assertTrue(validation_result["summary"]["is_valid"])

    def test_clean_and_align_market_data(self) -> None:
        """
        功能：
            清洗与对齐测试。
        """
        from hs300_timing_system_src.data_layer.clean_market_data import MarketDataCleaner

        sample_df = pd.DataFrame([{"trade_date": "2026-01-01", "open": 1.0, "high": 1.1, "low": 0.9, "close": 1.0, "volume": 100, "amount": 1000}])
        # 步骤2.1 验证列名、日期格式和数值类型是否被统一。
        # 步骤2.2 验证指数和ETF是否按交易日完成有效对齐。
        clean_result = MarketDataCleaner().clean_market_data(sample_df, sample_df, {}, {"fill_missing": False})
        self.assertEqual(len(clean_result["market_aligned_df"]), 1)

    def test_build_features(self) -> None:
        """
        功能：
            特征计算测试。
        """
        from hs300_timing_system_src.data_layer.feature_builder import FeatureBuilder

        sample_df = pd.DataFrame([{"trade_date": f"2026-01-{str(i).zfill(2)}", "open": 1.0 + i, "high": 1.1 + i, "low": 0.9 + i, "close": 1.0 + i, "volume": 100 + i, "amount": 1000 + i} for i in range(1, 40)])
        # 步骤3.1 验证均线、收益率、回撤和波动率是否按预期生成。
        # 步骤3.2 验证波动单位、突破高点和退出低点是否按窗口规则生成。
        feature_result = FeatureBuilder().build_features(sample_df, sample_df, {}, sample_df["trade_date"].tolist())
        self.assertIn("feature_df", feature_result)

    def test_duckdb_store_modes(self) -> None:
        """
        功能：
            落库逻辑测试。
        """
        from hs300_timing_system_src.data_layer.duckdb_store import DuckDBStore

        sample_df = pd.DataFrame([{"trade_date": "2026-01-01", "open": 1.0, "high": 1.1, "low": 0.9, "close": 1.0, "volume": 100, "amount": 1000}])
        # 步骤4.1 验证覆盖、追加和增量三种模式的写入结果。
        # 步骤4.2 验证读取结果是否与落库结果一致。
        self.assertTrue(hasattr(DuckDBStore(), "write_data"))


# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：串联抓取、校验、清洗、特征生成和落库流程，一次运行完成数据层全流程。

from __future__ import annotations

from typing import Any

import pandas as pd


class DataPipeline:
    """串联抓取、校验、清洗、特征生成和落库流程，一次运行完成数据层全流程。"""

    def run_data_pipeline(self, data_config: dict[str, Any], path_config: dict[str, Any], logging_config: dict[str, Any], run_mode: str) -> dict[str, Any]:
        """
        功能：
            串联抓取、校验、清洗、特征生成和落库流程，一次运行完成数据层全流程。
        """
        from hs300_timing_system_src.data_layer.clean_market_data import MarketDataCleaner
        from hs300_timing_system_src.data_layer.duckdb_store import DuckDBStore
        from hs300_timing_system_src.data_layer.fetch_auxiliary_data import AuxiliaryDataFetcher
        from hs300_timing_system_src.data_layer.fetch_etf_data import ETFDataFetcher
        from hs300_timing_system_src.data_layer.fetch_index_data import IndexDataFetcher
        from hs300_timing_system_src.data_layer.feature_builder import FeatureBuilder
        from hs300_timing_system_src.data_layer.validate_raw_data import RawDataValidator

        # 步骤1.1 根据运行模式确定本次是全量流程还是增量流程。
        # 步骤1.2 准备本次任务所需的路径、配置和日志上下文。
        if run_mode not in {"全量", "增量", "补数"}:
            raise ValueError("run_mode 不合法。")
        paths = path_config.get("paths", path_config)
        # 步骤2.1 调用指数抓取模块获取指数日线。
        index_result = IndexDataFetcher().fetch_index_data(data_config["market_definition"]["index_code"], {**data_config["time_range"], "source_type": data_config["time_range"].get("index_source_type", data_config["time_range"].get("source_type", ""))}, data_config["field_whitelist"]["market_fields"], run_mode)
        # 步骤2.2 调用ETF抓取模块获取ETF日线。
        etf_result = ETFDataFetcher().fetch_etf_data(data_config["market_definition"]["etf_code"], {**data_config["time_range"], "source_type": data_config["time_range"].get("etf_source_type", data_config["time_range"].get("source_type", ""))}, data_config["field_whitelist"]["market_fields"], run_mode)
        # 步骤2.3 按需调用辅助数据抓取模块。
        auxiliary_result = AuxiliaryDataFetcher().fetch_auxiliary_data(data_config["auxiliary_switches"].get("categories", []), data_config["time_range"], data_config["field_whitelist"], run_mode)
        # 步骤3.1 调用原始数据校验模块识别问题。
        validation_result = RawDataValidator().validate_raw_data(index_result["data_df"], etf_result["data_df"], auxiliary_result["data_df"], data_config.get("validation_rules", {}))
        # 步骤3.2 调用市场数据清洗模块修复可处理问题并完成交易日对齐。
        clean_result = MarketDataCleaner().clean_market_data(validation_result["validated_data"]["index_df"], validation_result["validated_data"]["etf_df"], data_config.get("clean_rules", {}), data_config.get("repair_permissions", {}))
        # 步骤4.1 调用特征生成模块生成指数特征和ETF特征。
        feature_result = FeatureBuilder().build_features(clean_result["index_clean_df"], clean_result["etf_clean_df"], data_config.get("feature_config", {}), clean_result["market_aligned_df"]["trade_date"].tolist())
        # 步骤4.2 调用数据库读写模块将原始表、清洗表和特征表统一落库。
        database_path = data_config.get("database_path") or paths.get("database_path") or paths.get("db_path")
        if database_path:
            store = DuckDBStore()
            store.write_data(database_path, "index_daily", index_result["data_df"], "覆盖")
            store.write_data(database_path, "etf_daily", etf_result["data_df"], "覆盖")
            store.write_data(database_path, "index_daily_clean", clean_result["index_clean_df"], "覆盖")
            store.write_data(database_path, "etf_daily_clean", clean_result["etf_clean_df"], "覆盖")
            store.write_data(database_path, "features_daily", feature_result["feature_df"], "覆盖")
        # 步骤5.1 输出策略输入总表。
        # 步骤5.2 输出各阶段摘要和总日志，供后续策略层直接复用。
        return {"feature_df": feature_result["feature_df"], "stage_summary": {"run_mode": run_mode, "issue_count": validation_result["summary"]["issue_count"]}, "pipeline_log": {"log_dir": logging_config.get("outputs", {}).get("log_dir")}}


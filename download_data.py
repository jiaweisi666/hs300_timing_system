"""
download_data.py — 下载沪深300指数与ETF真实日线数据到DuckDB
===========================================================
数据源：akshare → 校验 → 清洗 → 特征工程 → 落库 DuckDB
数据库位置：database/hs300_timing_system_src.duckdb
"""

from __future__ import annotations

from hs300_timing_system_src.config.default_config import build_default_config
from hs300_timing_system_src.data_layer.data_pipeline import DataPipeline


def main() -> None:
    print("=" * 60)
    print("  沪深300真实数据下载（数据源：akshare）")
    print("=" * 60)

    # ── 1. 构建配置，注入真实数据源 ──
    cfg = build_default_config()
    cfg["data_config"]["time_range"]["index_source_type"] = "baostock"
    cfg["data_config"]["time_range"]["etf_source_type"] = "sina"
    cfg["data_config"]["time_range"]["start_date"] = "2018-01-01"
    cfg["data_config"]["time_range"]["end_date"] = "2026-12-31"

    db_path = cfg["path_config"]["paths"]["database_path"]
    print(f"  数据源  : 指数=baostock  |  ETF=sina(akshare)")
    print(f"  数据范围：2018-01-01 ~ 2026-12-31（约 8 年）")
    print(f"  目标数据库：{db_path}")

    # ── 2. 执行全量数据流水线 ──
    pipeline = DataPipeline()
    result = pipeline.run_data_pipeline(
        data_config=cfg["data_config"],
        path_config=cfg["path_config"],
        logging_config=cfg["logging_config"],
        run_mode="全量",
    )

    feature_df = result["feature_df"]
    issue_count = result["stage_summary"]["issue_count"]

    print(f"\n  数据下载 → 校验 → 清洗 → 特征工程 完成")
    print(f"  特征表行数    : {len(feature_df)}")
    print(f"  校验警告数    : {issue_count}")
    print(f"  可交易日期数  : {int(feature_df['is_trade_ready'].sum())}")
    print(f"  数据库已更新  : {db_path}")
    print("\n" + "=" * 60)
    print("  下载完成")
    print("=" * 60)


if __name__ == "__main__":
    main()

# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：作为数据层执行入口，一键完成抓取、校验、清洗、特征生成和落库。

from __future__ import annotations

from typing import Any


def run_data_pipeline(run_config: dict[str, Any], run_mode: str, pipeline_context: dict[str, Any], output_context: dict[str, Any]) -> dict[str, Any]:
    """
    功能：
        作为数据层执行入口，一键完成抓取、校验、清洗、特征生成和落库。
    """
    from hs300_timing_system_src.data_layer.data_pipeline import DataPipeline

    # 步骤1.1 加载路径配置、数据配置和日志配置。
    # 步骤1.2 识别本次执行模式和目标日期区间。
    path_config = run_config.get("path_config", {})
    data_config = run_config.get("data_config", {})
    logging_config = run_config.get("logging_config", {})
    # 步骤2.1 调用数据层总流程。
    # 步骤2.2 依次完成抓取、校验、清洗、特征生成和落库。
    result = DataPipeline().run_data_pipeline(data_config, path_config, logging_config, run_mode)
    # 步骤3.1 汇总各阶段成功与失败信息。
    # 步骤3.2 记录本次新增或更新的日期区间与数据规模。
    # 步骤4.1 输出执行结果和摘要。
    # 步骤4.2 将关键日志写入日志目录，供后续排错。
    return {"result": result, "output_context": output_context, "summary": result.get("stage_summary", {})}


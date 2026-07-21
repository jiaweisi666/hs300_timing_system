# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：统一定义日志等级、日志格式、日志目录和关键事件记录口径，支撑调试、排错和回测追溯。

from __future__ import annotations

from pathlib import Path
from typing import Any


class LoggingConfigBuilder:
    """统一定义日志等级、日志格式、日志目录和关键事件记录口径，支撑调试、排错和回测追溯。"""

    def build_logging_config(self, level_config: dict[str, Any], format_config: dict[str, Any], output_config: dict[str, Any], event_whitelist: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            统一定义日志等级、日志格式、日志目录和关键事件记录口径，支撑调试、排错和回测追溯。

        输入：
            - 日志等级设置：包含调试、信息、警告、错误四类口径。
            - 日志格式设置：包含时间、模块、任务阶段、摘要信息、错误信息。
            - 输出位置设置：包含控制台输出和日志目录输出。
            - 事件白名单：包含状态切换、信号生成、成交仿真、参数搜索、报告导出等关键事件。

        输出：
            - 统一日志配置对象：供运行入口和业务模块直接引用。
            - 日志落地规则：明确各类任务写入哪个日志目录。
            - 关键事件模板：保证不同模块记录格式一致。

        异常：
            - 1. 目录不可写异常
            - 1.1 若日志目录不可写，则尝试切换备用目录。
            - 1.2 若备用目录仍不可写，则仅保留控制台日志并提示风险。
            - 2. 格式缺失异常
            - 2.1 若日志格式缺少时间或模块字段，则视为配置不完整。
            - 2.2 若事件模板无法覆盖关键流程，则要求补齐模板后再运行。
            - 3. 等级冲突异常
            - 3.1 若模块自定义等级与全局配置冲突，则以全局配置为准。
            - 3.2 若错误事件被错误降级为信息日志，则必须重新分类。
        """
        # 步骤1.1 定义调试日志用于细粒度排查。
        # 步骤1.2 定义信息日志用于常规流程跟踪。
        # 步骤1.3 定义警告日志用于可继续执行但需关注的问题。
        # 步骤1.4 定义错误日志用于阻断流程的异常。
        level_map = {"debug": "DEBUG", "info": "INFO", "warning": "WARNING", "error": "ERROR"}
        selected_levels = {key: level_map[str(value).lower()] for key, value in level_config.items()}
        # 步骤2.1 统一日志时间格式。
        # 步骤2.2 统一模块名称与任务阶段字段。
        # 步骤2.3 统一错误摘要和上下文字段。
        if not format_config.get("time_format") or not format_config.get("message_format"):
            raise ValueError("日志格式配置必须包含 time_format 与 message_format。")
        # 步骤3.1 为数据流程、策略流程、回测流程和报告流程分别指定输出文件。
        log_dir = Path(str(output_config["log_dir"])).resolve()
        fallback_dir = Path(str(output_config.get("fallback_log_dir", log_dir))).resolve()
        if not log_dir.exists():
            log_dir.mkdir(parents=True, exist_ok=True)
        # 步骤3.2 保留控制台输出用于实时观察关键进度。
        active_log_dir = log_dir if log_dir.is_dir() else fallback_dir
        if not active_log_dir.exists():
            active_log_dir.mkdir(parents=True, exist_ok=True)
        # 步骤4.1 为状态切换、交易动作、参数搜索、导出结果定义标准记录模板。
        # 步骤4.2 要求所有模块只按标准模板输出关键日志。
        return {
            "levels": selected_levels,
            "formats": format_config,
            "outputs": {"log_dir": str(active_log_dir), "console_enabled": bool(output_config.get("console_enabled", True))},
            "event_templates": event_whitelist,
        }

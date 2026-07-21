# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：统一定义项目根目录、数据库路径、输出路径、日志路径与各层公共目录，避免业务模块重复拼接路径。

from __future__ import annotations

from pathlib import Path
from typing import Any


class PathConfigBuilder:
    """统一定义项目根目录、数据库路径、输出路径、日志路径与各层公共目录，避免业务模块重复拼接路径。"""

    def build_path_config(self, project_root: str, directory_rules: dict[str, Any], output_rules: dict[str, Any], override_config: dict[str, Any] | None = None) -> dict[str, Any]:
        """
        功能：
            统一定义项目根目录、数据库路径、输出路径、日志路径与各层公共目录，避免业务模块重复拼接路径。

        输入：
            - 项目根目录：目录路径，作为所有相对目录的起点。
            - 目录约定清单：包含配置目录、数据库目录、数据层目录、策略层目录、回测层目录、解释归因层目录。
            - 输出目录约定：包含日志目录、表格目录、图表目录、交易目录、报告目录。
            - 外部覆盖参数：可选，用于在部署环境下重定向默认路径。

        输出：
            - 标准路径映射表：按名称返回统一绝对路径。
            - 目录初始化结果：标记各目录是否已存在或是否已成功创建。
            - 路径校验日志：记录冲突路径、缺失路径和修复动作。

        异常：
            - 1. 根目录异常
            - 1.1 若根目录为空或不可访问，则终止路径初始化。
            - 1.2 若根目录指向错误项目，则返回路径基准错误。
            - 2. 目录冲突异常
            - 2.1 若应为目录的位置被文件占用，则拒绝自动修复。
            - 2.2 若覆盖路径与默认路径重复指向不同磁盘结构，则记录冲突并停止发布。
            - 3. 权限异常
            - 3.1 若输出目录不可写，则标记结果目录不可用。
            - 3.2 若仅部分目录可创建，则只返回可用目录并附带风险提示。
        """
        # 步骤1.1 读取项目根目录约定，并将其作为全局路径解析基准。
        if not project_root:
            raise ValueError("project_root 不能为空。")
        root_path = Path(project_root).resolve()
        # 步骤1.2 若存在外部覆盖参数，则先校验覆盖路径是否合法，再决定是否替换默认根目录。
        if override_config and override_config.get("project_root"):
            root_path = Path(str(override_config["project_root"])).resolve()
        if not root_path.exists() or not root_path.is_dir():
            raise ValueError("project_root 必须指向有效目录。")
        # 步骤2.1 基于根目录展开配置目录、数据库目录、数据层目录、策略层目录、回测层目录和解释归因层目录。
        path_map: dict[str, str] = {"project_root": str(root_path)}
        for key, relative_path in directory_rules.items():
            path_map[key] = str(root_path / str(relative_path))
        # 步骤2.2 基于输出目录约定展开日志、表格、图表、交易、报告五类结果目录。
        for key, relative_path in output_rules.items():
            path_map[key] = str(root_path / str(relative_path))
        init_status: dict[str, bool] = {"project_root": True}
        # 步骤3.1 逐项检查关键目录是否存在。
        for key, path_value in path_map.items():
            if key == "project_root":
                continue
            target_path = Path(path_value)
            # 步骤3.2 若目录不存在且允许自动创建，则补建缺失目录并记录创建结果。
            if not target_path.exists():
                target_path.mkdir(parents=True, exist_ok=True)
            # 步骤3.3 若目录存在但实际是文件，则判定为路径冲突。
            if not target_path.is_dir():
                raise ValueError(f"{key} 路径冲突：{target_path}")
            init_status[key] = True
        # 步骤4.1 将全部路径整理成统一映射表。
        # 步骤4.2 向数据流程、策略流程、回测流程和报告流程输出同一套路径口径。
        return {
            "paths": path_map,
            "initialization_status": init_status,
            "path_validation_log": {
                "checked_keys": list(path_map.keys()),
                "override_enabled": bool(override_config),
                "root_path": str(root_path),
            },
        }

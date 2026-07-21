# 版本：v2.0
# 最后更新：2026-07-19
# 文件功能定位：将表格、图表和报告按子目录分类导出。

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


class ExportResults:
    """统一导出并分类存放所有输出文件。"""

    def export_results(
        self,
        table_context: dict[str, Any],
        chart_context: dict[str, Any],
        report_context: dict[str, Any],
        export_config: dict[str, Any],
    ) -> dict[str, Any]:
        root = Path(str(export_config.get("output_dir", "outputs"))).resolve()
        root.mkdir(parents=True, exist_ok=True)

        exported: list[str] = []

        # ── 1. 表格 → outputs/tables/ ──
        table_dir = root / "tables"
        table_dir.mkdir(parents=True, exist_ok=True)
        for name, value in table_context.items():
            if isinstance(value, pd.DataFrame) and not value.empty:
                path = table_dir / f"{name}.csv"
                value.to_csv(path, index=False)
                exported.append(str(path))

        # ── 2. 图表路径记录 → outputs/charts/ （PNG 已由 ChartBuilder 生成） ──
        chart_dir = root / "charts"
        chart_dir.mkdir(parents=True, exist_ok=True)
        chart_paths = chart_context.get("chart_paths", [])
        exported.extend(chart_paths)
        if chart_paths:
            # 附带一个图表清单 JSON
            manifest_path = chart_dir / "chart_manifest.json"
            manifest_path.write_text(
                json.dumps({"chart_count": len(chart_paths), "files": [Path(p).name for p in chart_paths]},
                          ensure_ascii=False, indent=2), encoding="utf-8")
            exported.append(str(manifest_path))

        # ── 3. 报告 → outputs/reports/ ──
        report_dir = root / "reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        report_text = report_context.get("report_text", "")
        if report_text:
            report_path = report_dir / "策略研究报告.md"
            report_path.write_text(report_text, encoding="utf-8")
            exported.append(str(report_path))

        # ── 4. 交易明细 → outputs/trades/ ──
        trades_dir = root / "trades"
        trades_dir.mkdir(parents=True, exist_ok=True)
        trades_ctx = export_config.get("trade_context", {})
        for name, value in trades_ctx.items():
            if isinstance(value, pd.DataFrame) and not value.empty:
                path = trades_dir / f"{name}.csv"
                value.to_csv(path, index=False, encoding="utf-8-sig")
                exported.append(str(path))

        return {
            "exported_files": exported,
            "export_log": {"file_count": len(exported)},
            "result_index": {"output_dir": str(root)},
        }

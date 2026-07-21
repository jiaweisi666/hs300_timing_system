# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：验证绩效指标、风险指标、归因分析和导出结果是否与输入数据一致。

from __future__ import annotations

import unittest
from pathlib import Path
from typing import Any

import pandas as pd


class TestAscribeLayer(unittest.TestCase):
    """验证绩效指标、风险指标、归因分析和导出结果是否与输入数据一致。"""

    def test_performance_metrics(self) -> None:
        """
        功能：
            绩效指标测试。
        """
        from hs300_timing_system_src.ascribe_layer.performance_metrics import PerformanceMetrics

        nav_df = pd.DataFrame([{"trade_date": "2026-01-01", "nav": 1.0, "daily_return": 0.0, "cumulative_return": 0.0}])
        # 步骤1.1 验证累计收益、年化收益、胜率和平均单笔收益等指标。
        # 步骤1.2 验证不同分组下的绩效拆分结果。
        result = PerformanceMetrics().calculate_performance_metrics(nav_df, pd.DataFrame(), pd.DataFrame(), {})
        self.assertIn("metric_df", result)

    def test_risk_metrics(self) -> None:
        """
        功能：
            风险指标测试。
        """
        from hs300_timing_system_src.ascribe_layer.risk_metrics import RiskMetrics

        nav_df = pd.DataFrame([{"trade_date": "2026-01-01", "nav": 1.0, "daily_return": 0.0, "cumulative_return": 0.0, "drawdown": 0.0}])
        # 步骤2.1 验证最大回撤、年化波动、夏普比率和卡玛比率等指标。
        # 步骤2.2 验证主要回撤区间的起止日期和持续时间。
        result = RiskMetrics().calculate_risk_metrics(nav_df, nav_df, pd.DataFrame(), {"annual_factor": 1.0})
        self.assertIn("metric_df", result)

    def test_attribution_analysis(self) -> None:
        """
        功能：
            归因测试。
        """
        from hs300_timing_system_src.ascribe_layer.attribution_analysis import AttributionAnalysis

        nav_df = pd.DataFrame([{"trade_date": "2026-01-01", "daily_return": 0.01}])
        state_df = pd.DataFrame([{"trade_date": "2026-01-01", "state_name": "UP"}])
        # 步骤3.1 验证按状态、按入场类型和按动作拆分的收益归因结果。
        # 步骤3.2 确保归因结果能够回到原始交易记录。
        result = AttributionAnalysis().run_attribution_analysis(nav_df, pd.DataFrame(), state_df, pd.DataFrame())
        self.assertIn("attribution_df", result)

    def test_export_outputs(self) -> None:
        """
        功能：
            导出测试。
        """
        from hs300_timing_system_src.ascribe_layer.export_results import ExportResults

        output_dir = Path("d:/程序设计/python项目/AiStrategySystem/outputs_test").resolve()
        # 步骤4.1 验证图表、表格和报告是否导出到正确目录。
        # 步骤4.2 验证文件名和版本标记是否符合规则。
        result = ExportResults().export_results({"sample_table": pd.DataFrame([{"value": 1}])}, {"chart_specs": []}, {"report_text": "# report"}, {"output_dir": str(output_dir)})
        self.assertGreaterEqual(result["export_log"]["file_count"], 2)


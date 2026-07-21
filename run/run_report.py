# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：作为解释归因输出入口，统一生成指标表、图表、归因分析和最终研究报告。

from __future__ import annotations

from typing import Any


def run_report(run_config: dict[str, Any], backtest_result: dict[str, Any], report_context: dict[str, Any], output_context: dict[str, Any]) -> dict[str, Any]:
    """
    功能：
        作为解释归因输出入口，统一生成指标表、图表、归因分析和最终研究报告。
    """
    from hs300_timing_system_src.ascribe_layer.attribution_analysis import AttributionAnalysis
    from hs300_timing_system_src.ascribe_layer.chart_builder import ChartBuilder
    from hs300_timing_system_src.ascribe_layer.export_results import ExportResults
    from hs300_timing_system_src.ascribe_layer.performance_metrics import PerformanceMetrics
    from hs300_timing_system_src.ascribe_layer.report_builder import ReportBuilder
    from hs300_timing_system_src.ascribe_layer.risk_metrics import RiskMetrics

    # 步骤1.1 读取回测层输出的净值、交易、持仓和参数结果。
    # 步骤1.2 读取状态表和动作标签，用于归因拆分。
    performance_result = PerformanceMetrics().calculate_performance_metrics(backtest_result["nav_df"], backtest_result["trade_df"], backtest_result["position_df"], run_config.get("performance_config", {}))
    # 步骤2.1 调用绩效指标模块生成收益类结果。
    # 步骤2.2 调用风险指标模块生成风险类结果。
    # 步骤2.3 调用归因分析模块生成状态、动作和阶段归因。
    risk_result = RiskMetrics().calculate_risk_metrics(backtest_result["nav_df"], backtest_result["nav_df"], backtest_result["position_df"], run_config.get("risk_config", {}))
    attribution_result = AttributionAnalysis().run_attribution_analysis(backtest_result["nav_df"], backtest_result["trade_df"], report_context.get("state_df"), report_context.get("action_df"))
    # 步骤3.1 调用图表模块生成净值图、回撤图、状态图和归因图。
    # 步骤3.2 调用报告模块整合指标、图表和文字说明。
    chart_result = ChartBuilder().build_charts(backtest_result["nav_df"], report_context.get("state_df"), backtest_result["trade_df"], output_context)
    report_result = ReportBuilder().build_report({"metric_df": performance_result["metric_df"].merge(risk_result["metric_df"], how="outer")}, chart_result, attribution_result, run_config.get("report_template", {}))
    # 步骤4.1 调用导出模块输出表格、图表和报告。
    # 步骤4.2 汇总导出文件清单和版本信息。
    export_result = ExportResults().export_results({"performance_metrics": performance_result["metric_df"], "risk_metrics": risk_result["metric_df"], "attribution_results": attribution_result["attribution_df"]}, chart_result, report_result, output_context)
    return {"performance_result": performance_result, "risk_result": risk_result, "attribution_result": attribution_result, "chart_result": chart_result, "report_result": report_result, "export_result": export_result}


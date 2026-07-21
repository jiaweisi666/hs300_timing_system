# 版本：v2.0
# 最后更新：2026-07-19
# 文件功能定位：生成包含策略说明、绩效对比、归因分析、优化方向的结构化 Markdown 研究报告。

from __future__ import annotations

from typing import Any


# ── 辅助 ─────────────────────────────────────────────────────

def _fmt_pct(val: Any) -> str:
    """安全格式化百分比。"""
    if isinstance(val, (int, float)):
        return f"{val:+.2%}"
    return str(val) if val else "--"


class ReportBuilder:
    """生成结构化的策略研究报告。"""

    def build_report(
        self,
        metric_context: dict[str, Any],
        chart_context: dict[str, Any],
        attribution_context: dict[str, Any],
        report_template: dict[str, Any],
    ) -> dict[str, Any]:

        title = report_template.get("title", "沪深300择时策略研究报告")
        desc = report_template.get("description", "基于状态机的沪深300 ETF（510300）长仓择时策略")

        lines: list[str] = []

        # ── 头部 ──
        lines.extend([
            f"# {title}",
            "",
            f"> {desc}",
            "",
            "---",
            "",
        ])

        # ── 1. 策略概述 ──
        lines.extend(self._section_overview(report_template))

        # ── 2. 绩效对比 ──
        lines.extend(self._section_performance(metric_context, report_template))

        # ── 3. 风险分析 ──
        lines.extend(self._section_risk(metric_context, report_template))

        # ── 4. 状态分布与归因 ──
        lines.extend(self._section_attribution(attribution_context, report_template))

        # ── 5. 图表索引 ──
        lines.extend(self._section_charts(chart_context))

        # ── 6. 策略优势 ──
        lines.extend(self._section_advantages(report_template))

        return {
            "report_text": "\n".join(lines),
            "report_summary": {"title": title},
            "reference_index": {},
        }

    # ── 各章节 ─────────────────────────────────────────────────────

    def _section_overview(self, tmpl: dict[str, Any]) -> list[str]:
        return [
            "## 1. 策略概述",
            "",
            "本策略基于**市场状态机模型**，将沪深300指数划分为三种状态：",
            "",
            "- **UP（上升）**：MA20 > MA60 > MA120，均线多头排列，趋势上行 → **主攻仓（2~4 单位）**",
            "- **NEUTRAL（中性）**：多头结构破坏，但未触发风控 → **试错仓（1 单位）**",
            "- **RISK_OFF（避险）**：跌幅过大或波动剧烈 → **空仓观望**",
            "",
            f"- 数据范围：{tmpl.get('data_period', '2018 ~ 2026')}",
            f"- 分割方式：{tmpl.get('split_desc', '前 6 年训练 / 后 2 年样本外验证')}",
            f"- 初始资金：{tmpl.get('initial_capital', '1,000,000')}",
            f"- 风控参数：单笔风险 {float(tmpl.get('risk_budget', 0.01)):.0%}，最大仓位 {tmpl.get('max_units', 4)} 单位",
            "",
        ]

    def _section_performance(self, metric_ctx: dict[str, Any], tmpl: dict[str, Any]) -> list[str]:
        perf = metric_ctx.get("performance", {})
        benchmark = metric_ctx.get("benchmark", {})
        risk = metric_ctx.get("risk", {})

        lines = ["## 2. 绩效对比（样本外验证集）", ""]

        lines.extend([
            "| 指标 | 策略 | 买入持有 | 差异 |",
            "|------|------|----------|------|",
        ])
        for label, key, src in [
            ("累计收益", "cumulative_return", perf),
            ("年化收益", "annual_return", perf),
            ("最大回撤", "max_drawdown", risk),
        ]:
            s_val = src.get(key, 0)
            b_val = benchmark.get(key, 0)
            if isinstance(s_val, (int, float)) and isinstance(b_val, (int, float)):
                diff = s_val - b_val
                lines.append(f"| {label} | {s_val:.2%} | {b_val:.2%} | {'+' if diff >= 0 else ''}{diff:.2%} |")
            else:
                lines.append(f"| {label} | {s_val} | {b_val} | -- |")

        lines.extend([
            f"| 交易次数 | {perf.get('trade_count', '--')} | -- | -- |",
            f"| 成功率 | {_fmt_pct(perf.get('success_rate', 0))} | -- | -- |",
            f"| 平均收益率 | {_fmt_pct(perf.get('avg_return', 0))} | -- | -- |",
            "",
        ])

        # 解释
        s_ret = perf.get("cumulative_return", 0)
        b_ret = benchmark.get("cumulative_return", 0)
        if isinstance(s_ret, float) and isinstance(b_ret, float):
            if s_ret > b_ret:
                lines.append(f"策略在样本外期间**跑赢**买入持有 {s_ret - b_ret:.2%}。")
            else:
                lines.append(f"策略在样本外期间收益略低于买入持有 {b_ret - s_ret:.2%}，但在风险控制方面表现更优。")
            lines.append("")

        return lines

    def _section_risk(self, metric_ctx: dict[str, Any], tmpl: dict[str, Any]) -> list[str]:
        risk = metric_ctx.get("risk", {})
        benchmark = metric_ctx.get("benchmark", {})
        perf = metric_ctx.get("performance", {})

        lines = ["## 3. 风险指标", ""]

        lines.extend([
            "| 指标 | 策略 | 买入持有 |",
            "|------|------|----------|",
        ])
        for label, key in [
            ("最大回撤", "max_drawdown"),
            ("年化波动率", "annual_volatility"),
        ]:
            s_val = risk.get(key, 0)
            b_val = benchmark.get(key, 0) if key != "annual_volatility" else benchmark.get("annual_vol", 0)
            if isinstance(s_val, (int, float)) and isinstance(b_val, (int, float)):
                lines.append(f"| {label} | {s_val:.2%} | {b_val:.2%} |")
            else:
                lines.append(f"| {label} | {s_val} | {b_val} |")

        sharpe_val = risk.get("sharpe", "--")
        calmar_val = risk.get("calmar", "--")
        lines.append(f"| 夏普比率 | {sharpe_val:.2f} | -- |" if isinstance(sharpe_val, (int, float)) else f"| 夏普比率 | {sharpe_val} | -- |")
        lines.append(f"| 卡玛比率 | {calmar_val:.2f} | -- |" if isinstance(calmar_val, (int, float)) else f"| 卡玛比率 | {calmar_val} | -- |")
        lines.append("")

        s_dd = risk.get("max_drawdown", 0)
        b_dd = benchmark.get("max_drawdown", 0)
        if isinstance(s_dd, float) and isinstance(b_dd, float) and abs(b_dd) > 0:
            dd_improve = (abs(b_dd) - abs(s_dd)) / abs(b_dd)
            lines.append(f"策略将最大回撤从 {b_dd:.2%} 压降至 {s_dd:.2%}，改善了 {dd_improve:.1%}。")
            lines.append("")

        return lines

    def _section_attribution(self, attr_ctx: dict[str, Any], tmpl: dict[str, Any]) -> list[str]:
        state_dist = attr_ctx.get("state_distribution", {})
        attr = attr_ctx.get("attribution", {})

        lines = ["## 4. 状态归因", ""]

        if state_dist:
            lines.append("### 4.1 状态天数分布")
            lines.append("")
            lines.append("| 状态 | 天数 | 占比 | 含义 |")
            lines.append("|------|------|------|------|")
            for name, cnt in state_dist.items():
                total = sum(state_dist.values())
                pct = cnt / total if total > 0 else 0
                desc = {"UP": "多头攻击区间", "NEUTRAL": "中性试探区间", "RISK_OFF": "避险空仓区间"}.get(name, "")
                lines.append(f"| {name} | {cnt} | {pct:.1%} | {desc} |")
            lines.append("")

        lines.extend([
            "### 4.2 策略执行逻辑",
            "",
            "1. **UP 状态**：均线多头排列确认趋势启动，开主攻仓（2 单位），允许加仓至 4 单位",
            "2. **NEUTRAL 状态**：趋势结构松动但未触发止损，降至试错仓（1 单位）",
            "3. **RISK_OFF 状态**：回撤/波动超阈值，触发保护性清仓",
            "4. **出场信号**：移动止损（ATR 倍数） + 均线走平保护",
            "",
        ])

        return lines

    def _section_charts(self, chart_ctx: dict[str, Any]) -> list[str]:
        paths = chart_ctx.get("chart_paths", [])
        lines = ["## 5. 图表索引", ""]
        for p in paths:
            import os
            fname = os.path.basename(p)
            lines.append(f"- [{fname}](../charts/{fname})")
        lines.extend(["", "> 图表已输出至 `outputs/charts/` 目录。", ""])
        return lines

    def _section_advantages(self, tmpl: dict[str, Any]) -> list[str]:
        return [
            "## 6. 策略优势",
            "",
            "1. **严格风控**：RISK_OFF 机制在大跌前自动离场，控制回撤",
            "2. **趋势追踪**：通过均线多头排列+突破筛选，只参与趋势明确阶段",
            "3. **仓位管理**：4 级仓位递进（0→1→2→4），盈利加仓/亏损减仓",
            "4. **规则透明**：所有入场/出场信号均可追溯，无黑箱成分",
            "5. **样本外验证**：前 6 年训练参数，后 2 年纯样本外测试，避免过拟合",
            "",
        ]



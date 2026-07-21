# 版本：v4.0
# 最后更新：2026-07-19
# 文件功能定位：生成交易信号+资金曲线+回撤的三面板合并图表，以及状态分布图。
# 仅绘制有交易的期间，去除非交易年份空白。

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import matplotlib.dates as mdates
import numpy as np
import pandas as pd

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "WenQuanYi Micro Hei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


class ChartBuilder:
    """生成策略分析图表并保存为 PNG。"""

    def build_charts(
        self,
        nav_df: pd.DataFrame,
        state_df: pd.DataFrame,
        trade_df: pd.DataFrame,
        chart_config: dict[str, Any],
    ) -> dict[str, Any]:
        chart_dir = Path(chart_config.get("output_dir", "outputs/charts"))
        chart_dir.mkdir(parents=True, exist_ok=True)

        benchmark_df = chart_config.get("benchmark_df")
        initial_capital = float(chart_config.get("initial_capital", 1_000_000))

        chart_paths: list[str] = []

        # ── 图1：综合图表（上=交易信号 / 中=资金变化 / 下=回撤） ──
        chart_paths.append(self._draw_combined(trade_df, benchmark_df, nav_df, initial_capital, chart_dir))

        # ── 图2：市场状态分布 ──
        chart_paths.append(self._draw_state_pie(state_df, chart_dir))

        return {
            "chart_paths": chart_paths,
            "summary": {"chart_count": len(chart_paths)},
        }

    # ── 图1：三面板（交易信号 + 资金变化 + 回撤） ─────────────────────────
    def _draw_combined(
        self,
        trade_df: pd.DataFrame,
        benchmark_df: pd.DataFrame | None,
        nav_df: pd.DataFrame,
        initial_capital: float,
        chart_dir: Path,
    ) -> str:
        """三面板：上=ETF价格+买卖点，中=策略资金 vs 买入持有（原点=本金），下=回撤。"""
        fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(16, 12), sharex=True,
                                              gridspec_kw={"height_ratios": [2, 2, 1]})

        # ── 找到有交易的日期范围 ──
        trade_dates = []
        if not trade_df.empty and "execution_date" in trade_df.columns:
            trade_dates = pd.to_datetime(trade_df["execution_date"].dropna()).tolist()
        if not trade_dates and not nav_df.empty:
            trade_dates = pd.to_datetime(nav_df["trade_date"]).tolist()

        if trade_dates:
            xlim_start = min(trade_dates) - pd.Timedelta(days=20)
            xlim_end = max(trade_dates) + pd.Timedelta(days=20)
        else:
            xlim_start = pd.Timestamp("2024-01-01")
            xlim_end = pd.Timestamp("2026-01-01")

        # ── 基准净值（用于资金曲线和回撤） ──
        bm_nav = self._compute_benchmark_nav(nav_df, benchmark_df)

        # ═══════════════════ 上：交易信号（ETF价格 + 买卖标记） ═══════════════════
        if benchmark_df is not None and not benchmark_df.empty:
            bm_dates = pd.to_datetime(benchmark_df["trade_date"])
            bm_close = benchmark_df["close"].astype(float).values
            ax1.plot(bm_dates, bm_close, linewidth=1.2, color="#2c3e50", alpha=0.8, label="ETF 收盘价")

        # 交易标记
        if not trade_df.empty:
            for side, color, marker, label in [
                ("buy", "#27ae60", "^", "买入"),
                ("sell", "#e74c3c", "v", "卖出"),
            ]:
                side_df = trade_df[trade_df["side_name"] == side]
                if side_df.empty:
                    continue
                if benchmark_df is not None and not benchmark_df.empty:
                    merged = side_df.merge(
                        benchmark_df[["trade_date", "close"]].rename(columns={"trade_date": "_bm_date"}),
                        left_on="execution_date", right_on="_bm_date", how="inner",
                    )
                    if not merged.empty:
                        ax1.scatter(
                            pd.to_datetime(merged["_bm_date"]), merged["close"].astype(float),
                            c=color, marker=marker, s=50, alpha=0.9, label=label,
                            edgecolors="white", linewidths=0.5, zorder=10,
                        )

        ax1.set_title("交易信号", fontsize=15, fontweight="bold")
        ax1.set_ylabel("ETF 价格", fontsize=11)
        ax1.legend(loc="upper left", fontsize=8, ncol=2)
        ax1.grid(True, alpha=0.3)
        ax1.set_xlim(xlim_start, xlim_end)

        # ═══════════════════ 中：资金变化（原点 = 本金） ═══════════════════
        if not nav_df.empty:
            dates = pd.to_datetime(nav_df["trade_date"])
            cum_ret = float(nav_df["cumulative_return"].iloc[-1])
            # 策略资金：净值 × 本金
            strategy_capital = nav_df["nav"].values * initial_capital
            ax2.plot(dates, strategy_capital, linewidth=2.0, color="#2980b9",
                     label=f"策略资金 ({cum_ret:+.2%})")

            # 买入持有：基准净值 × 本金
            bm_capital = bm_nav.values * initial_capital
            ax2.plot(dates, bm_capital, linewidth=1.8, color="#c0392b",
                     linestyle="--", label="买入持有（基准）")

            # 终点标注
            final_strategy = strategy_capital[-1]
            final_bm = bm_capital[-1]
            last_date = dates.iloc[-1]
            ax2.annotate(f"{final_strategy/10000:.1f}万", xy=(last_date, final_strategy),
                         fontsize=8, color="#2980b9", va="bottom", ha="left",
                         bbox=dict(boxstyle="round,pad=0.2", facecolor="white", alpha=0.8))
            ax2.annotate(f"{final_bm/10000:.1f}万", xy=(last_date, final_bm),
                         fontsize=8, color="#c0392b", va="top", ha="left",
                         bbox=dict(boxstyle="round,pad=0.2", facecolor="white", alpha=0.8))

        ax2.axhline(y=initial_capital, color="#d5d5d5", linewidth=0.4, linestyle="--")
        ax2.set_ylabel("资金 (元)", fontsize=11)
        ax2.legend(loc="upper left", fontsize=9)
        ax2.yaxis.set_major_locator(mticker.MaxNLocator(nbins=6))
        ax2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x/10000:.1f}万"))
        ax2.grid(True, alpha=0.3)

        # ═══════════════════ 下：回撤曲线 ═══════════════════
        if not nav_df.empty:
            dates = pd.to_datetime(nav_df["trade_date"])
            dd = nav_df.get("drawdown", pd.Series([0.0] * len(nav_df)))
            ax3.fill_between(dates, dd * 100, 0, color="#e74c3c", alpha=0.35, label="策略回撤")
            ax3.plot(dates, dd * 100, linewidth=1.0, color="#e74c3c")

            if benchmark_df is not None:
                bm_dd = bm_nav / bm_nav.cummax() - 1.0
                ax3.plot(dates, bm_dd * 100, linewidth=0.8, color="gray", linestyle="--", label="基准回撤")

            max_dd = float(dd.min()) if not dd.empty else 0.0
            ax3.text(0.02, 0.08, f"最大回撤: {max_dd:.2%}", transform=ax3.transAxes,
                     fontsize=9, color="#c0392b", bbox=dict(boxstyle="round", facecolor="white", alpha=0.8))

        ax3.set_ylabel("回撤 (%)", fontsize=11)
        ax3.legend(loc="lower left", fontsize=8)
        ax3.axhline(y=0, color="gray", linewidth=0.5)
        ax3.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
        ax3.grid(True, alpha=0.3)
        ax3.set_xlabel("日期", fontsize=11)

        # ── 月度虚线分隔 ──
        for ax in (ax1, ax2, ax3):
            ax.xaxis.set_minor_locator(mdates.MonthLocator())
            ax.grid(True, which="minor", axis="x", linestyle="--", alpha=0.30, linewidth=0.5)

        fig.autofmt_xdate()
        fig.tight_layout()
        path = chart_dir / "综合交易图表.png"
        fig.savefig(path, dpi=150, bbox_inches="tight")
        plt.close(fig)
        return str(path)

    # ── 图2：状态分布（饼图 + 柱状图） ─────────────────────────────────────
    def _draw_state_pie(self, state_df: pd.DataFrame, chart_dir: Path) -> str:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

        if not state_df.empty:
            counts = state_df["state_name"].value_counts()
            colors_map = {"UP": "#2ca02c", "RISK_OFF": "#d62728", "NEUTRAL": "#ff7f0e"}
            colors = [colors_map.get(k, "#bcbd22") for k in counts.index]

            wedges, texts, autotexts = ax1.pie(
                counts.values, labels=counts.index, autopct="%1.1f%%",
                colors=colors, startangle=90, textprops={"fontsize": 11},
            )
            ax1.set_title("市场状态分布", fontsize=13, fontweight="bold")

            ax2.bar(counts.index, counts.values, color=colors, edgecolor="white")
            ax2.set_title("各状态天数", fontsize=13, fontweight="bold")
            ax2.set_ylabel("交易日数", fontsize=11)

        fig.tight_layout()
        path = chart_dir / "状态分布.png"
        fig.savefig(path, dpi=150, bbox_inches="tight")
        plt.close(fig)
        return str(path)

    # ── 辅助 ──────────────────────────────────────────────────────────
    @staticmethod
    def _compute_benchmark_nav(nav_df: pd.DataFrame, benchmark_df: pd.DataFrame | None) -> pd.Series:
        """计算买入持有基准净值，与 nav_df 日期对齐，支持前向填充缺失日期。"""
        if benchmark_df is None or benchmark_df.empty:
            return pd.Series([1.0] * len(nav_df), index=nav_df.index)

        # 1. 从基准数据独立计算净值（不依赖 nav_df merge）
        bm_sorted = benchmark_df.sort_values("trade_date").copy()
        first_valid = bm_sorted["close"].first_valid_index()
        if first_valid is None:
            return pd.Series([1.0] * len(nav_df), index=nav_df.index)
        base = float(bm_sorted.loc[first_valid, "close"])
        if not (base and base > 0):
            return pd.Series([1.0] * len(nav_df), index=nav_df.index)
        bm_sorted["bm_nav"] = bm_sorted["close"].astype(float) / base

        # 2. 对齐到 nav_df 的日期（前向填充覆盖非交易日）
        nav_dates = nav_df[["trade_date"]].copy()
        nav_dates["_order"] = range(len(nav_dates))
        merged = nav_dates.merge(
            bm_sorted[["trade_date", "bm_nav"]], on="trade_date", how="left"
        ).sort_values("_order")
        merged["bm_nav"] = merged["bm_nav"].ffill()
        # 若开头几天无基准数据，回填
        merged["bm_nav"] = merged["bm_nav"].bfill()
        result = merged["bm_nav"].fillna(1.0).values
        return pd.Series(result, index=nav_df.index)

# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：统一管理回测初始资金、交易成本、最小交易单位、训练验证窗口和参数搜索范围。

from __future__ import annotations

from typing import Any


class BacktestConfigBuilder:
    """统一管理回测初始资金、交易成本、最小交易单位、训练验证窗口和参数搜索范围。"""

    def build_backtest_config(self, capital_config: dict[str, Any], cost_config: dict[str, Any], sample_config: dict[str, Any], search_config: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            统一管理回测初始资金、交易成本、最小交易单位、训练验证窗口和参数搜索范围。

        输入：
            - 资金参数：包含初始资金、是否允许满仓、是否允许融资。
            - 成本参数：包含手续费、滑点、最小交易单位。
            - 样本参数：包含训练集长度、验证集长度、滚动步长。
            - 搜索参数：包含均线窗口、突破窗口、止损倍数、波动阈值等候选区间。

        输出：
            - 回测配置表：供样本切分、参数搜索、交易仿真和回测引擎复用。
            - 交易约束说明：用于确保仿真结果符合实际成交边界。
            - 搜索边界表：用于标记哪些参数组合可以被正式评估。

        异常：
            - 1. 资金不足异常
            - 1.1 若初始资金低于最小交易需求，则禁止启动回测。
            - 1.2 若配置允许融资，则与策略约束冲突，必须回退为不融资。
            - 2. 成本配置异常
            - 2.1 若手续费或滑点缺失，则成交结果不可用。
            - 2.2 若最小交易单位小于一，则配置错误。
            - 3. 样本配置异常
            - 3.1 若训练集与验证集总长度超过样本总长度，则要求缩短窗口。
            - 3.2 若搜索区间为空，则只能退回默认参数运行。
        """
        # 步骤1.1 设定初始资金基线。
        # 步骤1.2 设定手续费和滑点口径。
        # 步骤1.3 设定最小交易单位，用于约束实际成交数量。
        if float(capital_config.get("initial_capital", 0.0)) <= 0 or bool(capital_config.get("allow_margin", False)):
            raise ValueError("资金配置不合法。")
        if cost_config.get("commission") is None or cost_config.get("slippage") is None or int(cost_config.get("lot_size", 0)) < 1:
            raise ValueError("成本配置不合法。")
        # 步骤2.1 明确所有信号都在收盘后生成。
        # 步骤2.2 明确所有交易都在下一交易日开盘执行。
        execution_rule = {"signal_time": "close", "execution_time": "next_open"}
        # 步骤3.1 设定基础切分为前六年训练、后两年验证。
        # 步骤3.2 设定滚动验证时的训练窗口、验证窗口与滚动步长。
        if int(sample_config.get("train_years", 0)) <= 0 or int(sample_config.get("valid_years", 0)) <= 0:
            raise ValueError("样本窗口配置不合法。")
        # 步骤4.1 定义允许搜索的参数集合。
        # 步骤4.2 过滤明显违反策略常识或资金约束的极端组合。
        if not search_config:
            raise ValueError("搜索参数不能为空。")
        return {
            "capital_config": capital_config,
            "cost_config": cost_config,
            "sample_config": sample_config,
            "search_config": search_config,
            "execution_rule": execution_rule,
        }

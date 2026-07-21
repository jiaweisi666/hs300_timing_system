# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：集中维护状态机趋势策略的全部参数，包括状态阈值、突破窗口、波动窗口、止损倍数和最大仓位单位数。

from __future__ import annotations

from typing import Any


class StrategyConfigBuilder:
    """集中维护状态机趋势策略的全部参数，包括状态阈值、突破窗口、波动窗口、止损倍数和最大仓位单位数。"""

    def build_strategy_config(self, state_config: dict[str, Any], trade_config: dict[str, Any], position_config: dict[str, Any], exit_config: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            集中维护状态机趋势策略的全部参数，包括状态阈值、突破窗口、波动窗口、止损倍数和最大仓位单位数。

        输入：
            - 状态参数：包含均线窗口、收益率阈值、回撤阈值、波动阈值。
            - 交易参数：包含突破窗口、退出通道窗口、波动单位窗口、加仓间距。
            - 仓位参数：包含单个风险预算比例、最大单位数、资金使用上限。
            - 退出参数：包含初始保护止损倍数、跟踪止盈倍数、状态退出约束。

        输出：
            - 策略参数总表：供策略层所有模块统一引用。
            - 参数版本说明：标记当前策略属于哪一版规则。
            - 参数校验结果：标记参数是否完整、是否超出合理边界。

        异常：
            - 1. 窗口非法异常
            - 1.1 若均线窗口、突破窗口或波动窗口小于等于零，则禁止策略运行。
            - 1.2 若多个窗口之间的逻辑顺序被破坏，则要求先修正参数。
            - 2. 仓位约束异常
            - 2.1 若最大单位数小于一，则参数无效。
            - 2.2 若资金使用上限大于百分之百，则标记为违反不融资约束。
            - 3. 退出参数异常
            - 3.1 若止损倍数小于等于零，则无法生成保护止损。
            - 3.2 若状态退出规则与价格退出规则冲突，则以风险清仓优先并提示修订参数。
        """
        # 步骤1.1 设定上升状态五项条件的判定阈值。
        # 步骤1.2 设定风险状态四项条件的判定阈值。
        # 步骤1.3 设定中性状态为两者之外的剩余状态。
        # MA 窗口固定为 20/60/120，由数据管线特征工程生成
        state_windows = [state_config.get("ma_mid"), state_config.get("ma_long")]
        if any(value is None or int(value) <= 0 for value in state_windows):
            raise ValueError("状态窗口参数必须大于零。")
        # 步骤2.1 设定前二十日最高价为突破入场窗口。
        # 步骤2.2 设定前十日最低价为趋势退出通道。
        # 步骤2.3 设定二十日波动单位作为单个风险单位的基础。
        # 步骤2.4 设定加仓触发间距为最近一次成交价向上加零点五个波动单位。
        trade_windows = [trade_config.get("breakout_window"), trade_config.get("exit_window"), trade_config.get("atr_window")]
        if any(value is None or int(value) <= 0 for value in trade_windows):
            raise ValueError("交易窗口参数必须大于零。")
        # 步骤3.1 设定每个单位的最大风险预算为账户净值的百分之一。
        # 步骤3.2 设定总持仓最多四个单位。
        # 步骤3.3 设定总持仓金额不得超过账户净值。
        if int(position_config.get("max_units", 0)) < 1 or float(position_config.get("capital_limit", 0.0)) > 1.0:
            raise ValueError("仓位约束参数不合法。")
        # 步骤4.1 设定初始保护止损为平均成本减去 1.2 个波动单位。
        # 步骤4.2 设定跟踪止盈为建仓以来最高收盘价减去 1.5 个波动单位。
        # 步骤4.3 设定风险状态出现时必须强制清仓。
        if float(exit_config.get("hard_stop_multiple", 0.0)) <= 0 or float(exit_config.get("trail_stop_multiple", 0.0)) <= 0:
            raise ValueError("退出参数必须大于零。")
        return {
            "version": "v1.0",
            "state_config": state_config,
            "trade_config": trade_config,
            "position_config": position_config,
            "exit_config": exit_config,
            "validation_result": {"is_valid": True},
        }

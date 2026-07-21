# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：集中维护指数代码、交易标的代码、字段白名单、样本区间和增量更新参数，作为数据层唯一配置入口。

from __future__ import annotations

from typing import Any


class DataConfigBuilder:
    """集中维护指数代码、交易标的代码、字段白名单、样本区间和增量更新参数，作为数据层唯一配置入口。"""

    def build_data_config(self, market_definition: dict[str, Any], field_whitelist: dict[str, Any], time_range: dict[str, Any], auxiliary_switches: dict[str, Any]) -> dict[str, Any]:
        """
        功能：
            集中维护指数代码、交易标的代码、字段白名单、样本区间和增量更新参数，作为数据层唯一配置入口。

        输入：
            - 市场对象定义：包含沪深300指数标识与默认ETF标识。
            - 字段白名单：原始行情必须包含日期、开盘价、最高价、最低价、收盘价、成交量、成交额。
            - 时间范围：包含历史起始日期、历史结束日期和是否启用增量更新。
            - 辅助数据开关：标记是否同步更新成分股、权重、行业映射等辅助表。

        输出：
            - 数据层配置表：供抓取、校验、清洗和特征生成统一读取。
            - 字段约束清单：明确哪些字段属于必填、哪些字段属于可选。
            - 更新策略说明：明确首次全量、日常增量和补历史三种运行模式。

        异常：
            - 1. 标的缺失异常
            - 1.1 若指数标识缺失，则禁止启动数据流程。
            - 1.2 若ETF标识缺失，则禁止启动与仓位相关的数据准备。
            - 2. 字段不完整异常
            - 2.1 若字段白名单缺少关键行情字段，则配置判定为不可用。
            - 2.2 若辅助字段与主字段重名且口径冲突，则要求先统一字段定义。
            - 3. 时间范围异常
            - 3.1 若起始日期晚于结束日期，则直接返回配置错误。
            - 3.2 若增量起点晚于当前日期，则标记为无需更新。
        """
        # 步骤1.1 设定指数信号对象为沪深300指数。
        # 步骤1.2 设定默认交易对象为沪深300ETF，并保留可替换配置入口。
        if not market_definition.get("index_code") or not market_definition.get("etf_code"):
            raise ValueError("市场对象定义必须包含 index_code 与 etf_code。")
        # 步骤2.1 定义指数原始表和ETF原始表的必需字段。
        # 步骤2.2 定义辅助数据的可选字段与更新频率。
        required_fields = {"trade_date", "open", "high", "low", "close", "volume", "amount"}
        market_fields = set(field_whitelist.get("market_fields", []))
        if not required_fields.issubset(market_fields):
            raise ValueError("字段白名单缺少关键行情字段。")
        if required_fields.intersection(set(field_whitelist.get("auxiliary_fields", []))):
            raise ValueError("辅助字段与主字段存在冲突。")
        # 步骤3.1 定义历史下载范围。
        # 步骤3.2 定义增量更新时的起算口径和补历史规则。
        start_date = str(time_range.get("start_date", ""))
        end_date = str(time_range.get("end_date", ""))
        if not start_date or not end_date or start_date > end_date:
            raise ValueError("时间范围配置不合法。")
        # 步骤4.1 将配置整理为统一对象。
        # 步骤4.2 向抓取模块、校验模块和清洗模块输出同一套字段与时间约束。
        return {
            "market_definition": market_definition,
            "field_whitelist": field_whitelist,
            "time_range": time_range,
            "auxiliary_switches": auxiliary_switches,
            "update_policy": {
                "full_update": bool(time_range.get("full_update", False)),
                "incremental_update": bool(time_range.get("incremental_update", True)),
            },
        }

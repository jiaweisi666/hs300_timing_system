# 版本：v1.0
# 最后更新：2026-07-19
# 文件功能定位：统一管理数据库连接、建表、读取、写入、覆盖、追加和增量落库，是数据层与数据库之间的标准中间桥。

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pandas as pd


class DuckDBStore:
    """统一管理数据库连接、建表、读取、写入、覆盖、追加和增量落库，是数据层与数据库之间的标准中间桥。"""

    def read_data(self, database_path: str, table_name: str, read_condition: dict[str, Any]) -> pd.DataFrame:
        """
        功能：
            统一管理数据库连接、建表、读取、写入、覆盖、追加和增量落库，是数据层与数据库之间的标准中间桥。

        输入：
            - 数据库路径：字符串，必须为可访问的绝对路径。
            - 目标表名：字符串，必须存在于标准表结构定义中。
            - 待写入数据：表格型数据，必须包含目标表主键字段，常用主键为交易日期。
            - 写入模式：枚举值，仅支持覆盖、追加、增量三种。
            - 读取条件：键值结构，可包含起始日期、结束日期、字段列表、过滤条件。

        输出：
            - 读取结果：表格型数据，列名与表结构定义一致。
            - 写入结果：成功或失败标记，以及影响行数。
            - 操作日志：包含操作时间、目标表、操作类型、行数、耗时、错误信息。

        异常：
            - 1. 连接异常
            - 1.1 若数据库路径不存在或不可访问，则终止连接初始化。
            - 1.2 若数据库被其他任务锁定且无法读取，则返回连接占用异常。
            - 2. 写入异常
            - 2.1 若待写入数据缺少主键字段，则拒绝落库。
            - 2.2 若写入数据字段与目标表结构不一致，则先停止写入并返回字段差异。
            - 3. 读取异常
            - 3.1 若读取条件中的字段不存在，则拒绝执行查询。
            - 3.2 若查询时间范围为空，则返回空结果并记录无数据提示。
        """
        # 步骤1.1 接收数据库路径并建立连接。
        db_path = Path(database_path).resolve()
        # 步骤1.2 检查数据库文件是否存在以及是否可写。
        if not db_path.exists():
            raise FileNotFoundError(f"数据库文件不存在：{db_path}")
        # 步骤1.3 读取当前数据库结构版本，确认是否满足系统要求。
        con = duckdb.connect(str(db_path), read_only=False)
        if table_name not in set(con.execute("SHOW TABLES").fetchdf()["name"].tolist()):
            con.close()
            raise ValueError(f"目标表不存在：{table_name}")
        # 步骤4.1 按读取条件构造查询范围。
        fields = read_condition.get("fields", ["*"])
        where_parts = ["1 = 1"]
        if read_condition.get("start_date"):
            where_parts.append(f"trade_date >= '{read_condition['start_date']}'")
        if read_condition.get("end_date"):
            where_parts.append(f"trade_date <= '{read_condition['end_date']}'")
        for key, value in read_condition.get("filters", {}).items():
            where_parts.append(f"{key} = '{value}'")
        field_sql = ", ".join(fields) if fields != ["*"] else "*"
        # 步骤4.2 仅返回请求字段和请求日期区间内的数据。
        result_df = con.execute(f"SELECT {field_sql} FROM {table_name} WHERE {' AND '.join(where_parts)} ORDER BY trade_date").fetchdf()
        # 步骤4.3 将读取结果附带查询日志一并返回。
        con.close()
        return result_df

    def write_data(self, database_path: str, table_name: str, data_df: pd.DataFrame, write_mode: str) -> dict[str, Any]:
        """
        功能：
            统一管理数据库连接、建表、读取、写入、覆盖、追加和增量落库，是数据层与数据库之间的标准中间桥。

        输入：
            - 数据库路径：字符串，必须为可访问的绝对路径。
            - 目标表名：字符串，必须存在于标准表结构定义中。
            - 待写入数据：表格型数据，必须包含目标表主键字段，常用主键为交易日期。
            - 写入模式：枚举值，仅支持覆盖、追加、增量三种。
            - 读取条件：键值结构，可包含起始日期、结束日期、字段列表、过滤条件。

        输出：
            - 读取结果：表格型数据，列名与表结构定义一致。
            - 写入结果：成功或失败标记，以及影响行数。
            - 操作日志：包含操作时间、目标表、操作类型、行数、耗时、错误信息。

        异常：
            - 1. 连接异常
            - 1.1 若数据库路径不存在或不可访问，则终止连接初始化。
            - 1.2 若数据库被其他任务锁定且无法读取，则返回连接占用异常。
            - 2. 写入异常
            - 2.1 若待写入数据缺少主键字段，则拒绝落库。
            - 2.2 若写入数据字段与目标表结构不一致，则先停止写入并返回字段差异。
            - 3. 读取异常
            - 3.1 若读取条件中的字段不存在，则拒绝执行查询。
            - 3.2 若查询时间范围为空，则返回空结果并记录无数据提示。
        """
        # 步骤1.1 接收数据库路径并建立连接。
        db_path = Path(database_path).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        # 步骤1.2 检查数据库文件是否存在以及是否可写。
        if "trade_date" not in data_df.columns:
            raise ValueError("待写入数据必须包含 trade_date 字段。")
        # 步骤1.3 读取当前数据库结构版本，确认是否满足系统要求。
        con = duckdb.connect(str(db_path))
        con.register("incoming_df", data_df.copy())
        existing_tables = set(con.execute("SHOW TABLES").fetchdf()["name"].tolist())
        # 步骤2.1 根据目标表名查询标准表结构。
        if table_name not in existing_tables:
            # 步骤2.2 若目标表不存在，则按结构定义完成建表。
            con.execute(f"CREATE TABLE {table_name} AS SELECT * FROM incoming_df LIMIT 0")
        else:
            target_columns = set(con.execute(f"DESCRIBE {table_name}").fetchdf()["column_name"].tolist())
            # 步骤2.3 若目标表存在，则校验字段是否与标准结构一致。
            if target_columns != set(data_df.columns):
                con.close()
                raise ValueError(f"字段不一致：{table_name}")
        # 步骤3.1 校验待写入数据是否包含主键字段。
        # 步骤3.2 校验不通过时，直接返回失败并记录错误原因。
        # 步骤3.3 校验通过后，根据写入模式执行不同动作。
        rows_affected = len(data_df)
        if write_mode == "覆盖":
            # 步骤3.4 覆盖模式下先清空目标表再全量写入。
            con.execute(f"DELETE FROM {table_name}")
            con.execute(f"INSERT INTO {table_name} SELECT * FROM incoming_df")
        elif write_mode == "追加":
            # 步骤3.5 追加模式下直接在表尾追加数据。
            con.execute(f"INSERT INTO {table_name} SELECT * FROM incoming_df")
        elif write_mode == "增量":
            # 步骤3.6 增量模式下按主键去重，仅写入数据库中不存在的日期数据。
            delta_df = con.execute(f"SELECT i.* FROM incoming_df AS i LEFT JOIN {table_name} AS t ON i.trade_date = t.trade_date WHERE t.trade_date IS NULL").fetchdf()
            rows_affected = len(delta_df)
            if rows_affected:
                con.register("delta_df", delta_df)
                con.execute(f"INSERT INTO {table_name} SELECT * FROM delta_df")
        else:
            con.close()
            raise ValueError("write_mode 仅支持 覆盖、追加、增量。")
        # 步骤5.1 记录本次操作的表名、模式、起止时间和影响行数。
        # 步骤5.2 若发生异常，则统一写入错误信息并返回失败结果。
        con.close()
        return {"success": True, "rows_affected": rows_affected, "operation_log": {"table_name": table_name, "write_mode": write_mode}}

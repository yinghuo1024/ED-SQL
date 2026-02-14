"""
数据库模式信息提取器
用于从数据库中提取表结构、列信息等元数据
"""
import logging
from typing import Dict, List, Optional, Any
from sqlalchemy import inspect, text
from sqlalchemy.engine import Inspector

from .connection_pool import get_db_pool

logger = logging.getLogger(__name__)


def _quote_identifier(url: str, identifier: str) -> str:
    """按数据库类型对表名/列名做安全引用，防止保留字或特殊字符导致 SQL 错误。"""
    if not identifier:
        return identifier
    url_lower = url.lower()
    # SQLite 使用双引号
    if "sqlite" in url_lower:
        escaped = identifier.replace('"', '""')
        return f'"{escaped}"'
    # MySQL 使用反引号
    if "mysql" in url_lower or "mariadb" in url_lower:
        escaped = identifier.replace("`", "``")
        return f"`{escaped}`"
    # PostgreSQL 使用双引号
    if "postgresql" in url_lower or "postgres" in url_lower:
        escaped = identifier.replace('"', '""')
        return f'"{escaped}"'
    return identifier


class SchemaExtractor:
    """
    数据库模式信息提取器
    
    功能：
    1. 提取数据库中的所有表信息
    2. 提取每个表的列信息（列名、数据类型、是否可空、默认值、注释等）
    3. 提取表注释
    4. 提取主键和索引信息
    """
    
    def __init__(self, name: str, url: str):
        """
        初始化模式提取器
        
        Args:
            name: 数据库名称
            url: 数据库连接URL
        """
        self.name = name
        self.url = url
        self.db_pool = get_db_pool(name, url)
    
    def get_inspector(self) -> Inspector:
        """
        获取 SQLAlchemy Inspector 对象
        
        Returns:
            Inspector: SQLAlchemy Inspector 实例
        """
        engine = self.db_pool.get_engine()
        return inspect(engine)
    
    def get_all_tables(self) -> List[str]:
        """
        获取数据库中的所有表名
        
        Returns:
            List[str]: 表名列表
        """
        try:
            inspector = self.get_inspector()
            # 获取所有表名（排除系统表）
            tables = inspector.get_table_names()
            return tables
        except Exception as e:
            logger.error(f"获取表列表失败: {e}", exc_info=True)
            raise
    
    def get_table_comment(self, table_name: str) -> Optional[str]:
        """
        获取表的注释
        
        Args:
            table_name: 表名
            
        Returns:
            Optional[str]: 表注释，如果不存在则返回 None
        """
        try:
            inspector = self.get_inspector()
            # 尝试从数据库元数据获取表注释
            # 不同数据库的获取方式可能不同，这里提供通用方法
            
            # 对于 MySQL
            if 'mysql' in self.url.lower() or 'mariadb' in self.url.lower():
                with self.db_pool.get_session() as session:
                    result = session.execute(
                        text("""
                            SELECT TABLE_COMMENT 
                            FROM information_schema.TABLES 
                            WHERE TABLE_SCHEMA = DATABASE() 
                            AND TABLE_NAME = :table_name
                        """),
                        {"table_name": table_name}
                    )
                    row = result.fetchone()
                    if row and row[0]:
                        return row[0]
            
            # 对于 PostgreSQL
            elif 'postgresql' in self.url.lower() or 'postgres' in self.url.lower():
                with self.db_pool.get_session() as session:
                    result = session.execute(
                        text("""
                            SELECT obj_description(c.oid, 'pg_class') as comment
                            FROM pg_class c
                            JOIN pg_namespace n ON n.oid = c.relnamespace
                            WHERE c.relname = :table_name
                            AND n.nspname = current_schema()
                        """),
                        {"table_name": table_name}
                    )
                    row = result.fetchone()
                    if row and row[0]:
                        return row[0]
            
            # SQLite 无标准表注释元数据，返回 None
            return None
        except Exception as e:
            logger.warning(f"获取表 {table_name} 的注释失败: {e}")
            return None
    
    def get_columns_info(self, table_name: str) -> Dict[str, Dict[str, Any]]:
        """
        获取表的所有列信息
        
        Args:
            table_name: 表名
            
        Returns:
            Dict[str, Dict[str, Any]]: 列信息字典，key为列名，value包含：
                - data_type: 数据类型
                - is_nullable: 是否可空
                - default_value: 默认值
                - comment: 列注释
                - is_primary_key: 是否为主键
                - is_foreign_key: 是否为外键
                - position: 列位置顺序
        """
        try:
            inspector = self.get_inspector()
            columns = inspector.get_columns(table_name)
            
            # 获取主键信息
            pk_constraint = inspector.get_pk_constraint(table_name)
            primary_keys = set(pk_constraint.get('constrained_columns', []))
            
            # 获取外键信息
            foreign_keys = inspector.get_foreign_keys(table_name)
            foreign_key_columns = set()
            for fk in foreign_keys:
                foreign_key_columns.update(fk.get('constrained_columns', []))
            
            # 构建列信息字典
            columns_info = {}
            for idx, col in enumerate(columns, start=1):
                col_name = col['name']
                columns_info[col_name] = {
                    'data_type': str(col['type']),
                    'is_nullable': col.get('nullable', True),
                    'default_value': str(col.get('default')) if col.get('default') is not None else None,
                    'comment': col.get('comment'),
                    'is_primary_key': col_name in primary_keys,
                    'is_foreign_key': col_name in foreign_key_columns,
                    'position': idx,
                }
            
            # 对于 MySQL，尝试从 information_schema 获取更详细的注释信息
            if 'mysql' in self.url.lower() or 'mariadb' in self.url.lower():
                try:
                    with self.db_pool.get_session() as session:
                        result = session.execute(
                            text("""
                                SELECT COLUMN_NAME, COLUMN_COMMENT, COLUMN_DEFAULT, IS_NULLABLE, COLUMN_TYPE
                                FROM information_schema.COLUMNS
                                WHERE TABLE_SCHEMA = DATABASE()
                                AND TABLE_NAME = :table_name
                            """),
                            {"table_name": table_name}
                        )
                        for row in result:
                            col_name = row[0]
                            if col_name in columns_info:
                                if row[1]:  # COLUMN_COMMENT
                                    columns_info[col_name]['comment'] = row[1]
                                if row[2]:  # COLUMN_DEFAULT
                                    columns_info[col_name]['default_value'] = str(row[2]) if row[2] is not None else None
                                columns_info[col_name]['is_nullable'] = row[3] == 'YES'
                                columns_info[col_name]['data_type'] = row[4]  # 更详细的类型信息
                except Exception as e:
                    logger.warning(f"从 information_schema 获取列信息失败: {e}")
            
            # 对于 PostgreSQL，尝试获取列注释
            elif 'postgresql' in self.url.lower() or 'postgres' in self.url.lower():
                try:
                    with self.db_pool.get_session() as session:
                        result = session.execute(
                            text("""
                                SELECT 
                                    a.attname as column_name,
                                    col_description(a.attrelid, a.attnum) as comment
                                FROM pg_attribute a
                                JOIN pg_class c ON c.oid = a.attrelid
                                JOIN pg_namespace n ON n.oid = c.relnamespace
                                WHERE c.relname = :table_name
                                AND n.nspname = current_schema()
                                AND a.attnum > 0
                                AND NOT a.attisdropped
                            """),
                            {"table_name": table_name}
                        )
                        for row in result:
                            col_name = row[0]
                            if col_name in columns_info and row[1]:
                                columns_info[col_name]['comment'] = row[1]
                except Exception as e:
                    logger.warning(f"从 PostgreSQL 系统表获取列注释失败: {e}")
            
            return columns_info
        except Exception as e:
            logger.error(f"获取表 {table_name} 的列信息失败: {e}", exc_info=True)
            raise
    
    def get_indexes_info(self, table_name: str) -> List[Dict[str, Any]]:
        """
        获取表的索引信息
        
        Args:
            table_name: 表名
            
        Returns:
            List[Dict[str, Any]]: 索引信息列表，每个索引包含：
                - name: 索引名
                - unique: 是否唯一索引
                - columns: 索引列名列表
        """
        try:
            inspector = self.get_inspector()
            indexes = inspector.get_indexes(table_name)
            
            indexes_info = []
            for idx in indexes:
                indexes_info.append({
                    'name': idx['name'],
                    'unique': idx.get('unique', False),
                    'columns': idx.get('column_names', []),
                })
            
            return indexes_info
        except Exception as e:
            logger.warning(f"获取表 {table_name} 的索引信息失败: {e}")
            return []
    
    def get_foreign_keys_info(self, table_name: str) -> List[Dict[str, Any]]:
        """
        获取表的外键信息
        
        Args:
            table_name: 表名
            
        Returns:
            List[Dict[str, Any]]: 外键信息列表，每个外键包含：
                - name: 外键名
                - constrained_columns: 本表的列名列表
                - referred_table: 引用的表名
                - referred_columns: 引用的列名列表
        """
        try:
            inspector = self.get_inspector()
            foreign_keys = inspector.get_foreign_keys(table_name)
            
            fk_info = []
            for fk in foreign_keys:
                fk_info.append({
                    'name': fk.get('name'),
                    'constrained_columns': fk.get('constrained_columns', []),
                    'referred_table': fk.get('referred_table'),
                    'referred_columns': fk.get('referred_columns', []),
                })
            
            return fk_info
        except Exception as e:
            logger.warning(f"获取表 {table_name} 的外键信息失败: {e}")
            return []
    
    def get_table_row_count(self, table_name: str) -> Optional[int]:
        """
        获取表的行数（记录数）
        
        Args:
            table_name: 表名
            
        Returns:
            Optional[int]: 表的行数，如果获取失败则返回 None
        """
        try:
            quoted = _quote_identifier(self.url, table_name)
            with self.db_pool.get_session() as session:
                result = session.execute(
                    text(f"SELECT COUNT(*) FROM {quoted}"),
                )
                row = result.fetchone()
                return row[0] if row else None
        except Exception as e:
            logger.warning(f"获取表 {table_name} 的行数失败: {e}")
            return None
    
    def get_sample_info(self, table_name: str, column_name: str, limit: int = 5) -> List[Any]:
        """
        获取列的样本信息
        
        Args:
            table_name: 表名
            column_name: 列名
            limit: 获取样本数量限制，默认5个
            
        Returns:
            List[Any]: 样本值列表，如果获取失败则返回空列表
        """
        try:
            quoted_table = _quote_identifier(self.url, table_name)
            quoted_column = _quote_identifier(self.url, column_name)
            with self.db_pool.get_session() as session:
                result = session.execute(
                    text(f"SELECT {quoted_column} FROM {quoted_table} LIMIT {limit}"),
                )
                samples = [row[0] for row in result if row[0] is not None]
                return samples
        except Exception as e:
            logger.warning(f"获取表 {table_name} 列 {column_name} 的样本信息失败: {e}")
            return []
    def extract_all_schema_info(self) -> Dict[str, Dict[str, Any]]:
        """
        提取数据库的所有模式信息
        
        Returns:
            Dict[str, Dict[str, Any]]: 模式信息字典，key为表名，value包含：
                - table_name: 表名
                - table_comment: 表注释
                - columns: 列信息字典
                - indexes: 索引信息列表
                - foreign_keys: 外键信息列表
        """
        try:
            logger.info(f"开始提取数据库 {self.name} 的模式信息...")
            
            tables = self.get_all_tables()
            schema_info = {}
            
            for table_name in tables:
                logger.debug(f"提取表 {table_name} 的模式信息...")
                
                table_comment = self.get_table_comment(table_name)
                row_count = self.get_table_row_count(table_name)
                columns = self.get_columns_info(table_name)
                indexes = self.get_indexes_info(table_name)
                foreign_keys = self.get_foreign_keys_info(table_name)
                
                schema_info[table_name] = {
                    'table_name': table_name,
                    'table_comment': table_comment,
                    'row_count': row_count,
                    'columns': columns,
                    'indexes': indexes,
                    'foreign_keys': foreign_keys,
                }
            
            logger.info(f"成功提取 {len(schema_info)} 张表的模式信息")
            return schema_info
            
        except Exception as e:
            logger.error(f"提取数据库模式信息失败: {e}", exc_info=True)
            raise
    
    def get_join_relationships(self, table_names: List[str]) -> List[Dict[str, str]]:
        """
        获取指定表之间的主键/外键关联，用于多表 JOIN 时正确书写 ON 条件。
        若数据库有外键约束则优先使用；若无（如 SQLite 常无 FK），则按「同名列」推断关联。

        Args:
            table_names: 参与模式链接的表名列表（如 schema_candidates 涉及的表）

        Returns:
            List[Dict]: 每项为 {"left_table", "left_column", "right_table", "right_column"}，
                表示 left_table.left_column = right_table.right_column 可用于 JOIN。
        """
        if not table_names:
            return []
        table_set = set(table_names)
        seen = set()  # (min(t1,t2), col, max(t1,t2)) 去重
        relationships: List[Dict[str, str]] = []

        # 1) 优先从外键获取
        for table_name in table_names:
            try:
                fk_list = self.get_foreign_keys_info(table_name)
                for fk in fk_list:
                    referred = fk.get("referred_table")
                    if referred not in table_set:
                        continue
                    constrained = fk.get("constrained_columns") or []
                    referred_cols = fk.get("referred_columns") or []
                    if not constrained or not referred_cols:
                        continue
                    left_t, right_t = table_name, referred
                    left_c, right_c = constrained[0], referred_cols[0]
                    key = (min(left_t, right_t), left_c if left_t < right_t else right_c, max(left_t, right_t))
                    if key in seen:
                        continue
                    seen.add(key)
                    relationships.append({
                        "left_table": left_t,
                        "left_column": left_c,
                        "right_table": right_t,
                        "right_column": right_c,
                    })
            except Exception as e:
                logger.debug("get_foreign_keys_info %s: %s", table_name, e)
                continue

        # 2) 若无任何 FK（常见于 SQLite），用「同名列」及「同义列名」推断
        if not relationships:
            try:
                table_columns: Dict[str, Dict[str, str]] = {}  # table -> col_orig -> col_orig
                for t in table_names:
                    cols = self.get_columns_info(t)
                    table_columns[t] = {c: c for c in cols.keys() if not c.startswith("_")}
                # 同义列名（不同表可能用不同名表示同一主键，如 cds / CDSCode）
                alias_pairs = [("cds", "cdscode"), ("cdscode", "cds")]
                tables_sorted = sorted(table_names)
                for i in range(len(tables_sorted)):
                    for j in range(i + 1, len(tables_sorted)):
                        t1, t2 = tables_sorted[i], tables_sorted[j]
                        cols1, cols2 = table_columns.get(t1, {}), table_columns.get(t2, {})
                        keys1, keys2 = set(cols1.keys()), set(c.lower() for c in cols2.keys())
                        for orig1 in cols1.values():
                            low1 = orig1.lower()
                            key = (t1, orig1, t2)
                            if key in seen:
                                continue
                            # 同名列
                            if low1 in keys2:
                                orig2 = next((c for c in cols2 if c.lower() == low1), orig1)
                                seen.add(key)
                                relationships.append({
                                    "left_table": t1,
                                    "left_column": orig1,
                                    "right_table": t2,
                                    "right_column": orig2,
                                })
                                continue
                            # 同义列名（如 cds <-> CDSCode）
                            for a, b in alias_pairs:
                                if low1 == a and b in keys2:
                                    orig2 = next((c for c in cols2 if c.lower() == b), None)
                                    if orig2 and (t1, orig1, t2) not in seen:
                                        seen.add((t1, orig1, t2))
                                        relationships.append({
                                            "left_table": t1,
                                            "left_column": orig1,
                                            "right_table": t2,
                                            "right_column": orig2,
                                        })
                                    break
            except Exception as e:
                logger.debug("infer join from common columns: %s", e)

        return relationships

    def extract_table_schema(self, table_name: str) -> Optional[Dict[str, Any]]:
        """
        提取单个表的模式信息

        Args:
            table_name: 表名

        Returns:
            Optional[Dict[str, Any]]: 表模式信息，如果表不存在则返回 None
        """
        try:
            tables = self.get_all_tables()
            if table_name not in tables:
                logger.warning(f"表 {table_name} 不存在")
                return None

            table_comment = self.get_table_comment(table_name)
            columns = self.get_columns_info(table_name)
            indexes = self.get_indexes_info(table_name)
            foreign_keys = self.get_foreign_keys_info(table_name)

            return {
                'table_name': table_name,
                'table_comment': table_comment,
                'columns': columns,
                'indexes': indexes,
                'foreign_keys': foreign_keys,
            }
        except Exception as e:
            logger.error(f"提取表 {table_name} 的模式信息失败: {e}", exc_info=True)
            raise

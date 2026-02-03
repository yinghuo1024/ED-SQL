import logging
from typing import Dict, List

from src.core.database import (
    SchemaExtractor,
)
from src.models.dto.request import TableCreate, ColumnCreate
from src.core.embedding import get_embedding_model

from .datasource_service import DataSourceService
from .table_service import TableService
from .column_service import ColumnService
from .sample_service import SampleService
from .schema_vectorization_service import SchemaVectorizationService

class SchemaService:

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.embedding_model = get_embedding_model()

    def init(self, datasource_id: int):
        """
            初始化
            1. 同步模式信息
            2. 模式信息向量化
        """
        try:
            # 同步模式信息
            self.sync_schema(datasource_id)
            # 模式信息向量化（稠密向量和稀疏向量）
            self.dense_vectorize(datasource_id)
            self.sparse_vectorize(datasource_id)
        except Exception as e:
            self.logger.error(f"模式信息初始化失败: {e}")
            raise e

    def _check_datasource(self, datasource_id: int):
        """
            检查数据源是否存在
        
        Args:
            datasource_id: 数据源ID
            
        Returns:
            DataSource: 数据源对象
            
        Raises:
            Exception: 如果数据源不存在
        """
        datasource = DataSourceService.get_by_id(datasource_id)
        if not datasource:
            raise Exception(f"数据源 {datasource_id} 不存在")
        test_result = DataSourceService.test_connection(datasource)
        if not test_result:
            raise Exception(f"数据源 {datasource_id} 连接测试失败")
        datasource.test_status = "success"
        return datasource

    def sync_schema(self, datasource_id: int):
        """
            同步模式信息
            1. 获取数据源连接信息
            2. 根据数据源连接信息获取模式信息
            3. 将数据源模式信息同步到Mysql数据库中（一致性校验）
        """
        try:
            # 检查数据源是否存在
            datasource = self._check_datasource(datasource_id)

            schema_extractor = SchemaExtractor(datasource.name, datasource.connection_url)
            schema_info = schema_extractor.extract_all_schema_info()

            if not schema_info:
                self.logger.warning(f"数据源 {datasource_id} 没有找到任何表")
                return

            total_tables = len(schema_info)
            self.logger.info(f"开始同步 {total_tables} 张表的模式信息...")

            for idx, (table_name, table_info) in enumerate(schema_info.items(), 1):
                try:
                    self.logger.debug(f"正在同步表 {table_name} ({idx}/{total_tables})...")
                    
                    # 验证数据结构
                    if 'columns' not in table_info:
                        self.logger.warning(f"表 {table_name} 缺少列信息，跳过")
                        continue
                    
                    table_create = TableCreate(
                        data_source_id=datasource.id,
                        name=table_name,
                        table_schema=datasource.name,
                        comment=table_info.get('table_comment'),
                        row_count=table_info.get('row_count'),  # 修复：使用实际的行数而不是列数
                    )
                    table_create_result = TableService.create_or_update(table_create)
                    
                    # 同步列信息
                    columns_info = table_info.get('columns', {})
                    if not columns_info:
                        self.logger.warning(f"表 {table_name} 没有列信息，跳过列同步")
                        continue
                    
                    for column_name, column_info in columns_info.items():
                        try:
                            column_create = ColumnCreate(
                                table_id=table_create_result.id,
                                name=column_name,
                                data_type=column_info.get('data_type'),
                                is_nullable=column_info.get('is_nullable'),
                                is_primary_key=column_info.get('is_primary_key'),
                                is_foreign_key=column_info.get('is_foreign_key'),
                                default_value=column_info.get('default_value'),
                                comment=column_info.get('comment'),
                                position=column_info.get('position'),
                            )
                            column_result = ColumnService.create_or_update(column_create)
                            
                            # # 获取并存储样本信息
                            # try:
                            #     samples = schema_extractor.get_sample_info(table_name, column_name, limit=5)
                            #     if samples:
                            #         sample_create = SampleCreate(
                            #             table_id=table_create_result.id,
                            #             column_id=column_result.id,
                            #             sample_type="column_sample",
                            #             sample_count=len(samples),
                            #             sample_data={"samples": samples},
                            #             description=f"列 {column_name} 的样本数据"
                            #         )
                            #         SampleService.create_or_update(sample_create)
                            # except Exception as e:
                            #     self.logger.warning(f"存储表 {table_name} 列 {column_name} 的样本信息失败: {e}")
                        except Exception as e:
                            self.logger.warning(f"同步表 {table_name} 列 {column_name} 失败: {e}")
                            # 继续处理下一列，不中断整个流程
                            continue
                    
                    self.logger.debug(f"表 {table_name} 同步完成")
                except Exception as e:
                    self.logger.error(f"同步表 {table_name} 失败: {e}")
                    # 继续处理下一张表，不中断整个流程
                    continue
            
            self.logger.info(f"模式信息同步完成，共处理 {total_tables} 张表")
            
        except Exception as e:
            self.logger.error(f"同步模式信息失败: {e}", exc_info=True)
            raise e

    def sync_schema_from_excel(self, schema_info_dict: Dict[str, List[Dict]]):
        """
        从Excel文件同步模式信息（更新中文名称和注释）
        
        先汇总所有数据，然后统一处理
        """
        try:
            # ========== 第一阶段：汇总所有数据 ==========
            # 数据源汇总: {database_name: {name_cn: str}}
            datasource_summary = {}
            # 表汇总: {(database_name, table_name): {name_cn: str, comment: str}}
            table_summary = {}
            # 列汇总: {(database_name, table_name, column_name): {name_cn: str, comment: str}}
            column_summary = {}

            datasource_id_list = []
            
            self.logger.info("开始汇总Excel数据...")
            for database_name, table_info_list in schema_info_dict.items():
                # 汇总数据源信息（从第一条记录获取database_name_cn）
                if table_info_list and 'database_name_cn' in table_info_list[0]:
                    database_name_cn = table_info_list[0].get('database_name_cn')
                    if database_name_cn:
                        datasource_summary[database_name] = {'name_cn': database_name_cn}
                
                # 汇总表和列信息
                for info in table_info_list:
                    table_name = info.get('table_name')
                    if not table_name:
                        continue
                    
                    # 汇总表信息
                    table_key = (database_name, table_name)
                    if table_key not in table_summary:
                        table_summary[table_key] = {
                            'name_cn': info.get('table_name_cn'),
                            'comment': info.get('table_comment')
                        }
                    
                    # 汇总列信息
                    column_name = info.get('column_name')
                    if column_name:
                        column_key = (database_name, table_name, column_name)
                        if column_key not in column_summary:
                            column_summary[column_key] = {
                                'name_cn': info.get('column_name_cn'),
                                'comment': info.get('column_comment'),
                                'data_type': info.get('data_type', 'varchar')  # 默认类型
                            }
            
            self.logger.info(f"汇总完成: {len(datasource_summary)} 个数据源, {len(table_summary)} 张表, {len(column_summary)} 个列")
            
            # ========== 第二阶段：统一处理数据 ==========
            # 1. 处理所有数据源
            datasource_id_map = {}  # {database_name: datasource_id}
            for database_name, datasource_info in datasource_summary.items():
                try:
                    datasource = DataSourceService.update_description_by_database_name(database_name, datasource_info['name_cn'])
                    if datasource:
                        datasource_id_map[database_name] = datasource.id
                        datasource_id_list.append(datasource.id)
                    else:
                        continue
                except Exception as e:
                    self.logger.warning(f"处理数据源 {database_name} 失败: {e}")
                    continue
            
            # 2. 处理所有表
            table_id_map = {}  # {(database_name, table_name): table_id}
            for (database_name, table_name), table_info in table_summary.items():
                try:
                    datasource_id = datasource_id_map.get(database_name)
                    if not datasource_id:
                        continue
                    
                    # 根据datasource_id和table_name查找或创建表
                    table = TableService.create_or_update(TableCreate(data_source_id=datasource_id, name=table_name, name_cn=table_info['name_cn'], comment=table_info['comment'], table_schema = datasource.name))
                    
                    if table:
                        table_id_map[(database_name, table_name)] = table.id
                except Exception as e:
                    self.logger.warning(f"处理表 {database_name}.{table_name} 失败: {e}")
                    continue
            
            # 3. 处理所有列
            for (database_name, table_name, column_name), column_info in column_summary.items():
                try:
                    table_id = table_id_map.get((database_name, table_name))
                    if not table_id:
                        continue
                    
                    # 根据table_id和column_name查找或创建列
                    column = ColumnService.create_or_update(ColumnCreate(table_id=table_id, name=column_name, name_cn=column_info['name_cn'], comment=column_info['comment']))
                except Exception as e:
                    self.logger.warning(f"处理列 {database_name}.{table_name}.{column_name} 失败: {e}")
                    continue
            
            self.logger.info("Excel数据同步完成")

            # for datasource_id in datasource_id_list:
            #     self.vectorize(datasource_id)
                
        except Exception as e:
            self.logger.error(f"从Excel文件同步模式信息失败: {e}", exc_info=True)
            raise e

    def _build_multi_dense_schema_info(self, datasource_id: int) -> List[Dict]:
        """
        从数据库读取模式信息并构建字典格式
        
        Args:
            datasource_id: 数据源ID
            
        Returns:
            
        """
        # 获取数据源的所有表信息
        tables = TableService.get_all(data_source_id=datasource_id)
        if not tables:
            self.logger.warning(f"数据源 {datasource_id} 没有找到任何表")
            return []
        
        schema_info_list = []
        
        for table in tables:
            # 获取表的所有列信息
            columns = ColumnService.get_by_table_id(table.id)
            
            for column in columns:
                column_info = {
                    "id": column.id,
                    "table_name": table.name,
                    "column_name": column.name,
                    "metadata": {
                        "table_name_cn": table.name_cn or table.comment or table.name,  # 使用注释作为中文名，如果没有则使用列名
                        "column_name_cn": column.name_cn or column.comment or column.name,  # 使用注释作为中文名，如果没有则使用列名
                        "table_comment": table.comment or table.name_cn or table.name,
                        "column_comment": column.comment or column.name_cn or column.name,
                    }
                }
                schema_info_list.append(column_info)
        
        return schema_info_list

    def _build_sparse_schema_info(self, datasource_id: int) -> List[Dict]:
        """
        从数据库读取模式信息并构建字典格式
        
        Args:
            datasource_id: 数据源ID
            
        Returns:
            
        """
        tables = TableService.get_all(data_source_id=datasource_id)

        if not tables:
            self.logger.warning(f"数据源 {datasource_id} 没有找到任何表")
            return []
        
        schema_info_list = []
        
        for table in tables:
            # 获取表的所有列信息
            columns = ColumnService.get_by_table_id(table.id)
            
            for column in columns:

                samples = SampleService.get_by_column_id(column.id)

                for sample in samples:
                    sample_info = {
                        "id": sample.id,
                        "table_name": table.name,
                        "column_name": column.name,
                        "metadata": {
                            "sample_type": "sample",
                            "value": sample.sample_data, 
                        }
                    }
                    schema_info_list.append(sample_info)

                sample_info = {
                    "id": column.id,
                    "table_name": table.name,
                    "column_name": column.name,
                    "metadata": {
                        "sample_type": "column",
                        "value": column.name_cn or column.name 
                    }
                }
                
                schema_info_list.append(sample_info)
        return schema_info_list

    def dense_vectorize(self, datasource_id: int, force_rebuild: bool = False, batch_size: int = 10):
        """
        模式信息向量化
            1. 检查数据源是否存在
            2. 从数据库中读取已同步的模式信息
            3. 将模式信息向量化并存储到Milvus向量数据库中
            
        Args:
            datasource_id: 数据源ID
            force_rebuild: 是否强制重建向量索引，默认为False
            batch_size: 批量处理大小，默认100条数据一批
            
        Note:
            此方法应该在 sync_schema 之后调用，确保模式信息已同步到数据库
        """
        try:
            # 检查数据源是否存在
            datasource = self._check_datasource(datasource_id)
            
            self.logger.info(f"开始对数据源 {datasource_id} ({datasource.name}) 进行模式信息向量化...")
            
            # 从数据库读取模式信息
            schema_info_list = self._build_multi_dense_schema_info(datasource_id)
            
            if not schema_info_list:
                self.logger.warning(f"数据源 {datasource_id} 没有模式信息，跳过向量化")
                return
            
            # 使用 SchemaVectorizationService 进行向量化
            vectorization_service = SchemaVectorizationService(collection_name=datasource.name)

            # 检查哪些数据已被向量化，哪些数据未被向量化，已被向量化的则检查核心信息是否修改，如果未被修改则不进行向量化，已修改则删除旧数据，并重新向量化

            vectorized_data_list = vectorization_service.get_all_data(vectorization_service.dense_collection_name)
            # 将 schema_info_list 转换为字典，以 id（字符串）为键，方便查找
            # 注意：向量化数据中的 id 是字符串，所以这里统一转换为字符串
            schema_info_dict = {str(item.get("id")): item for item in schema_info_list}
            need_to_vectorize_data_list = []
            need_to_delete_data_id_list = []
            
            # 构建已向量化数据的 id 集合（字符串格式），用于快速查找
            vectorized_id_set = {str(item.get("id")) for item in vectorized_data_list}

            for vectorized_item in vectorized_data_list:
                # 确保 vectorized_id 是字符串（因为插入时转换为字符串了）
                vectorized_id = str(vectorized_item.get("id"))
                # 1. 根据id判断哪些需要删除
                if vectorized_id not in schema_info_dict:
                    need_to_delete_data_id_list.append(vectorized_id)
                else:
                    # 2. 根据table_name、column_name和metadata判断哪些需要重新向量化
                    schema_info = schema_info_dict[vectorized_id]
                    schema_metadata = schema_info.get("metadata", {}) or {}
                    vectorized_metadata = vectorized_item.get("metadata", {}) or {}
                    
                    # 安全比较函数，处理 None 值
                    def safe_compare(val1, val2):
                        # 将 None 和空字符串视为相同
                        v1 = val1 if val1 is not None else ""
                        v2 = val2 if val2 is not None else ""
                        return str(v1) != str(v2)
                    
                    # 检查核心字段是否发生变化
                    if (safe_compare(schema_info.get("table_name"), vectorized_item.get("table_name")) or
                        safe_compare(schema_info.get("column_name"), vectorized_item.get("column_name")) or
                        safe_compare(schema_metadata.get("table_name_cn"), vectorized_metadata.get("table_name_cn")) or
                        safe_compare(schema_metadata.get("table_comment"), vectorized_metadata.get("table_comment")) or
                        safe_compare(schema_metadata.get("column_name_cn"), vectorized_metadata.get("column_name_cn")) or
                        safe_compare(schema_metadata.get("column_comment"), vectorized_metadata.get("column_comment"))):
                        need_to_delete_data_id_list.append(vectorized_id)
            
            # 构建需要向量化的数据列表（排除已存在且未修改的数据）
            for schema_info in schema_info_list:
                schema_id = str(schema_info.get("id"))  # 统一转换为字符串
                # 如果不在已向量化列表中，或者需要删除（已修改），则添加到需要向量化列表
                if schema_id not in vectorized_id_set or schema_id in need_to_delete_data_id_list:
                    need_to_vectorize_data_list.append(schema_info)
            
            if need_to_delete_data_id_list:
                vectorization_service.delete_data_by_id(vectorization_service.dense_collection_name, need_to_delete_data_id_list)
            
            if need_to_vectorize_data_list:
                # 批量向量化，然后插入（分批处理）
                total_count = len(need_to_vectorize_data_list)
                total_batches = (total_count + batch_size - 1) // batch_size
                
                self.logger.info(f"开始批量处理 {total_count} 条数据，分 {total_batches} 批，每批 {batch_size} 条")
                
                for batch_idx in range(0, total_count, batch_size):
                    batch_end = min(batch_idx + batch_size, total_count)
                    batch_data = need_to_vectorize_data_list[batch_idx:batch_end]
                    batch_num = batch_idx // batch_size + 1
                    
                    self.logger.info(f"处理第 {batch_num}/{total_batches} 批（{len(batch_data)} 条数据）...")
                    
                    # 批量向量化当前批次
                    vector_data = self._build_multi_dense_vector_data(batch_data)
                    
                    # 插入当前批次的向量数据
                    vectorization_service.insert_dense_vectors(
                        data=vector_data
                    )
                    
                    self.logger.info(f"第 {batch_num}/{total_batches} 批处理完成")

            else:
                self.logger.warning(f"数据源 {datasource_id} 没有可向量化的数据")
                return
            
            self.logger.info(f"数据源 {datasource_id} 的模式信息向量化完成")
            
        except Exception as e:
            self.logger.error(f"模式信息向量化失败: {e}", exc_info=True)
            raise e
    
    def sparse_vectorize(self, datasource_id: int, force_rebuild: bool = False, batch_size: int = 10):
        """
        模式信息向量化
            1. 检查数据源是否存在
            2. 从数据库中读取已同步的模式信息
            3. 将模式信息向量化并存储到Milvus向量数据库中
            
        Args:
            datasource_id: 数据源ID
            force_rebuild: 是否强制重建向量索引，默认为False
            batch_size: 批量处理大小，默认100条数据一批
            
        Note:
            此方法应该在 sync_schema 之后调用，确保模式信息已同步到数据库
        """
        try:
            # 检查数据源是否存在
            datasource = self._check_datasource(datasource_id)
            
            self.logger.info(f"开始对数据源 {datasource_id} ({datasource.name}) 进行模式信息向量化...")
            
            # 从数据库读取模式信息
            schema_info_list = self._build_sparse_schema_info(datasource_id)
            
            if not schema_info_list:
                self.logger.warning(f"数据源 {datasource_id} 没有模式信息，跳过向量化")
                return
            
            # 使用 SchemaVectorizationService 进行向量化
            vectorization_service = SchemaVectorizationService(collection_name=datasource.name)

            vectorized_data_list = vectorization_service.get_all_data(vectorization_service.sparse_collection_name)
            # 将 schema_info_list 转换为字典，以 id（字符串）为键，方便查找
            # 注意：向量化数据中的 id 是字符串，所以这里统一转换为字符串
            schema_info_dict = {str(item.get("id")): item for item in schema_info_list}
            need_to_vectorize_data_list = []
            need_to_delete_data_id_list = []
            
            # 构建已向量化数据的 id 集合（字符串格式），用于快速查找
            vectorized_id_set = {str(item.get("id")) for item in vectorized_data_list}

            for vectorized_item in vectorized_data_list:
                # 确保 vectorized_id 是字符串（因为插入时转换为字符串了）
                vectorized_id = str(vectorized_item.get("id"))
                # 1. 根据id判断哪些需要删除
                if vectorized_id not in schema_info_dict:
                    need_to_delete_data_id_list.append(vectorized_id)
                else:
                    # 2. 根据table_name、column_name和metadata判断哪些需要重新向量化
                    schema_info = schema_info_dict[vectorized_id]
                    schema_metadata = schema_info.get("metadata", {}) or {}
                    vectorized_metadata = vectorized_item.get("metadata", {}) or {}
                    
                    # 安全比较函数，处理 None 值
                    def safe_compare(val1, val2):
                        # 将 None 和空字符串视为相同
                        v1 = val1 if val1 is not None else ""
                        v2 = val2 if val2 is not None else ""
                        return str(v1) != str(v2)
                    
                    # 检查核心字段是否发生变化
                    if (safe_compare(schema_info.get("table_name"), vectorized_item.get("table_name")) or
                        safe_compare(schema_info.get("column_name"), vectorized_item.get("column_name")) or
                        safe_compare(schema_metadata.get("value"), vectorized_metadata.get("value"))):
                        need_to_delete_data_id_list.append(vectorized_id)
            
            # 构建需要向量化的数据列表（排除已存在且未修改的数据）
            for schema_info in schema_info_list:
                schema_id = str(schema_info.get("id"))  # 统一转换为字符串
                # 如果不在已向量化列表中，或者需要删除（已修改），则添加到需要向量化列表
                if schema_id not in vectorized_id_set or schema_id in need_to_delete_data_id_list:
                    need_to_vectorize_data_list.append(schema_info)
            
            if need_to_delete_data_id_list:
                vectorization_service.delete_data_by_id(vectorization_service.sparse_collection_name, need_to_delete_data_id_list)
            
            if need_to_vectorize_data_list:
                # 批量向量化，然后插入（分批处理）
                total_count = len(need_to_vectorize_data_list)
                total_batches = (total_count + batch_size - 1) // batch_size
                
                self.logger.info(f"开始批量处理 {total_count} 条数据，分 {total_batches} 批，每批 {batch_size} 条")
                
                for batch_idx in range(0, total_count, batch_size):
                    batch_end = min(batch_idx + batch_size, total_count)
                    batch_data = need_to_vectorize_data_list[batch_idx:batch_end]
                    batch_num = batch_idx // batch_size + 1
                    
                    self.logger.info(f"处理第 {batch_num}/{total_batches} 批（{len(batch_data)} 条数据）...")
                    
                    # 批量向量化当前批次
                    vector_data = self._build_sparse_vector_data(batch_data)
                    
                    # 插入当前批次的向量数据
                    vectorization_service.insert_sparse_vectors(
                        data=vector_data
                    )
                    
                    self.logger.info(f"第 {batch_num}/{total_batches} 批处理完成")

            else:
                self.logger.warning(f"数据源 {datasource_id} 没有可向量化的数据")
                return
            
            self.logger.info(f"数据源 {datasource_id} 的模式信息向量化完成")
            
        except Exception as e:
            self.logger.error(f"模式信息向量化失败: {e}", exc_info=True)
            raise e
    
    def _build_multi_dense_vector_data(self, schema_info_list: List[Dict]) -> List[Dict]:
        """
        构建多维密集向量化数据（批量向量化）
        
        Args:
            schema_info_list: 模式信息列表，每个元素包含：
                - id: 列ID
                - table_name: 表名
                - column_name: 列名
                - metadata: 元数据字典，包含 table_name_cn, column_name_cn, table_comment, column_comment
                
        Returns:
            向量化数据列表，格式为：
            [
                {
                    "id": "...",
                    "table_name": "...",
                    "column_name": "...",
                    "texts": {
                        "embedding_table_name_cn": "...",
                        "embedding_table_comment": "...",
                        "embedding_column_name_cn": "...",
                        "embedding_column_comment": "..."
                    }
                }
            ]
        """
        if not schema_info_list:
            return []
        
        self.logger.info(f"开始批量向量化 {len(schema_info_list)} 条模式信息...")
        
        # 收集所有需要向量化的文本（4个字段）
        texts_table_name_cn = []
        texts_table_comment = []
        texts_column_name_cn = []
        texts_column_comment = []
        
        for schema_info in schema_info_list:
            metadata = schema_info.get("metadata", {})
            texts_table_name_cn.append(metadata.get("table_name_cn", "") or "")
            texts_table_comment.append(metadata.get("table_comment", "") or "")
            texts_column_name_cn.append(metadata.get("column_name_cn", "") or "")
            texts_column_comment.append(metadata.get("column_comment", "") or "")
        

        
        # 批量获取所有向量
        self.logger.debug("批量生成 table_name_cn 向量...")
        vectors_table_name_cn = self.embedding_model.get_dense_embedding(texts_table_name_cn)
        
        self.logger.debug("批量生成 table_comment 向量...")
        vectors_table_comment = self.embedding_model.get_dense_embedding(texts_table_comment)
        
        self.logger.debug("批量生成 column_name_cn 向量...")
        vectors_column_name_cn = self.embedding_model.get_dense_embedding(texts_column_name_cn)
        
        self.logger.debug("批量生成 column_comment 向量...")
        vectors_column_comment = self.embedding_model.get_dense_embedding(texts_column_comment)
        
        # 组装向量化数据
        vector_data_list = []
        for idx, schema_info in enumerate(schema_info_list):
            metadata = schema_info.get("metadata", {})
            vector_data = {
                "id": str(schema_info.get("id")),  # 确保 id 是字符串
                "table_name": schema_info.get("table_name", ""),
                "column_name": schema_info.get("column_name", ""),
                "embedding_table_name": vectors_table_name_cn[idx],
                "embedding_table_comment": vectors_table_comment[idx],
                "embedding_column_name": vectors_column_name_cn[idx],
                "embedding_column_comment": vectors_column_comment[idx],
                "metadata": metadata
            }
            vector_data_list.append(vector_data)
        
        self.logger.info(f"批量向量化完成，共处理 {len(vector_data_list)} 条数据")
        return vector_data_list

    def _build_sparse_vector_data(self, schema_info_list: List[Dict]) -> List[Dict]:
        """
        构建稀疏向量化数据（批量向量化）
    
        """
        if not schema_info_list:
            return []
        
        self.logger.info(f"开始批量向量化 {len(schema_info_list)} 条模式信息...")

        # 收集需要向量化的文本和对应的索引
        need_to_vectorize_data_list = []
        for schema_info in schema_info_list:
            value = schema_info.get("metadata", {}).get("value", "")
            if value:
                need_to_vectorize_data_list.append(value)
        
        sparse_vectors = self.embedding_model.get_sparse_embedding(need_to_vectorize_data_list)
        
        # 组装向量化数据
        vector_data_list = []
        for idx, schema_info in enumerate(schema_info_list):
            metadata = schema_info.get("metadata", {})
            vector_data = {
                "id": str(schema_info.get("id")),  # 确保 id 是字符串
                "table_name": schema_info.get("table_name", ""),
                "column_name": schema_info.get("column_name", ""),
                "sparse_vector": sparse_vectors[idx],
                "metadata": metadata
            }
            vector_data_list.append(vector_data)
        
        self.logger.info(f"批量向量化完成，共处理 {len(vector_data_list)} 条数据")
        return vector_data_list
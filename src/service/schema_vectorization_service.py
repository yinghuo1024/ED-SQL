import logging
from contextlib import contextmanager
from typing import Dict, Optional, Any, List
from threading import Lock

from src.core.milvus.milvus_hybird import MilvusHybridService
from src.core.milvus.milvus_sparse import SparseMilvusService


class SchemaVectorizationService:
    """
    模式向量化服务类
    
    职责：
    1. 校验是否存在这个collection, 存在则使用，不存在则创建
    2. 提供向量化相关的操作函数（校验、向量化、存储等）
    3. 管理 Milvus 中的模式向量数据
    4. 不负责模式信息的读取，模式信息应由调用方提供
    """
    
    # 类级别的缓存：缓存已检查过的 collection 存在状态
    _collection_cache: Dict[str, bool] = {}
    _cache_lock = Lock()

    def __init__(self, collection_name: str):
        self.logger = logging.getLogger(__name__)
        self.base_collection_name = collection_name
        self.id_field = "id"
        self.scalar_fields = [
            {"name": "table_name", "dtype": "VARCHAR", "max_length": 255},
            {"name": "column_name", "dtype": "VARCHAR", "max_length": 255},
        ]

        # 稠密向量空间
        self.dense_collection_name = collection_name + "_dense"
        self.vector_fields = ["embedding_table_name", "embedding_table_comment", 
                              "embedding_column_name", "embedding_column_comment"]
        self.embedding_dim = 1024
        self.vector_service: Optional[MilvusHybridService] = None

        # 稀疏向量空间
        self.sparse_collection_name = collection_name + "_sparse"
        self.sparse_field = "sparse_vector"
        self.sparse_service: Optional[SparseMilvusService] = None

        # 初始化时检查并连接 collection
        self._ensure_collection_exists()

    def _create_milvus_client(self):
        """
        创建 MilvusClient 实例（用于简单的集合操作，不需要完整的 MilvusHybridService）
        
        Returns:
            MilvusClient: Milvus 客户端实例
        """
        from src.core.config import get_config
        from pymilvus import MilvusClient
        
        milvus_config = get_config().milvus
        client_params = {"uri": milvus_config.uri}
        if milvus_config.user:
            client_params["user"] = milvus_config.user
        if milvus_config.password:
            client_params["password"] = milvus_config.password
        if milvus_config.database_name:
            client_params["db_name"] = milvus_config.database_name
        
        return MilvusClient(**client_params)
    
    @contextmanager
    def _get_temp_client(self):
        """
        上下文管理器：创建临时 MilvusClient，使用后自动关闭
        
        Yields:
            MilvusClient: Milvus 客户端实例
        """
        client = None
        try:
            client = self._create_milvus_client()
            yield client
        finally:
            if client:
                client.close()

    def _check_collection_exists(
        self, 
        collection_name: str, 
        use_cache: bool = True
    ) -> bool:
        """
        检查指定集合是否存在（带缓存优化）
        
        Args:
            collection_name: 要检查的集合名称
            use_cache: 是否使用缓存，默认为 True
        
        Returns:
            bool: 集合是否存在
        """ 
        # 先检查缓存
        if use_cache:
            with self._cache_lock:
                if collection_name in self._collection_cache:
                    return self._collection_cache[collection_name]
        
        try:
            # 使用 MilvusClient 直接检查集合，避免创建完整的服务
            with self._get_temp_client() as temp_client:
                collections = temp_client.list_collections()
                exists = collection_name in collections
            
            # 更新缓存
            if use_cache:
                with self._cache_lock:
                    self._collection_cache[collection_name] = exists
            
            return exists
        except Exception as e:
            self.logger.error(f"检查集合 {collection_name} 是否存在时出错: {e}", exc_info=True)
            return False

    def _ensure_collection_exists(self):
        """
        确保集合存在，不存在则创建
        
        注意：此方法会初始化 self.vector_service 和 self.sparse_service 并保持连接。
        服务的 connect() 方法会自动创建集合（如果不存在）。
        """
        # 确保稠密向量服务已初始化并连接
        if self.vector_service is None:
            self.vector_service = MilvusHybridService(
                collection_name=self.dense_collection_name,
                vector_fields=self.vector_fields,
                embedding_dim=self.embedding_dim,
                id_field=self.id_field,
                scalar_fields=self.scalar_fields
            )

        if self.sparse_service is None:
            self.sparse_service = SparseMilvusService(
                collection_name=self.sparse_collection_name,
                sparse_field=self.sparse_field,
                id_field=self.id_field,
                scalar_fields=self.scalar_fields
            )
        
        if not self.vector_service.client:
            # 先检查集合是否存在（使用缓存）
            collection_existed = self._check_collection_exists(
                self.dense_collection_name, 
                use_cache=True
            )
            self.vector_service.connect()
            
            # 更新缓存（连接后集合肯定存在）
            with self._cache_lock:
                self._collection_cache[self.dense_collection_name] = True
            
            if not collection_existed:
                self.logger.info(f"稠密向量集合 {self.dense_collection_name} 已创建")
            else:
                self.logger.debug(f"稠密向量集合 {self.dense_collection_name} 已存在并已连接")
        
        if not self.sparse_service.client:
            collection_existed = self._check_collection_exists(
                self.sparse_collection_name,
                use_cache=True
            )
            self.sparse_service.connect()
            
            # 更新缓存（连接后集合肯定存在）
            with self._cache_lock:
                self._collection_cache[self.sparse_collection_name] = True
            
            if not collection_existed:
                self.logger.info(f"稀疏向量集合 {self.sparse_collection_name} 已创建")
            else:
                self.logger.debug(f"稀疏向量集合 {self.sparse_collection_name} 已存在并已连接")
    
    def _rebuild_collection(
        self,
        collection_name: str,
        service_attr: str,
        collection_type: str
    ) -> None:
        """
        重建集合的通用方法
        
        Args:
            collection_name: 集合名称
            service_attr: 服务属性名称（'vector_service' 或 'sparse_service'）
            collection_type: 集合类型描述（用于日志）
        """
        self.logger.info(f"强制重建模式：删除现有{collection_type}集合 {collection_name}")
        if self._check_collection_exists(collection_name, use_cache=True):
            with self._get_temp_client() as temp_client:
                temp_client.drop_collection(collection_name=collection_name)
            
            # 清除缓存并重置服务
            with self._cache_lock:
                if collection_name in self._collection_cache:
                    del self._collection_cache[collection_name]
            
            service = getattr(self, service_attr, None)
            if service:
                service.close()
                setattr(self, service_attr, None)
        
    def insert_dense_vectors(
        self,
        data: List[Dict[str, Any]],
        force_rebuild: bool = False
    ) -> None:
        """
        将向量化数据插入到 Milvus
        
        Args:
            data: 要插入的稠密向量数据列表
            force_rebuild: 是否强制重建集合（删除现有数据）
        """
        if not data:
            self.logger.warning("没有可插入的数据")
            return
        
        try:
            # 如果强制重建，先删除现有集合
            if force_rebuild:
                self._rebuild_collection(
                    self.dense_collection_name,
                    "vector_service",
                    "稠密向量"
                )
            
            self._ensure_collection_exists()

            # 插入向量数据
            self.logger.info(f"开始插入 {len(data)} 条稠密向量数据...")
            self.vector_service.insert_vectors(data)
            
            self.logger.info(f"模式信息向量化完成，共处理 {len(data)} 条数据")
            
        except Exception as e:
            self.logger.error(f"向量化并存储失败: {e}", exc_info=True)
            raise

    def insert_sparse_vectors(
        self, 
        data: List[Dict[str, Any]],
        force_rebuild: bool = False
    ) -> None:
        """
        将稀疏向量数据插入到 Milvus
        
        Args:
            data: 要插入的稀疏向量数据列表
            force_rebuild: 是否强制重建集合（删除现有数据）
        """
        if not data:
            self.logger.warning("没有可插入的稀疏向量数据")
            return
        
        try:
            if force_rebuild:
                self._rebuild_collection(
                    self.sparse_collection_name,
                    "sparse_service",
                    "稀疏向量"
                )
            
            self._ensure_collection_exists()
            # 插入稀疏向量数据
            self.logger.info(f"开始插入 {len(data)} 条稀疏向量数据...")
            self.sparse_service.insert_sparse_vectors(data)
            self.logger.info(f"稀疏向量插入完成，共处理 {len(data)} 条数据")
            
        except Exception as e:
            self.logger.error(f"稀疏向量插入失败: {e}", exc_info=True)
            raise

    def delete_collection(self) -> bool:
        """
        删除当前集合的所有向量数据
        
        Returns:
            bool: 是否删除了至少一个集合
        """
        deleted_any = False
        
        try:
            with self._get_temp_client() as temp_client:
                # 删除稠密向量集合
                if self._check_collection_exists(self.dense_collection_name, use_cache=True):
                    temp_client.drop_collection(collection_name=self.dense_collection_name)
                    deleted_any = True
                    
                    # 清除缓存
                    with self._cache_lock:
                        if self.dense_collection_name in self._collection_cache:
                            del self._collection_cache[self.dense_collection_name]
                    
                    # 关闭并重置 vector_service
                    if self.vector_service:
                        self.vector_service.close()
                        self.vector_service = None
                    
                    self.logger.info(f"稠密向量集合 {self.dense_collection_name} 已删除")
                else:
                    self.logger.debug(f"稠密向量集合 {self.dense_collection_name} 不存在，无需删除")
                
                # 删除稀疏向量集合
                if self._check_collection_exists(self.sparse_collection_name, use_cache=True):
                    temp_client.drop_collection(collection_name=self.sparse_collection_name)
                    deleted_any = True
                    
                    # 清除缓存
                    with self._cache_lock:
                        if self.sparse_collection_name in self._collection_cache:
                            del self._collection_cache[self.sparse_collection_name]
                    
                    # 关闭并重置 sparse_service
                    if self.sparse_service:
                        self.sparse_service.close()
                        self.sparse_service = None
                    
                    self.logger.info(f"稀疏向量集合 {self.sparse_collection_name} 已删除")
                else:
                    self.logger.debug(f"稀疏向量集合 {self.sparse_collection_name} 不存在，无需删除")
            
            return deleted_any
            
        except Exception as e:
            self.logger.error(f"删除集合失败: {e}", exc_info=True)
            raise
        finally:
            if temp_client:
                temp_client.close()
    
    def get_all_data(self, collection_name: str) -> List[Dict[str, Any]]:
        """
        获取所有向量数据
        
        Args:
            collection_name: 集合名称
        
        Returns:
            List[Dict[str, Any]]: 所有数据列表
        """
        try:
            if self._check_collection_exists(collection_name, use_cache=True):
                self._ensure_collection_exists()
                if collection_name == self.dense_collection_name:
                    return self.vector_service.get_all_data()
                elif collection_name == self.sparse_collection_name:
                    return self.sparse_service.get_all_data()
                else:
                    self.logger.warning(f"集合 {collection_name} 不存在，无法获取数据")
                    return []
            else:
                return []
        except Exception as e:
            self.logger.error(f"获取所有数据失败: {e}", exc_info=True)
            raise

    def get_data_by_id(self, collection_name: str, data_id_list: List[str]) -> List[Dict[str, Any]]:
        """
        根据ID获取向量数据
        
        Args:
            data_id_list: 数据ID列表
        
        Returns:
            List[Dict[str, Any]]: 匹配的数据列表
        """
        try:
            if self._check_collection_exists(collection_name, use_cache=True):
                self._ensure_collection_exists()
                if collection_name == self.dense_collection_name:
                    return self.vector_service.get_data_by_id(data_id_list)
                elif collection_name == self.sparse_collection_name:
                    return self.sparse_service.get_data_by_id(data_id_list)
                else:
                    self.logger.warning(f"集合 {collection_name} 不存在，无法获取数据")
                    return []
            else:
                return []
        except Exception as e:
            self.logger.error(f"根据ID获取数据失败: {e}", exc_info=True)
            raise
    
    def delete_data_by_id(self, collection_name: str, data_id_list: List[str]) -> bool:
        """
        删除指定ID的向量数据
        
        Args:
            data_id_list: 要删除的数据ID列表
        
        Returns:
            bool: 是否成功
        """
        try:
            if self._check_collection_exists(collection_name, use_cache=True):
                self._ensure_collection_exists()
                if collection_name == self.dense_collection_name:
                    self.vector_service.delete_data_by_id(data_id_list)
                elif collection_name == self.sparse_collection_name:
                    self.sparse_service.delete_data_by_id(data_id_list)
                else:
                    self.logger.warning(f"集合 {collection_name} 不存在，无法删除数据")
                    return False
                return True
            else:
                self.logger.warning(f"集合 {collection_name} 不存在，无法删除数据")
                return False
        except Exception as e:
            self.logger.error(f"删除数据失败: {e}", exc_info=True)
            raise

    def close(self):
        """
        关闭连接并清理资源
        """
        if self.vector_service:
            self.vector_service.close()
            self.vector_service = None
        
        if self.sparse_service:
            self.sparse_service.close()
            self.sparse_service = None
        
        self.logger.debug("所有服务连接已关闭")
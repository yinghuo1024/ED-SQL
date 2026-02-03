import json
import logging
from abc import ABC, abstractmethod
from typing import Any, Optional, List, Dict

from pymilvus import CollectionSchema, DataType, FieldSchema, MilvusClient
from pymilvus.milvus_client import IndexParams

from ..config import get_config

class BaseMilvusService(ABC):
    """
    Milvus 服务基类，提供连接管理和集合管理的基础功能。

    职责：
        * 管理 Milvus 连接
        * 提供集合创建的基础框架（子类需实现具体的 schema）
        * 维护连接缓存，复用相同配置的连接
        * 提供公共的字段创建和类型转换方法
    """

    # 类级别的连接缓存，用于复用相同配置的连接
    _client_cache: Dict[str, Any] = {}
    
    # Milvus 单次查询的最大限制
    MAX_QUERY_LIMIT = 16384

    def __init__(
        self,
        collection_name: Optional[str] = None,
    ):
        """初始化
        
        Args:
            collection_name: 集合名称，默认从配置获取
        """
        self.milvus_config = get_config().milvus
        self.logger = logging.getLogger(__name__)
        self.client: Optional[MilvusClient] = None
        self._collection_name = collection_name or self.milvus_config.collection
        self._cache_key = self._build_cache_key()

    @property
    def collection_name(self) -> str:
        """集合名称"""
        return self._collection_name

    def _build_cache_key(self) -> str:
        """构建缓存键，包含 URI、数据库名和集合名以确保唯一性"""
        return f"{self.milvus_config.uri}:{self.milvus_config.database_name}:{self.collection_name}"

    @abstractmethod
    def _create_collection_schema(self) -> CollectionSchema:
        """
            创建集合的 schema。
        
            子类必须实现此方法，根据具体的数据格式定义集合的字段结构。
            
            Returns:
                CollectionSchema 对象
        """
        pass

    @abstractmethod
    def _create_index_params(self) -> IndexParams:
        """
        获取索引参数
        
        Returns:
            IndexParams 对象，包含索引配置
        """
        return IndexParams()

    @staticmethod
    def _parse_dtype(dtype_raw: Any) -> DataType:
        """
        将字符串或 DataType 枚举转换为 DataType 枚举
        
        Args:
            dtype_raw: 数据类型，可以是字符串或 DataType 枚举
            
        Returns:
            DataType 枚举值
        """
        if isinstance(dtype_raw, str):
            dtype_str = dtype_raw.upper()
            dtype_map = {
                "VARCHAR": DataType.VARCHAR,
                "INT64": DataType.INT64,
                "INT": DataType.INT64,
                "FLOAT": DataType.FLOAT,
                "DOUBLE": DataType.DOUBLE,
                "BOOL": DataType.BOOL,
                "BOOLEAN": DataType.BOOL,
            }
            return dtype_map.get(dtype_str, DataType.VARCHAR)
        return dtype_raw if isinstance(dtype_raw, DataType) else DataType.VARCHAR

    def _create_scalar_fields(self, scalar_fields: List[Dict[str, Any]]) -> List[FieldSchema]:
        """
        创建标量字段列表
        
        Args:
            scalar_fields: 标量字段定义列表，每个字段为字典，包含：
                - name: 字段名（必需）
                - dtype: 数据类型，可以是字符串或 DataType 枚举（可选，默认 VARCHAR）
                - max_length: 最大长度，仅对 VARCHAR 类型有效（可选，默认 255）
        
        Returns:
            FieldSchema 对象列表
        """
        fields = []
        for field_def in scalar_fields:
            field_name = field_def.get("name")
            if not field_name:
                raise ValueError("标量字段定义中缺少必需的 'name' 字段")
            
            field_dtype = self._parse_dtype(field_def.get("dtype", DataType.VARCHAR))
            max_length = field_def.get("max_length", 255)
            
            if field_dtype == DataType.VARCHAR:
                fields.append(
                    FieldSchema(
                        name=field_name,
                        dtype=field_dtype,
                        max_length=max_length,
                    )
                )
            else:
                fields.append(
                    FieldSchema(
                        name=field_name,
                        dtype=field_dtype,
                    )
                )
        return fields

    def _create_primary_key_field(
        self, 
        field_name: str = "id", 
        max_length: int = 512
    ) -> FieldSchema:
        """
        创建主键字段
        
        Args:
            field_name: 主键字段名称，默认 "id"
            max_length: 最大长度，默认 512
        
        Returns:
            FieldSchema 对象
        """
        return FieldSchema(
            name=field_name,
            dtype=DataType.VARCHAR,
            max_length=max_length,
            is_primary=True,
            auto_id=False,
        )

    def _ensure_collection_exists(self) -> None:
        """
        确保集合存在（如果不存在则创建），并确保集合已加载到内存中。
        
        Raises:
            RuntimeError: 如果集合创建失败
        """
        try:
            collections = self.client.list_collections()
            collection_created = False
            
            if self.collection_name not in collections:
                collection_created = self._create_collection()
            
            # 确保集合已加载到内存中
            self._ensure_collection_loaded(collection_created)
                
        except Exception as e:
            self.logger.error("Could not ensure collection exists: %s", e, exc_info=True)
            raise

    def _create_collection(self) -> bool:
        """
        创建 Milvus 集合
        
        Returns:
            True 如果集合被创建，False 如果已存在
            
        Raises:
            RuntimeError: 如果集合创建失败
        """
        schema = self._create_collection_schema()
        index_params = self._create_index_params()
        self.client.create_collection(
            collection_name=self.collection_name,
            schema=schema,
            index_params=index_params,
        )
        self.logger.info("Created Milvus collection: %s", self.collection_name)
        
        # 验证集合是否真的创建成功
        collections_after = self.client.list_collections()
        if self.collection_name not in collections_after:
            raise RuntimeError(
                f"集合 {self.collection_name} 创建失败：集合在创建后仍然不存在"
            )
        return True

    def _ensure_collection_loaded(self, collection_created: bool = False) -> None:
        """
        确保集合已加载到内存中
        
        Args:
            collection_created: 是否刚刚创建了集合
        """
        try:
            # 检查集合是否已加载
            load_state_info = self.client.get_load_state(collection_name=self.collection_name)
            # get_load_state 返回字典，包含 load_state 字段
            load_state = (
                load_state_info.get("load_state") 
                if isinstance(load_state_info, dict) 
                else str(load_state_info)
            )
            
            # 检查是否已加载（可能是 "LoadStateLoaded" 或 "Loaded"）
            loaded_states = ["LoadStateLoaded", "Loaded"]
            if load_state not in loaded_states:
                self.client.load_collection(collection_name=self.collection_name)
                if not collection_created:
                    self.logger.debug(f"集合 {self.collection_name} 已加载到内存")
            else:
                self.logger.debug(f"集合 {self.collection_name} 已在内存中")
        except Exception as load_error:
            # 如果 get_load_state 或 load_collection 失败，记录警告但继续
            # 某些 Milvus 版本或配置可能不需要显式 load
            self.logger.debug(
                f"检查/加载集合状态时出错（可能不需要显式 load）: {load_error}"
            )

    def connect(self) -> None:
        """
            创建 Milvus 客户端连接（幂等操作）。
        
            使用类级别缓存来复用相同配置的连接。
        """
        if self.client:
            return

        # 尝试从缓存获取连接
        if self._cache_key in self._client_cache:
            self.client = self._client_cache[self._cache_key]
            self.logger.debug("Reusing cached Milvus connection: %s", self.collection_name)
            return

        # 缓存未命中，创建新连接
        try:
            self.client = self._create_milvus_client()
            self._ensure_collection_exists()
            
            # 将新连接添加到缓存
            self._client_cache[self._cache_key] = self.client
            self.logger.debug("Created new Milvus connection: %s", self.collection_name)
        except Exception as e:
            raise ConnectionError(f"Failed to connect to Milvus: {str(e)}")

    def _create_milvus_client(self) -> MilvusClient:
        """创建 MilvusClient 实例"""
        client_params = {"uri": self.milvus_config.uri}
        if self.milvus_config.user:
            client_params["user"] = self.milvus_config.user
        if self.milvus_config.password:
            client_params["password"] = self.milvus_config.password
        if self.milvus_config.database_name:
            client_params["db_name"] = self.milvus_config.database_name
        
        try:
            return MilvusClient(**client_params)
        except (TypeError, ValueError) as e:
            raise ValueError(f"Failed to create Milvus client: {str(e)}")

    def create_collection(self) -> None:
        """确保集合存在的公共接口（显式初始化）。"""
        if not self.client:
            self.connect()
        self._ensure_collection_exists()

    def get_milvus_client(self) -> MilvusClient:
        """获取底层的 MilvusClient 实例。
        
        此方法对于需要直接访问 MilvusClient 的高级操作很有用
        （例如，自定义 schema 创建、多个向量字段等）。
        
        Returns:
            MilvusClient 实例
        """
        if not self.client:
            self.connect()
        
        if isinstance(self.client, MilvusClient):
            return self.client
        
        raise ValueError("Client is not a MilvusClient")

    def get_data_by_id(self, data_id_list: List[str]) -> List[Dict[str, Any]]:
        """
        根据ID获取数据
        
        Args:
            data_id_list: 数据ID列表
            
        Returns:
            数据字典列表
            
        Raises:
            RuntimeError: 如果查询失败
        """
        if not data_id_list:
            return []
        
        if not self.client:
            self.connect()
        
        try:
            # 构建正确的 Milvus filter 表达式
            # 对于 VARCHAR 类型的 id 字段，需要使用引号
            id_list_str = json.dumps(data_id_list)
            filter_expr = f'id in {id_list_str}'
            
            return self.client.query(
                collection_name=self.collection_name,
                filter=filter_expr,
                output_fields=["*"],
            )
        except Exception as e:
            self.logger.error(f"❌ 获取数据失败: {e}", exc_info=True)
            raise RuntimeError(f"获取数据失败: {e}") from e

    def get_all_data(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        获取所有数据
        
        Args:
            limit: 可选，限制返回的数据条数。如果不提供，默认使用 16384（Milvus 单次查询的最大限制）
        
        Note:
            Milvus 对单次查询的结果窗口有限制：offset + limit <= MAX_QUERY_LIMIT
            因此单次查询最多只能获取 MAX_QUERY_LIMIT 条数据
        
        Returns:
            数据字典列表
        """
        if not self.client:
            self.connect()
        
        try:
            # 如果指定了 limit，确保不超过最大限制
            if limit is not None:
                if limit <= 0:
                    raise ValueError("limit 必须大于 0")
                query_limit = min(limit, self.MAX_QUERY_LIMIT)
                if limit > self.MAX_QUERY_LIMIT:
                    self.logger.warning(
                        f"请求的 limit ({limit}) 超过 Milvus 单次查询限制 ({self.MAX_QUERY_LIMIT})，"
                        f"将只返回前 {query_limit} 条数据"
                    )
            else:
                # 默认使用最大限制
                query_limit = self.MAX_QUERY_LIMIT
            
            return self.client.query(
                collection_name=self.collection_name,
                filter=None,  # None 或空字符串表示获取所有数据
                limit=query_limit,
                output_fields=["*"],
            )
        except Exception as e:
            self.logger.error(f"❌ 获取所有数据失败: {e}", exc_info=True)
            raise RuntimeError(f"获取所有数据失败: {e}") from e

    def delete_data_by_id(self, data_id_list: List[str]) -> bool:
        """
        根据ID删除数据
        
        Args:
            data_id_list: 要删除的数据ID列表
            
        Returns:
            删除是否成功
        """
        if not data_id_list:
            self.logger.warning("删除数据失败: data_id_list 为空")
            return False
        
        if not self.client:
            self.connect()
        
        try:
            # 尝试使用 ids 参数（MilvusClient 通常支持）
            try:
                result = self.client.delete(
                    collection_name=self.collection_name,
                    ids=data_id_list,
                )
                self.logger.debug(f"成功删除 {len(data_id_list)} 条数据（使用 ids 参数）")
                return result
            except (TypeError, ValueError, AttributeError) as e:
                # 如果不支持 ids 参数，使用 filter 表达式
                self.logger.debug(f"ids 参数不支持，使用 filter 表达式: {e}")
                id_list_str = json.dumps(data_id_list)
                filter_expr = f'id in {id_list_str}'
                
                result = self.client.delete(
                    collection_name=self.collection_name,
                    filter=filter_expr,
                )
                self.logger.debug(f"成功删除 {len(data_id_list)} 条数据（使用 filter 表达式）")
                return result
        except Exception as e:
            self.logger.error(f"❌ 删除数据失败: {e}", exc_info=True)
            raise RuntimeError(f"删除数据失败: {e}") from e

    def close(self) -> None:
        """释放底层客户端资源（幂等操作）。
        
        注意：由于使用简单缓存，不会真正关闭连接，只是清除实例引用。
        连接会在 Python 垃圾回收时自动清理。
        """
        if not hasattr(self, "client") or not self.client:
            return
        
        # 从缓存中移除（如果存在）
        if self._cache_key in self._client_cache:
            if self._client_cache[self._cache_key] is self.client:
                # 尝试关闭连接（仅对 MilvusClient）
                if isinstance(self.client, MilvusClient) and hasattr(self.client, "close"):
                    try:
                        self.client.close()
                        self.logger.debug("Closed Milvus connection: %s", self.collection_name)
                    except Exception as e:
                        self.logger.warning("Error closing Milvus connection: %s", str(e))
                del self._client_cache[self._cache_key]
        
        self.client = None

    def __del__(self) -> None:  # pragma: no cover - best-effort cleanup
        """Best-effort cleanup when instance is garbage collected."""
        try:
            self.close()
        except Exception:
            pass
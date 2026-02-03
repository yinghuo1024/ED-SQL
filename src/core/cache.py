"""
    通用缓存工具类
    提供 LRU 缓存功能，支持资源自动清理
"""

import logging
from collections import OrderedDict
from typing import TypeVar, Callable, Optional, Generic

logger = logging.getLogger(__name__)

K = TypeVar('K')  # Key type
V = TypeVar('V')  # Value type

class LRUCache(Generic[K, V]):
    """
    LRU (Least Recently Used) 缓存实现
    
    支持：
    - 自动清理最久未使用的项
    - 自定义清理回调函数（用于资源释放）
    - 可配置的最大缓存大小
    """

    def __init__(
        self,
        max_size: int = 100,
        dispose_callback: Optional[Callable[[K, V], None]] = None
    ):
        """
        初始化 LRU 缓存
        
        Args:
            max_size: 最大缓存大小，默认 100
            dispose_callback: 当项被移除时调用的回调函数，接收 (key, value) 参数
        """
        self._cache: OrderedDict[K, V] = OrderedDict()
        self._max_size = max(1, max_size)  # 至少为 1
        self._dispose_callback = dispose_callback

    def get(self, key: K) -> Optional[V]:
        """
        获取缓存项
        
        Args:
            key: 缓存键
            
        Returns:
            缓存值，如果不存在返回 None
        """
        if key not in self._cache:
            return None
        
        # 移动到末尾（标记为最近使用）
        self._cache.move_to_end(key)
        return self._cache[key]

    def put(self, key: K, value: V) -> Optional[V]:
        """
        添加或更新缓存项
        
        Args:
            key: 缓存键
            value: 缓存值
            
        Returns:
            如果替换了旧值，返回旧值；否则返回 None
        """
        old_value = None
        
        # 如果键已存在，先移除旧值
        if key in self._cache:
            old_value = self._cache.pop(key)
            if self._dispose_callback and old_value is not None:
                try:
                    self._dispose_callback(key, old_value)
                except Exception as e:
                    logger.warning(f"Error in dispose callback for key {key}: {e}")
        
        # 如果缓存已满，移除最旧的项
        if len(self._cache) >= self._max_size:
            oldest_key, oldest_value = self._cache.popitem(last=False)
            if self._dispose_callback:
                try:
                    self._dispose_callback(oldest_key, oldest_value)
                except Exception as e:
                    logger.warning(f"Error disposing oldest item {oldest_key}: {e}")
        
        # 添加新项到末尾
        self._cache[key] = value
        return old_value

    def remove(self, key: K) -> Optional[V]:
        """
        移除指定键的缓存项
        
        Args:
            key: 缓存键
            
        Returns:
            被移除的值，如果不存在返回 None
        """
        if key not in self._cache:
            return None
        
        value = self._cache.pop(key)
        if self._dispose_callback:
            try:
                self._dispose_callback(key, value)
            except Exception as e:
                logger.warning(f"Error in dispose callback for key {key}: {e}")
        
        return value

    def clear(self):
        """清空所有缓存项"""
        if self._dispose_callback:
            for key, value in list(self._cache.items()):
                try:
                    self._dispose_callback(key, value)
                except Exception as e:
                    logger.warning(f"Error disposing item {key}: {e}")
        
        self._cache.clear()

    def contains(self, key: K) -> bool:
        """检查键是否存在"""
        return key in self._cache

    def size(self) -> int:
        """获取当前缓存大小"""
        return len(self._cache)

    def max_size(self) -> int:
        """获取最大缓存大小"""
        return self._max_size

    def set_max_size(self, max_size: int):
        """
        设置最大缓存大小
        
        如果新的大小小于当前缓存大小，会移除多余的项
        """
        new_max_size = max(1, max_size)
        self._max_size = new_max_size
        
        # 如果当前缓存超过新的大小，移除多余的项
        while len(self._cache) > new_max_size:
            oldest_key, oldest_value = self._cache.popitem(last=False)
            if self._dispose_callback:
                try:
                    self._dispose_callback(oldest_key, oldest_value)
                except Exception as e:
                    logger.warning(f"Error disposing item {oldest_key}: {e}")

    def keys(self):
        """获取所有键的视图"""
        return self._cache.keys()

    def values(self):
        """获取所有值的视图"""
        return self._cache.values()

    def items(self):
        """获取所有键值对的视图"""
        return self._cache.items()

    def __len__(self) -> int:
        """支持 len() 函数"""
        return len(self._cache)

    def __contains__(self, key: K) -> bool:
        """支持 'in' 操作符"""
        return key in self._cache

    def __repr__(self) -> str:
        return f"LRUCache(max_size={self._max_size}, current_size={len(self._cache)})"


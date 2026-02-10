<template>
  <div class="knowledge-memory-container page-content-width">
    <KnowledgeNav />
    <div class="flex items-center justify-between mb-6">
      <h1 class="text-2xl font-bold page-title">记忆管理</h1>
      <el-button type="primary" :icon="Plus" @click="handleCreate">
        新建记忆
      </el-button>
    </div>

    <el-alert
      title="功能说明"
      type="info"
      :closable="false"
      class="mb-4 info-alert"
    >
      <p>记忆用于存储与当前用户相关的事实、偏好、摘要或模式信息，便于对话中复用。</p>
    </el-alert>

    <!-- 筛选 -->
    <div class="mb-4 flex gap-4 flex-wrap">
      <el-select
        v-model="filterType"
        placeholder="记忆类型"
        clearable
        style="width: 140px"
        @change="loadMemories"
      >
        <el-option
          v-for="t in MEMORY_TYPES"
          :key="t.value"
          :label="t.label"
          :value="t.value"
        />
      </el-select>
      <el-button :icon="Refresh" @click="loadMemories">刷新</el-button>
    </div>

    <div class="table-container soft-card">
      <el-table :data="memories" v-loading="loading" stripe>
        <el-table-column prop="memory_type" label="类型" width="100">
          <template #default="{ row }">
            <el-tag size="small">{{ typeLabel(row.memory_type) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="content" label="内容" min-width="300" show-overflow-tooltip />
        <el-table-column prop="session_id" label="会话ID" width="120" show-overflow-tooltip />
        <el-table-column prop="update_time" label="更新时间" width="180" />
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button size="small" :icon="Edit" @click="handleEdit(row)">编辑</el-button>
            <el-button
              size="small"
              type="danger"
              :icon="Delete"
              @click="handleDelete(row.id)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pagination-wrap">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          @current-change="loadMemories"
          @size-change="loadMemories"
        />
      </div>
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="editingItem ? '编辑记忆' : '新建记忆'"
      width="560px"
    >
      <el-form :model="form" label-width="90px">
        <el-form-item label="类型" required>
          <el-select v-model="form.memory_type" placeholder="选择类型" style="width: 100%">
            <el-option
              v-for="t in MEMORY_TYPES"
              :key="t.value"
              :label="t.label"
              :value="t.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="内容" required>
          <el-input
            v-model="form.content"
            type="textarea"
            :rows="4"
            placeholder="记忆内容"
          />
        </el-form-item>
        <el-form-item label="会话ID">
          <el-input v-model="form.session_id" placeholder="可选，来源会话" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">
          确定
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Edit, Delete, Refresh } from '@element-plus/icons-vue'
import KnowledgeNav from '@/components/KnowledgeNav.vue'
import { useAuthStore } from '@/stores/auth'
import {
  listMemories,
  createMemory,
  updateMemory,
  deleteMemory,
  MEMORY_TYPES,
  type MemoryItem,
  type MemoryCreatePayload,
  type MemoryUpdatePayload,
} from '@/api/memory'

const authStore = useAuthStore()
const currentUserId = computed(() => authStore.user?.id)

const memories = ref<MemoryItem[]>([])
const loading = ref(false)
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const filterType = ref<string>('')
const dialogVisible = ref(false)
const submitting = ref(false)
const editingItem = ref<MemoryItem | null>(null)

const form = reactive({
  memory_type: 'fact',
  content: '',
  session_id: '',
})

function typeLabel(value: string) {
  return MEMORY_TYPES.find((t) => t.value === value)?.label ?? value
}

async function loadMemories() {
  const uid = currentUserId.value
  if (uid == null) {
    ElMessage.warning('请先登录')
    return
  }
  loading.value = true
  try {
    const res = await listMemories({
      user_id: uid,
      memory_type: filterType.value || undefined,
      limit: pageSize.value,
      offset: (page.value - 1) * pageSize.value,
    })
    memories.value = res.items
    total.value = res.total
  } catch (e: any) {
    ElMessage.error(e?.message || '加载记忆列表失败')
  } finally {
    loading.value = false
  }
}

function handleCreate() {
  editingItem.value = null
  form.memory_type = 'fact'
  form.content = ''
  form.session_id = ''
  dialogVisible.value = true
}

function handleEdit(row: MemoryItem) {
  editingItem.value = row
  form.memory_type = row.memory_type
  form.content = row.content
  form.session_id = row.session_id ?? ''
  dialogVisible.value = true
}

async function handleSubmit() {
  const uid = currentUserId.value
  if (uid == null) return
  if (!form.content.trim()) {
    ElMessage.warning('请填写内容')
    return
  }
  submitting.value = true
  try {
    if (editingItem.value) {
      const payload: MemoryUpdatePayload = {
        memory_type: form.memory_type,
        content: form.content.trim(),
        session_id: form.session_id.trim() || undefined,
      }
      await updateMemory(editingItem.value.id, payload)
      ElMessage.success('更新成功')
    } else {
      const payload: MemoryCreatePayload = {
        user_id: uid,
        memory_type: form.memory_type,
        content: form.content.trim(),
        session_id: form.session_id.trim() || undefined,
      }
      await createMemory(payload)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    loadMemories()
  } catch (e: any) {
    ElMessage.error(e?.message || '操作失败')
  } finally {
    submitting.value = false
  }
}

async function handleDelete(id: number) {
  try {
    await ElMessageBox.confirm('确定要删除这条记忆吗？', '提示', {
      type: 'warning',
    })
    await deleteMemory(id)
    ElMessage.success('删除成功')
    loadMemories()
  } catch (e: any) {
    if (e !== 'cancel') {
      ElMessage.error(e?.message || '删除失败')
    }
  }
}

onMounted(() => {
  if (currentUserId.value != null) {
    loadMemories()
  }
})
</script>

<style lang="scss" scoped>
.knowledge-memory-container {
  max-width: 1400px;
  margin: 0 auto;
}

.page-title {
  color: var(--text-title);
}

.info-alert {
  border-radius: var(--radius-lg) !important;
}

.table-container {
  border-radius: var(--radius-xl);
  overflow: hidden;
  padding: 0;

  :deep(.el-table) {
    border-radius: var(--radius-xl);

    &::before {
      display: none;
    }

    tr:hover > td {
      background: var(--bg-hover) !important;
    }

    th.el-table__cell {
      background: var(--bg-secondary) !important;
      border-bottom: 1px solid var(--border-light) !important;
      color: var(--text-title);
      font-weight: 600;
    }

    td.el-table__cell {
      border-bottom: 1px solid var(--border-light) !important;
      color: var(--text-body);
    }

    .el-table__row--striped td.el-table__cell {
      background: var(--bg-tertiary) !important;
    }
  }
}

.pagination-wrap {
  padding: 16px;
  display: flex;
  justify-content: flex-end;
}

:deep(.el-dialog) {
  border-radius: var(--radius-2xl) !important;

  .el-dialog__header {
    border-bottom: 1px solid var(--border-light);
    padding: 20px 24px;
  }

  .el-dialog__title {
    color: var(--text-title);
    font-weight: 600;
  }

  .el-dialog__body {
    padding: 24px;
  }

  .el-form-item__label {
    color: var(--text-body);
  }
}
</style>

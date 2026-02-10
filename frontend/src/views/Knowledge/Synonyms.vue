<template>
  <div class="knowledge-synonyms-container page-content-width">
    <KnowledgeNav />
    <div class="flex items-center justify-between mb-6">
      <h1 class="text-2xl font-bold page-title">同义词解释</h1>
      <el-button type="primary" :icon="Plus" @click="handleCreate">
        新建同义词
      </el-button>
    </div>

    <el-alert
      title="功能说明"
      type="info"
      :closable="false"
      class="mb-4 info-alert"
    >
      <p>同义词解释功能用于定义业务术语的同义词，帮助系统更好地理解用户查询意图。</p>
      <p class="mt-2">例如：将"客户"、"用户"、"会员"定义为同义词。</p>
    </el-alert>

    <div class="table-container soft-card">
      <el-table :data="synonyms" v-loading="loading" stripe>
        <el-table-column prop="term" label="术语" width="150" />
        <el-table-column prop="synonyms" label="同义词" min-width="300">
          <template #default="{ row }">
            <el-tag
              v-for="synonym in row.synonyms"
              :key="synonym"
              class="mr-2 mb-1 synonym-tag"
            >
              {{ synonym }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="描述" show-overflow-tooltip />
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
    </div>

    <!-- 创建/编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingSynonym ? '编辑同义词' : '新建同义词'"
      width="600px"
    >
      <el-form :model="formData" label-width="100px">
        <el-form-item label="术语" required>
          <el-input v-model="formData.term" placeholder="请输入术语" />
        </el-form-item>
        <el-form-item label="同义词" required>
          <el-input
            v-model="synonymsInput"
            type="textarea"
            :rows="3"
            placeholder="请输入同义词，用逗号分隔"
          />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="formData.description"
            type="textarea"
            :rows="2"
            placeholder="请输入描述信息"
          />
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
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import KnowledgeNav from '@/components/KnowledgeNav.vue'
import { Plus, Edit, Delete } from '@element-plus/icons-vue'

interface Synonym {
  id: number
  term: string
  synonyms: string[]
  description?: string
}

const synonyms = ref<Synonym[]>([])
const loading = ref(false)
const dialogVisible = ref(false)
const submitting = ref(false)
const editingSynonym = ref<Synonym | null>(null)
const synonymsInput = ref('')

const formData = ref({
  term: '',
  description: '',
})

const loadSynonyms = async () => {
  loading.value = true
  try {
    synonyms.value = []
  } catch (error: any) {
    ElMessage.error(error.message || '加载同义词列表失败')
  } finally {
    loading.value = false
  }
}

const handleCreate = () => {
  editingSynonym.value = null
  formData.value = {
    term: '',
    description: '',
  }
  synonymsInput.value = ''
  dialogVisible.value = true
}

const handleEdit = (row: Synonym) => {
  editingSynonym.value = row
  formData.value = {
    term: row.term,
    description: row.description || '',
  }
  synonymsInput.value = row.synonyms.join(', ')
  dialogVisible.value = true
}

const handleSubmit = async () => {
  if (!formData.value.term || !synonymsInput.value.trim()) {
    ElMessage.warning('请填写必填项')
    return
  }

  submitting.value = true
  try {
    ElMessage.success(editingSynonym.value ? '更新成功' : '创建成功')
    dialogVisible.value = false
    loadSynonyms()
  } catch (error: any) {
    ElMessage.error(error.message || '操作失败')
  } finally {
    submitting.value = false
  }
}

const handleDelete = async (id: number) => {
  try {
    await ElMessageBox.confirm('确定要删除这个同义词吗？', '提示', {
      type: 'warning',
    })
    ElMessage.success('删除成功')
    loadSynonyms()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '删除失败')
    }
  }
}

onMounted(() => {
  loadSynonyms()
})
</script>

<style lang="scss" scoped>
/* ========================================
   同义词管理 - ChatGPT 风格白色主题
   ======================================== */
.knowledge-synonyms-container {
  max-width: 1400px;
  margin: 0 auto;
  background: var(--bg-primary);
}

.page-title {
  color: var(--text-title);
}

/* ========================================
   提示框
   ======================================== */
.info-alert {
  border-radius: var(--radius-lg) !important;
}

/* ========================================
   表格容器
   ======================================== */
.table-container {
  border-radius: var(--radius-xl);
  overflow: hidden;
  padding: 0;
  
  :deep(.el-table) {
    border-radius: var(--radius-xl);
    
    &::before {
      display: none;
    }
    
    tr {
      &:hover > td {
        background: var(--bg-hover) !important;
      }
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

/* ========================================
   同义词标签
   ======================================== */
.synonym-tag {
  border-radius: var(--radius-full) !important;
}

/* ========================================
   对话框
   ======================================== */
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

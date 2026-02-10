<template>
  <div class="knowledge-business-container page-content-width">
    <KnowledgeNav />
    <div class="flex items-center justify-between mb-6">
      <h1 class="text-2xl font-bold page-title">业务逻辑解释</h1>
      <el-button type="primary" :icon="Plus" @click="handleCreate">
        新建业务逻辑
      </el-button>
    </div>

    <el-alert
      title="功能说明"
      type="info"
      :closable="false"
      class="mb-4 info-alert"
    >
      <p>业务逻辑解释功能用于定义复杂的业务规则和计算逻辑，帮助系统更好地理解业务场景。</p>
      <p class="mt-2">例如：定义"总资产 = 现金 + 股票市值 + 债券市值"等业务规则。</p>
    </el-alert>

    <div class="table-container soft-card">
      <el-table :data="businessRules" v-loading="loading" stripe>
        <el-table-column prop="name" label="规则名称" width="200" />
        <el-table-column prop="description" label="描述" min-width="300" show-overflow-tooltip />
        <el-table-column prop="logic" label="业务逻辑" min-width="400">
          <template #default="{ row }">
            <pre class="logic-preview">{{ row.logic }}</pre>
          </template>
        </el-table-column>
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
      :title="editingRule ? '编辑业务逻辑' : '新建业务逻辑'"
      width="700px"
    >
      <el-form :model="formData" label-width="100px">
        <el-form-item label="规则名称" required>
          <el-input v-model="formData.name" placeholder="请输入规则名称" />
        </el-form-item>
        <el-form-item label="描述" required>
          <el-input
            v-model="formData.description"
            type="textarea"
            :rows="2"
            placeholder="请输入规则描述"
          />
        </el-form-item>
        <el-form-item label="业务逻辑" required>
          <el-input
            v-model="formData.logic"
            type="textarea"
            :rows="6"
            placeholder="请输入业务逻辑说明，例如：总资产 = 现金 + 股票市值 + 债券市值"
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
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import KnowledgeNav from '@/components/KnowledgeNav.vue'
import { Plus, Edit, Delete } from '@element-plus/icons-vue'

interface BusinessRule {
  id: number
  name: string
  description: string
  logic: string
}

const businessRules = ref<BusinessRule[]>([])
const loading = ref(false)
const dialogVisible = ref(false)
const submitting = ref(false)
const editingRule = ref<BusinessRule | null>(null)

const formData = ref({
  name: '',
  description: '',
  logic: '',
})

const loadBusinessRules = async () => {
  loading.value = true
  try {
    businessRules.value = []
  } catch (error: any) {
    ElMessage.error(error.message || '加载业务规则列表失败')
  } finally {
    loading.value = false
  }
}

const handleCreate = () => {
  editingRule.value = null
  formData.value = {
    name: '',
    description: '',
    logic: '',
  }
  dialogVisible.value = true
}

const handleEdit = (row: BusinessRule) => {
  editingRule.value = row
  formData.value = {
    name: row.name,
    description: row.description,
    logic: row.logic,
  }
  dialogVisible.value = true
}

const handleSubmit = async () => {
  if (!formData.value.name || !formData.value.description || !formData.value.logic) {
    ElMessage.warning('请填写必填项')
    return
  }

  submitting.value = true
  try {
    ElMessage.success(editingRule.value ? '更新成功' : '创建成功')
    dialogVisible.value = false
    loadBusinessRules()
  } catch (error: any) {
    ElMessage.error(error.message || '操作失败')
  } finally {
    submitting.value = false
  }
}

const handleDelete = async (id: number) => {
  try {
    await ElMessageBox.confirm('确定要删除这个业务规则吗？', '提示', {
      type: 'warning',
    })
    ElMessage.success('删除成功')
    loadBusinessRules()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '删除失败')
    }
  }
}

onMounted(() => {
  loadBusinessRules()
})
</script>

<style lang="scss" scoped>
/* ========================================
   业务逻辑 - ChatGPT 风格白色主题
   ======================================== */
.knowledge-business-container {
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
   逻辑预览
   ======================================== */
.logic-preview {
  font-family: 'Fira Code', 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 12px;
  background: var(--bg-tertiary);
  color: var(--accent-green);
  padding: 10px 14px;
  border-radius: var(--radius-md);
  margin: 0;
  white-space: pre-wrap;
  word-break: break-all;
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

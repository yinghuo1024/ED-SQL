<template>
  <div class="knowledge-terms-container page-content-width">
    <div class="flex items-center justify-between mb-6">
      <h1 class="text-2xl font-semibold text-gray-800">常用查询解析</h1>
      <el-button type="primary" :icon="Plus" @click="handleCreate">
        新建知识
      </el-button>
    </div>

    <!-- 筛选栏 -->
    <div class="mb-4 flex gap-4">
      <el-select
        v-model="filterDatabase"
        placeholder="选择数据库"
        clearable
        style="width: 200px"
        @change="loadExamples"
      >
        <el-option
          v-for="db in availableDatabases"
          :key="db.name"
          :label="db.label"
          :value="db.name"
        />
      </el-select>
    </div>

    <!-- 示例列表 -->
    <el-table :data="examples" v-loading="loading" stripe>
      <el-table-column prop="database_name" label="数据库" width="200" />
      <el-table-column prop="query" label="查询语句" min-width="200" show-overflow-tooltip />
      <el-table-column prop="sql" label="SQL语句" min-width="300">
        <template #default="{ row }">
          <pre class="sql-preview">{{ row.sql }}</pre>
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

    <!-- 创建/编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingExample ? '编辑知识' : '新建知识'"
      width="700px"
    >
      <el-form :model="formData" label-width="100px">
        <el-form-item label="数据库" required>
          <el-select v-model="formData.database_name" placeholder="请选择数据库">
            <el-option
              v-for="db in availableDatabases"
              :key="db.name"
              :label="db.label"
              :value="db.name"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="查询语句" required>
          <el-input
            v-model="formData.query"
            type="textarea"
            :rows="2"
            placeholder="请输入自然语言查询"
          />
        </el-form-item>
        <el-form-item label="SQL语句" required>
          <el-input
            v-model="formData.sql"
            type="textarea"
            :rows="4"
            placeholder="请输入对应的SQL语句"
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
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Edit, Delete } from '@element-plus/icons-vue'
import { useChatStore } from '@/stores/chat'
import {
  getExamples,
  createExample,
  updateExample,
  deleteExample,
  type Example,
  type ExampleCreate,
} from '@/api/knowledge'

const chatStore = useChatStore()
const availableDatabases = chatStore.availableDatabases

const examples = ref<Example[]>([])
const loading = ref(false)
const dialogVisible = ref(false)
const submitting = ref(false)
const editingExample = ref<Example | null>(null)
const filterDatabase = ref<string>('')

const formData = ref<ExampleCreate>({
  database_name: '',
  query: '',
  sql: '',
  description: '',
})

// 加载示例列表
const loadExamples = async () => {
  loading.value = true
  try {
    examples.value = await getExamples({
      database_name: filterDatabase.value || undefined,
    })
  } catch (error: any) {
    ElMessage.error(error.message || '加载示例列表失败')
  } finally {
    loading.value = false
  }
}

// 创建示例
const handleCreate = () => {
  editingExample.value = null
  formData.value = {
    database_name: '',
    query: '',
    sql: '',
    description: '',
  }
  dialogVisible.value = true
}

// 编辑示例
const handleEdit = (row: Example) => {
  editingExample.value = row
  formData.value = {
    database_name: row.database_name,
    query: row.query,
    sql: row.sql,
    description: row.description || '',
  }
  dialogVisible.value = true
}

// 提交表单
const handleSubmit = async () => {
  if (!formData.value.database_name || !formData.value.query || !formData.value.sql) {
    ElMessage.warning('请填写必填项')
    return
  }

  submitting.value = true
  try {
    if (editingExample.value) {
      await updateExample(editingExample.value.id, formData.value)
      ElMessage.success('更新成功')
    } else {
      await createExample(formData.value)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    loadExamples()
  } catch (error: any) {
    ElMessage.error(error.message || '操作失败')
  } finally {
    submitting.value = false
  }
}

// 删除示例
const handleDelete = async (id: number) => {
  try {
    await ElMessageBox.confirm('确定要删除这个知识吗？', '提示', {
      type: 'warning',
    })
    await deleteExample(id)
    ElMessage.success('删除成功')
    loadExamples()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '删除失败')
    }
  }
}

onMounted(() => {
  loadExamples()
})
</script>

<style scoped>
.knowledge-terms-container {
  max-width: 1400px;
  margin: 0 auto;
}

.sql-preview {
  font-family: 'Courier New', monospace;
  font-size: 12px;
  background: #f5f5f5;
  padding: 4px 8px;
  border-radius: 4px;
  margin: 0;
  white-space: pre-wrap;
  word-break: break-all;
}
</style>

<template>
  <div class="datasource-container page-content-width">
    <!-- 面包屑 + 工具栏 -->
    <div class="toolbar mb-4">
      <div class="flex items-center justify-between flex-wrap gap-2">
        <div class="flex items-center gap-2 flex-1 min-w-0">
          <span class="text-lg font-semibold text-gray-800">数据源管理</span>
          <el-divider direction="vertical" />
          <el-breadcrumb separator="/">
            <el-breadcrumb-item v-if="currentLevel === 'datasource'">数据源</el-breadcrumb-item>
            <template v-else>
              <el-breadcrumb-item>
                <a href="javascript:;" @click="goBackTo('datasource')">数据源</a>
              </el-breadcrumb-item>
              <el-breadcrumb-item v-if="currentLevel === 'table'">{{ currentDataSource?.name }}</el-breadcrumb-item>
              <template v-else-if="currentLevel === 'column'">
                <el-breadcrumb-item>
                  <a href="javascript:;" @click="goBackTo('table')">{{ currentDataSource?.name }}</a>
                </el-breadcrumb-item>
                <el-breadcrumb-item>{{ currentTable?.name_cn || currentTable?.name }}</el-breadcrumb-item>
              </template>
              <template v-else-if="currentLevel === 'value'">
                <el-breadcrumb-item>
                  <a href="javascript:;" @click="goBackTo('table')">{{ currentDataSource?.name }}</a>
                </el-breadcrumb-item>
                <el-breadcrumb-item>
                  <a href="javascript:;" @click="goBackTo('column')">{{ currentTable?.name_cn || currentTable?.name }}</a>
                </el-breadcrumb-item>
                <el-breadcrumb-item>{{ currentColumn?.name_cn || currentColumn?.name }}</el-breadcrumb-item>
              </template>
            </template>
          </el-breadcrumb>
        </div>
        <div class="flex items-center gap-2 flex-shrink-0">
          <template v-if="currentLevel === 'datasource'">
            <el-button :icon="Refresh" @click="loadDataSources" :loading="loading">刷新</el-button>
            <el-button :icon="Download" @click="handleDownloadTemplate">下载模板</el-button>
            <el-button :icon="Upload" :loading="excelUploading" @click="triggerExcelUpload">
              Excel 导入
            </el-button>
            <input
              ref="excelFileInputRef"
              type="file"
              accept=".xlsx,.xls"
              class="hidden"
              @change="onExcelFileChange"
            />
            <el-button type="primary" :icon="Plus" @click="handleCreate">新建数据源</el-button>
          </template>
          <template v-else>
            <el-button :icon="ArrowLeft" @click="goBack">{{ backButtonText }}</el-button>
            <template v-if="currentLevel === 'table'">
              <el-button type="primary" :icon="Plus" @click="handleCreateTable">新建表</el-button>
            </template>
            <template v-else-if="currentLevel === 'column'">
              <el-button type="primary" :icon="Plus" @click="handleCreateColumnFromTab">新建列</el-button>
            </template>
            <template v-else-if="currentLevel === 'value'">
              <el-button type="primary" :icon="Plus" @click="handleCreateSampleFromTab">新建样本值</el-button>
            </template>
          </template>
        </div>
      </div>
    </div>

    <!-- 层级内容区 -->
    <div class="main-content">
      <!-- 第一层：数据源列表（默认） -->
      <div v-if="currentLevel === 'datasource'" class="content-panel">
        <div class="data-source-list full-width" v-loading="loading">
          <div v-if="dataSources.length === 0" class="empty-state">
            <el-empty description="暂无数据源" />
          </div>
          <div
            v-for="ds in dataSources"
            :key="ds.id"
            class="data-source-card clickable"
            @click="enterTableList(ds)"
          >
            <div class="card-header">
              <div class="flex items-center gap-2">
                <el-tag :type="ds.type === 'mysql' ? 'success' : 'info'" size="small">
                  {{ ds.type.toUpperCase() }}
                </el-tag>
                <span class="font-semibold">{{ ds.name }}</span>
              </div>
              <div class="card-actions" @click.stop>
                <el-dropdown @command="(cmd) => handleDataSourceAction(cmd, ds)" trigger="click">
                  <el-button link :icon="MoreFilled" size="small" />
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item :command="'test'" :icon="Connection">测试连接</el-dropdown-item>
                      <el-dropdown-item :command="'edit'" :icon="Edit">编辑</el-dropdown-item>
                      <el-dropdown-item :command="'delete'" :icon="Delete" divided>删除</el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </div>
            <div class="card-body">
              <div v-if="ds.type !== 'sqlite'" class="info-item">
                <span class="label">主机:</span>
                <span class="value">{{ ds.host }}:{{ ds.port }}</span>
              </div>
              <div class="info-item">
                <span class="label">数据库:</span>
                <span class="value">{{ ds.database_name }}</span>
              </div>
              <div class="info-item">
                <span class="label">状态:</span>
                <el-tag
                  :type="ds.status === 'active' ? 'success' : 'danger'"
                  size="small"
                  effect="plain"
                >
                  {{ ds.status === 'active' ? '启用' : '禁用' }}
                </el-tag>
                <el-tag
                  :type="
                    ds.test_status === 'success'
                      ? 'success'
                      : ds.test_status === 'failed'
                      ? 'danger'
                      : 'info'
                  "
                  size="small"
                  effect="plain"
                  class="ml-2"
                >
                  {{
                    ds.test_status === 'success'
                      ? '连接成功'
                      : ds.test_status === 'failed'
                      ? '连接失败'
                      : '未测试'
                  }}
                </el-tag>
              </div>
              <div v-if="ds.description" class="info-item">
                <span class="label">描述:</span>
                <span class="value text-gray-600">{{ ds.description }}</span>
              </div>
            </div>
            <div class="card-footer" @click.stop>
              <el-button
                size="small"
                :icon="Refresh"
                :loading="syncingIds.has(ds.id)"
                class="footer-btn footer-btn-sync"
                @click="handleSync(ds)"
              >
                同步
              </el-button>
              <el-button
                size="small"
                :icon="Rank"
                :loading="vectorizingIds.has(ds.id)"
                class="footer-btn footer-btn-vectorize"
                @click="handleVectorize(ds)"
              >
                向量化
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <!-- 第二层：表列表 -->
      <div v-else-if="currentLevel === 'table'" class="content-panel">
        <div class="tab-content" v-loading="tablesLoading">
          <div v-if="tablesForTab.length === 0" class="empty-state">
            <el-empty description="暂无表，可点击新建表" />
          </div>
          <el-table
            v-else
            :data="tablesForTab"
            stripe
            highlight-current-row
            style="width: 100%"
            @row-click="enterColumnList"
          >
            <el-table-column prop="name" label="表名" width="200" />
            <el-table-column prop="name_cn" label="中文名" width="150" />
            <el-table-column prop="table_schema" label="Schema" width="120" />
            <el-table-column prop="comment" label="注释" show-overflow-tooltip />
            <el-table-column prop="row_count" label="行数" width="100">
              <template #default="{ row }">
                <span v-if="row.row_count">{{ row.row_count.toLocaleString() }}</span>
                <span v-else class="text-gray-400">-</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="180" fixed="right">
              <template #default="{ row }">
                <el-button size="small" :icon="Edit" @click.stop="handleEditTable(row)">编辑</el-button>
                <el-button
                  size="small"
                  type="danger"
                  :icon="Delete"
                  @click.stop="handleDeleteTable(row.id)"
                >
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>

      <!-- 第三层：列列表 -->
      <div v-else-if="currentLevel === 'column'" class="content-panel">
        <div class="tab-content" v-loading="columnsLoading">
          <div v-if="columnsForTab.length === 0" class="empty-state">
            <el-empty description="暂无列，可点击新建列" />
          </div>
          <el-table
            v-else
            :data="columnsForTab"
            stripe
            highlight-current-row
            style="width: 100%"
            @row-click="(row) => enterValueList(row)"
          >
            <el-table-column prop="name" label="列名" width="150" />
            <el-table-column prop="name_cn" label="中文名" width="120" />
            <el-table-column prop="data_type" label="数据类型" width="120" />
            <el-table-column prop="is_nullable" label="可空" width="80">
              <template #default="{ row }">
                <el-tag :type="row.is_nullable ? 'info' : 'success'" size="small">
                  {{ row.is_nullable ? '是' : '否' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="is_primary_key" label="主键" width="80">
              <template #default="{ row }">
                <el-tag v-if="row.is_primary_key" type="warning" size="small">是</el-tag>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column prop="is_foreign_key" label="外键" width="80">
              <template #default="{ row }">
                <el-tag v-if="row.is_foreign_key" type="info" size="small">是</el-tag>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column prop="comment" label="注释" show-overflow-tooltip />
            <el-table-column label="操作" width="280" fixed="right">
              <template #default="{ row }">
                <el-button
                  size="small"
                  type="primary"
                  :icon="Setting"
                  @click.stop="enterValueList(row)"
                >
                  样本值
                </el-button>
                <el-button size="small" :icon="Edit" @click.stop="handleEditColumn(row)">编辑</el-button>
                <el-button
                  size="small"
                  type="danger"
                  :icon="Delete"
                  @click.stop="handleDeleteColumn(row.id)"
                >
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>

      <!-- 第四层：值列表（样本值） -->
      <div v-else-if="currentLevel === 'value'" class="content-panel">
        <div class="tab-content" v-loading="samplesLoading">
          <div v-if="samples.length === 0" class="empty-state">
            <el-empty description="暂无样本值">
              <el-button type="primary" :icon="Plus" @click="handleCreateSampleFromTab">新建样本值</el-button>
            </el-empty>
          </div>
          <el-table v-else :data="samples" stripe style="width: 100%">
            <el-table-column prop="sample_type" label="类型" width="120">
              <template #default="{ row }">
                <el-tag
                  :type="
                    row.sample_type === 'enum'
                      ? 'success'
                      : row.sample_type === 'random'
                      ? 'info'
                      : 'warning'
                  "
                >
                  {{
                    row.sample_type === 'enum'
                      ? '枚举样本'
                      : row.sample_type === 'random'
                      ? '随机样本'
                      : row.sample_type
                  }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="样本数据" min-width="200">
              <template #default="{ row }">
                <div class="sample-data-cell">
                  <span class="sample-data-preview" :title="row.sample_data_display">
                    {{ truncateSampleData(row.sample_data_display, 60) }}
                  </span>
                  <el-link type="primary" :underline="false" @click="handleViewSampleData(row)">
                    查看
                  </el-link>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="180" fixed="right">
              <template #default="{ row }">
                <el-button size="small" :icon="Edit" @click="handleEditSample(row)">编辑</el-button>
                <el-button
                  size="small"
                  type="danger"
                  :icon="Delete"
                  @click="handleDeleteSample(row.id)"
                >
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </div>

    <!-- 创建/编辑数据源对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingDataSource ? '编辑数据源' : '新建数据源'"
      width="600px"
      :close-on-click-modal="false"
    >
      <el-form :model="formData" label-width="100px" :rules="formRules" ref="formRef">
        <el-form-item label="名称" prop="name">
          <el-input v-model="formData.name" placeholder="请输入数据源名称" />
        </el-form-item>
        <el-form-item label="类型" prop="type">
          <el-select v-model="formData.type" placeholder="请选择数据库类型" style="width: 100%">
            <el-option label="MySQL" value="mysql" />
            <el-option label="PostgreSQL" value="postgresql" />
            <el-option label="SQLite" value="sqlite" />
          </el-select>
        </el-form-item>
        <template v-if="formData.type !== 'sqlite'">
          <el-form-item label="主机" prop="host">
            <el-input v-model="formData.host" placeholder="请输入主机地址" />
          </el-form-item>
          <el-form-item label="端口" prop="port">
            <el-input-number v-model="formData.port" :min="1" :max="65535" style="width: 100%" />
          </el-form-item>
          <el-form-item label="用户名" prop="username">
            <el-input v-model="formData.username" placeholder="请输入用户名" />
          </el-form-item>
          <el-form-item label="密码" prop="password" :rules="editingDataSource ? [] : [{ required: true, message: '请输入密码', trigger: 'blur' }]">
            <el-input
              v-model="formData.password"
              type="password"
              placeholder="请输入密码"
              show-password
            />
          </el-form-item>
        </template>
        <el-form-item label="数据库" prop="database_name">
          <el-input
            v-model="formData.database_name"
            :placeholder="formData.type === 'sqlite' ? '请输入数据库名（如 california_schools）' : '请输入数据库名称'"
          />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-select v-model="formData.status" placeholder="请选择状态" style="width: 100%">
            <el-option label="启用" value="active" />
            <el-option label="禁用" value="inactive" />
          </el-select>
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="formData.description"
            type="textarea"
            :rows="3"
            placeholder="请输入描述信息"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 表创建/编辑对话框 -->
    <el-dialog
      v-model="tableDialogVisible"
      :title="editingTable ? '编辑表' : '新建表'"
      width="600px"
    >
      <el-form :model="tableFormData" label-width="100px" ref="tableFormRef">
        <el-form-item label="表名" required>
          <el-input v-model="tableFormData.name" placeholder="请输入表名" />
        </el-form-item>
        <el-form-item label="中文名">
          <el-input v-model="tableFormData.name_cn" placeholder="请输入表中文名" />
        </el-form-item>
        <el-form-item label="Schema">
          <el-input v-model="tableFormData.table_schema" placeholder="请输入Schema" />
        </el-form-item>
        <el-form-item label="注释">
          <el-input
            v-model="tableFormData.comment"
            type="textarea"
            :rows="3"
            placeholder="请输入表注释"
          />
        </el-form-item>
        <el-form-item label="行数">
          <el-input-number v-model="tableFormData.row_count" :min="0" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="tableDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmitTable" :loading="tableSubmitting">
          确定
        </el-button>
      </template>
    </el-dialog>

    <!-- 列创建/编辑对话框 -->
    <el-dialog
      v-model="columnDialogVisible"
      :title="editingColumn ? '编辑列' : '新建列'"
      width="600px"
    >
      <el-form :model="columnFormData" label-width="100px" ref="columnFormRef">
        <el-form-item label="列名" required>
          <el-input v-model="columnFormData.name" placeholder="请输入列名" />
        </el-form-item>
        <el-form-item label="中文名">
          <el-input v-model="columnFormData.name_cn" placeholder="请输入列中文名" />
        </el-form-item>
        <el-form-item label="数据类型" required>
          <el-input v-model="columnFormData.data_type" placeholder="请输入数据类型" />
        </el-form-item>
        <el-form-item label="可空">
          <el-switch v-model="columnFormData.is_nullable" />
        </el-form-item>
        <el-form-item label="主键">
          <el-switch v-model="columnFormData.is_primary_key" />
        </el-form-item>
        <el-form-item label="外键">
          <el-switch v-model="columnFormData.is_foreign_key" />
        </el-form-item>
        <el-form-item label="默认值">
          <el-input v-model="columnFormData.default_value" placeholder="请输入默认值" />
        </el-form-item>
        <el-form-item label="注释">
          <el-input
            v-model="columnFormData.comment"
            type="textarea"
            :rows="3"
            placeholder="请输入列注释"
          />
        </el-form-item>
        <el-form-item label="位置">
          <el-input-number v-model="columnFormData.position" :min="0" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="columnDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmitColumn" :loading="columnSubmitting">
          确定
        </el-button>
      </template>
    </el-dialog>

    <!-- 样本数据查看抽屉 -->
    <el-drawer
      v-model="sampleDataDrawerVisible"
      title="样本数据"
      size="400px"
      direction="rtl"
    >
      <pre class="sample-data-drawer-content">{{ viewingSampleData }}</pre>
    </el-drawer>

    <!-- 样本值创建/编辑对话框 -->
    <el-dialog
      v-model="sampleFormDialogVisible"
      :title="editingSample ? '编辑样本值' : '新建样本值'"
      width="700px"
    >
      <el-form :model="sampleFormData" label-width="120px" ref="sampleFormRef">
        <el-form-item label="样本类型" required>
          <el-select v-model="sampleFormData.sample_type" placeholder="请选择样本类型" style="width: 100%">
            <el-option label="枚举样本" value="enum" />
            <el-option label="随机样本" value="random" />
          </el-select>
        </el-form-item>
        <el-form-item label="样本数据" required>
          <template #label>
            <span>样本数据</span>
            <el-tooltip content="枚举样本：每行一个值，将自动转为 JSON 数组；随机样本：填写 JSON 字符串" placement="top">
              <el-icon class="ml-1"><InfoFilled /></el-icon>
            </el-tooltip>
          </template>
          <el-input
            v-model="sampleFormData.sample_data_text"
            type="textarea"
            :rows="8"
            :placeholder="sampleFormData.sample_type === 'enum'
              ? '每行输入一个枚举值，将自动转为 JSON 数组，例如：\n男\n女\n未知'
              : '请输入 JSON 格式的样本数据'"
          />
          <div v-if="sampleFormJsonError" class="sample-form-error">{{ sampleFormJsonError }}</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="sampleFormDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmitSample" :loading="sampleSubmitting">
          确定
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Plus,
  Edit,
  Delete,
  Connection,
  Setting,
  Refresh,
  MoreFilled,
  ArrowLeft,
  Rank,
  InfoFilled,
  Download,
  Upload,
} from '@element-plus/icons-vue'
import {
  getDataSources,
  createDataSource,
  updateDataSource,
  deleteDataSource,
  testDataSource,
  type DataSource,
  type DataSourceCreate,
} from '@/api/datasource'
import {
  getTables,
  createTable,
  updateTable,
  deleteTable,
  getColumns,
  createColumn,
  updateColumn,
  deleteColumn,
  getSamples,
  createSample,
  updateSample,
  deleteSample,
  syncDataSource,
  vectorizeDataSource,
  downloadSchemaTemplate,
  vectorizeFromExcel,
  type Table,
  type TableCreate,
  type Column,
  type ColumnCreate,
  type Sample,
  type SampleCreate,
  type SampleUpdate,
} from '@/api/schema'

// ==================== 数据源管理 ====================
const dataSources = ref<DataSource[]>([])
const loading = ref(false)
const selectedDataSource = ref<DataSource | null>(null)
const testingIds = ref(new Set<number>())
const syncingIds = ref(new Set<number>())
const vectorizingIds = ref(new Set<number>())
const excelUploading = ref(false)
const excelFileInputRef = ref<HTMLInputElement | null>(null)

// 表单相关
const dialogVisible = ref(false)
const submitting = ref(false)
const editingDataSource = ref<DataSource | null>(null)
const formRef = ref()
const formData = ref<DataSourceCreate & { status?: string }>({
  name: '',
  type: 'mysql',
  host: '',
  port: 3306,
  database_name: '',
  username: '',
  password: '',
  status: 'active',
  description: '',
})

// SQLite 不需要 host/port/username/password，用 computed 按类型动态校验
const formRules = computed(() => {
  const base: Record<string, Array<{ required?: boolean; message: string; trigger: string }>> = {
    name: [{ required: true, message: '请输入数据源名称', trigger: 'blur' }],
    type: [{ required: true, message: '请选择数据库类型', trigger: 'change' }],
    database_name: [
      {
        required: true,
        message: formData.value.type === 'sqlite' ? '请输入数据库名' : '请输入数据库名称',
        trigger: 'blur',
      },
    ],
  }
  if (formData.value.type !== 'sqlite') {
    base.host = [{ required: true, message: '请输入主机地址', trigger: 'blur' }]
    base.port = [{ required: true, message: '请输入端口', trigger: 'blur' }]
    base.username = [{ required: true, message: '请输入用户名', trigger: 'blur' }]
  }
  return base
})

// 加载数据源列表
const loadDataSources = async () => {
  loading.value = true
  try {
    dataSources.value = await getDataSources()
  } catch (error: any) {
    ElMessage.error(error.message || '加载数据源列表失败')
  } finally {
    loading.value = false
  }
}

// 进入表列表（点击数据源卡片）
const enterTableList = async (ds: DataSource) => {
  currentDataSource.value = ds
  currentDataSourceForTable.value = ds
  currentTable.value = null
  currentColumn.value = null
  currentLevel.value = 'table'
  await loadTablesForTableTab(ds.id)
}

// 进入列列表（点击表行）
const enterColumnList = (row: Table) => {
  currentTable.value = row
  tableForColumn.value = row
  currentColumn.value = null
  currentLevel.value = 'column'
  selectedTable.value = row
  loadColumnsForColumnTab(row.id)
}

// 进入值列表（点击列行或「样本值」）
const enterValueList = async (row: Column) => {
  currentColumn.value = row
  columnForValue.value = row
  currentLevel.value = 'value'
  selectedColumn.value = row
  await loadSamples(row.id)
}

// 返回上一级
const goBack = () => {
  if (currentLevel.value === 'value') {
    currentLevel.value = 'column'
    currentColumn.value = null
    samples.value = []
  } else if (currentLevel.value === 'column') {
    currentLevel.value = 'table'
    currentTable.value = null
    columnsForTab.value = []
  } else if (currentLevel.value === 'table') {
    currentLevel.value = 'datasource'
    currentDataSource.value = null
    tablesForTab.value = []
  }
}

// 面包屑点击：跳转到指定层级
const goBackTo = (level: 'datasource' | 'table' | 'column') => {
  if (level === 'datasource') {
    currentLevel.value = 'datasource'
    currentDataSource.value = null
    currentTable.value = null
    currentColumn.value = null
    tablesForTab.value = []
    columnsForTab.value = []
    samples.value = []
  } else if (level === 'table') {
    currentLevel.value = 'table'
    currentTable.value = null
    currentColumn.value = null
    columnsForTab.value = []
    samples.value = []
    if (currentDataSource.value) loadTablesForTableTab(currentDataSource.value.id)
  } else if (level === 'column') {
    currentLevel.value = 'column'
    currentColumn.value = null
    samples.value = []
    if (currentTable.value) loadColumnsForColumnTab(currentTable.value.id)
  }
}

// 数据源操作
const handleDataSourceAction = async (command: string, ds: DataSource) => {
  switch (command) {
    case 'test':
      await handleTest(ds.id)
      break
    case 'edit':
      handleEdit(ds)
      break
    case 'delete':
      await handleDelete(ds.id)
      break
  }
}

// 同步：数据库模式信息同步并存储、向量化
const handleSync = async (ds: DataSource) => {
  syncingIds.value = new Set([...syncingIds.value, ds.id])
  try {
    await syncDataSource(ds.id)
    ElMessage.success('数据库模式同步成功')
    await loadDataSources()
  } catch (error: any) {
    ElMessage.error(error.message || '同步失败')
  } finally {
    const next = new Set(syncingIds.value)
    next.delete(ds.id)
    syncingIds.value = next
  }
}

// 向量化：对已同步的模式进行稠密/稀疏向量化
const handleVectorize = async (ds: DataSource) => {
  vectorizingIds.value = new Set([...vectorizingIds.value, ds.id])
  try {
    await vectorizeDataSource(ds.id)
    ElMessage.success('数据源向量化成功')
  } catch (error: any) {
    ElMessage.error(error.message || '向量化失败')
  } finally {
    const next = new Set(vectorizingIds.value)
    next.delete(ds.id)
    vectorizingIds.value = next
  }
}

// 下载表结构 Excel 模板
const handleDownloadTemplate = async () => {
  try {
    const blob = await downloadSchemaTemplate()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = '数据表结构模板.xlsx'
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('模板下载成功')
  } catch (error: any) {
    ElMessage.error(error.message || '下载模板失败')
  }
}

// 触发 Excel 文件选择
const triggerExcelUpload = () => {
  excelFileInputRef.value?.click()
}

// Excel 文件选择后上传并向量化
const onExcelFileChange = async (e: Event) => {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  excelUploading.value = true
  try {
    await vectorizeFromExcel(file)
    ElMessage.success('Excel 导入并向量化成功')
  } catch (error: any) {
    ElMessage.error(error.message || 'Excel 导入失败')
  } finally {
    excelUploading.value = false
    input.value = ''
  }
}

// 创建数据源
const handleCreate = () => {
  editingDataSource.value = null
  formData.value = {
    name: '',
    type: 'mysql',
    host: '',
    port: 3306,
    database_name: '',
    username: '',
    password: '',
    status: 'active',
    description: '',
  }
  dialogVisible.value = true
}

// 编辑数据源
const handleEdit = (row: DataSource) => {
  editingDataSource.value = row
  formData.value = {
    name: row.name,
    type: row.type,
    host: row.host,
    port: row.port,
    database_name: row.database_name,
    username: row.username,
    password: '', // 不显示密码
    status: row.status || 'active',
    description: row.description || '',
  }
  dialogVisible.value = true
}

// 提交表单
const handleSubmit = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid: boolean) => {
    if (!valid) return

    submitting.value = true
    try {
      if (editingDataSource.value) {
        await updateDataSource(editingDataSource.value.id, formData.value)
        ElMessage.success('更新成功')
      } else {
        await createDataSource(formData.value)
        ElMessage.success('创建成功')
      }
      dialogVisible.value = false
      loadDataSources()
    } catch (error: any) {
      ElMessage.error(error.message || '操作失败')
    } finally {
      submitting.value = false
    }
  })
}

// 删除数据源
const handleDelete = async (id: number) => {
  try {
    await ElMessageBox.confirm('确定要删除这个数据源吗？', '提示', {
      type: 'warning',
    })
    await deleteDataSource(id)
    ElMessage.success('删除成功')
    if (currentDataSource.value?.id === id) {
      goBackTo('datasource')
    }
    loadDataSources()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '删除失败')
    }
  }
}

// 测试连接
const handleTest = async (id: number) => {
  testingIds.value.add(id)
  try {
    const result = await testDataSource(id)
    if (result.success) {
      ElMessage.success('连接测试成功')
    } else {
      ElMessage.error(result.message || '连接测试失败')
    }
    loadDataSources()
  } catch (error: any) {
    ElMessage.error(error.message || '测试失败')
  } finally {
    testingIds.value.delete(id)
  }
}

// ==================== 层级钻取：数据源 → 表 → 列 → 值 ====================
const currentLevel = ref<'datasource' | 'table' | 'column' | 'value'>('datasource')
const currentDataSource = ref<DataSource | null>(null)
const currentTable = ref<Table | null>(null)
const currentColumn = ref<Column | null>(null)

const tablesForTab = ref<Table[]>([])
const tablesLoading = ref(false)
const currentDataSourceForTable = ref<DataSource | null>(null)

const tablesForColumnTab = ref<Table[]>([])
const tableForColumn = ref<Table | null>(null)
const columnsForTab = ref<Column[]>([])
const columnsLoading = ref(false)

const tablesForValueTab = ref<Table[]>([])
const tableForValue = ref<Table | null>(null)
const columnsForValueTab = ref<Column[]>([])
const columnForValue = ref<Column | null>(null)

// 对话框与表单共用
const selectedTable = ref<Table | null>(null)
const selectedColumn = ref<Column | null>(null)

const backButtonText = computed(() => {
  if (currentLevel.value === 'table') return '返回数据源'
  if (currentLevel.value === 'column') return '返回表列表'
  if (currentLevel.value === 'value') return '返回列列表'
  return '返回'
})

// 表对话框
const tableDialogVisible = ref(false)
const editingTable = ref<Table | null>(null)
const tableSubmitting = ref(false)
const tableFormRef = ref()
const tableFormData = ref<TableCreate>({
  data_source_id: 0,
  name: '',
  name_cn: '',
  table_schema: '',
  comment: '',
  row_count: 0,
})

// 列对话框
const columnDialogVisible = ref(false)
const editingColumn = ref<Column | null>(null)
const columnSubmitting = ref(false)
const columnFormRef = ref()
const columnFormData = ref<ColumnCreate>({
  table_id: 0,
  name: '',
  name_cn: '',
  data_type: '',
  is_nullable: true,
  is_primary_key: false,
  is_foreign_key: false,
  default_value: '',
  comment: '',
  position: 0,
})

// 样本值相关
type SampleRow = Sample & { sample_data_display: string }
const sampleDataDrawerVisible = ref(false)
const viewingSampleData = ref('')
const sampleFormJsonError = ref('')
const samples = ref<SampleRow[]>([])
const samplesLoading = ref(false)
const sampleFormDialogVisible = ref(false)
const editingSample = ref<SampleRow | null>(null)
const sampleSubmitting = ref(false)
const sampleFormRef = ref()
const sampleFormData = ref<{
  sample_type: 'enum' | 'random'
  sample_data_text: string
}>({
  sample_type: 'enum',
  sample_data_text: '',
})

// 表 Tab：选择数据源后加载表列表
const loadTablesForTableTab = async (dataSourceId: number) => {
  tablesLoading.value = true
  try {
    const response = await getTables({ data_source_id: dataSourceId })
    tablesForTab.value = response.items
  } catch (error: any) {
    ElMessage.error(error.message || '加载表列表失败')
    tablesForTab.value = []
  } finally {
    tablesLoading.value = false
  }
}

const onDataSourceForTableChange = (ds: DataSource | null) => {
  if (!ds) {
    tablesForTab.value = []
    currentDataSourceForTable.value = null
    return
  }
  currentDataSourceForTable.value = ds
  currentDataSource.value = ds
  loadTablesForTableTab(ds.id)
}

// 列 Tab：选择数据源/表后加载
const loadTablesForColumnTab = async (dataSourceId: number) => {
  try {
    const response = await getTables({ data_source_id: dataSourceId })
    tablesForColumnTab.value = response.items
    tableForColumn.value = null
    columnsForTab.value = []
  } catch (error: any) {
    ElMessage.error(error.message || '加载表列表失败')
    tablesForColumnTab.value = []
  }
}

const loadColumnsForColumnTab = async (tableId: number) => {
  columnsLoading.value = true
  try {
    const response = await getColumns({ table_id: tableId })
    columnsForTab.value = response.items
  } catch (error: any) {
    ElMessage.error(error.message || '加载列列表失败')
    columnsForTab.value = []
  } finally {
    columnsLoading.value = false
  }
}

const onDataSourceForColumnChange = (ds: DataSource | null) => {
  if (!ds) {
    tablesForColumnTab.value = []
    tableForColumn.value = null
    columnsForTab.value = []
    return
  }
  loadTablesForColumnTab(ds.id)
}

const onTableForColumnChange = (t: Table | null) => {
  if (!t) {
    columnsForTab.value = []
    tableForColumn.value = null
    return
  }
  tableForColumn.value = t
  selectedTable.value = t
  loadColumnsForColumnTab(t.id)
}

// 值 Tab：选择数据源/表/列后加载
const loadTablesForValueTab = async (dataSourceId: number) => {
  try {
    const response = await getTables({ data_source_id: dataSourceId })
    tablesForValueTab.value = response.items
    tableForValue.value = null
    columnForValue.value = null
    columnsForValueTab.value = []
    samples.value = []
  } catch (error: any) {
    ElMessage.error(error.message || '加载表列表失败')
    tablesForValueTab.value = []
  }
}

const loadColumnsForValueTab = async (tableId: number) => {
  try {
    const response = await getColumns({ table_id: tableId })
    columnsForValueTab.value = response.items
    columnForValue.value = null
    samples.value = []
  } catch (error: any) {
    ElMessage.error(error.message || '加载列列表失败')
    columnsForValueTab.value = []
  }
}

const onDataSourceForValueChange = (ds: DataSource | null) => {
  if (!ds) {
    tablesForValueTab.value = []
    tableForValue.value = null
    columnForValue.value = null
    columnsForValueTab.value = []
    samples.value = []
    return
  }
  loadTablesForValueTab(ds.id)
}

const onTableForValueChange = (t: Table | null) => {
  if (!t) {
    columnsForValueTab.value = []
    tableForValue.value = null
    columnForValue.value = null
    samples.value = []
    return
  }
  tableForValue.value = t
  loadColumnsForValueTab(t.id)
}

const onColumnForValueChange = async (c: Column | null) => {
  if (!c) {
    samples.value = []
    columnForValue.value = null
    return
  }
  columnForValue.value = c
  selectedColumn.value = c
  await loadSamples(c.id)
}

// 列 Tab 中新建列：用当前选中的表（Tab 选择器）或层级钻取当前表
const handleCreateColumnFromTab = () => {
  const tbl = tableForColumn.value || currentTable.value
  if (!tbl) return
  selectedTable.value = tbl
  handleCreateColumn()
}

// 值 Tab 中新建样本值：用当前选中的列（Tab 选择器）或层级钻取当前列
const handleCreateSampleFromTab = () => {
  const col = columnForValue.value || currentColumn.value
  if (!col) return
  selectedColumn.value = col
  handleCreateSample()
}

// 创建表（表 Tab 使用 currentDataSourceForTable）
const handleCreateTable = () => {
  const ds = currentDataSourceForTable.value || currentDataSource.value
  if (!ds) return
  currentDataSource.value = ds
  editingTable.value = null
  tableFormData.value = {
    data_source_id: ds.id,
    name: '',
    name_cn: '',
    table_schema: '',
    comment: '',
    row_count: 0,
  }
  tableDialogVisible.value = true
}

// 编辑表
const handleEditTable = (row: Table) => {
  editingTable.value = row
  tableFormData.value = {
    data_source_id: row.data_source_id,
    name: row.name,
    name_cn: row.name_cn || '',
    table_schema: row.table_schema || '',
    comment: row.comment || '',
    row_count: row.row_count || 0,
  }
  tableDialogVisible.value = true
}

// 提交表表单
const handleSubmitTable = async () => {
  if (!tableFormData.value.name) {
    ElMessage.warning('请填写表名')
    return
  }

  tableSubmitting.value = true
  try {
    if (editingTable.value) {
      await updateTable(editingTable.value.id, tableFormData.value)
      ElMessage.success('更新成功')
    } else {
      await createTable(tableFormData.value)
      ElMessage.success('创建成功')
    }
    tableDialogVisible.value = false
    const dsId = currentDataSourceForTable.value?.id ?? currentDataSource.value?.id
    if (dsId) {
      await loadTablesForTableTab(dsId)
    }
  } catch (error: any) {
    ElMessage.error(error.message || '操作失败')
  } finally {
    tableSubmitting.value = false
  }
}

// 删除表
const handleDeleteTable = async (id: number) => {
  try {
    await ElMessageBox.confirm('确定要删除这个表吗？', '提示', {
      type: 'warning',
    })
    await deleteTable(id)
    ElMessage.success('删除成功')
    const dsId = currentDataSourceForTable.value?.id ?? currentDataSource.value?.id
    if (dsId) {
      await loadTablesForTableTab(dsId)
    }
    if (tableForColumn.value?.id === id) {
      tableForColumn.value = null
      columnsForTab.value = []
    }
    if (tableForValue.value?.id === id) {
      tableForValue.value = null
      columnForValue.value = null
      columnsForValueTab.value = []
      samples.value = []
    }
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '删除失败')
    }
  }
}

// 创建列
const handleCreateColumn = () => {
  if (!selectedTable.value) {
    ElMessage.warning('请先选择表')
    return
  }
  editingColumn.value = null
  columnFormData.value = {
    table_id: selectedTable.value.id,
    name: '',
    name_cn: '',
    data_type: '',
    is_nullable: true,
    is_primary_key: false,
    is_foreign_key: false,
    default_value: '',
    comment: '',
    position: 0,
  }
  columnDialogVisible.value = true
}

// 编辑列
const handleEditColumn = (row: Column) => {
  editingColumn.value = row
  columnFormData.value = {
    table_id: row.table_id,
    name: row.name,
    name_cn: row.name_cn || '',
    data_type: row.data_type,
    is_nullable: row.is_nullable ?? true,
    is_primary_key: row.is_primary_key ?? false,
    is_foreign_key: row.is_foreign_key ?? false,
    default_value: row.default_value || '',
    comment: row.comment || '',
    position: row.position || 0,
  }
  columnDialogVisible.value = true
}

// 提交列表单
const handleSubmitColumn = async () => {
  if (!columnFormData.value.name || !columnFormData.value.data_type) {
    ElMessage.warning('请填写列名和数据类型')
    return
  }

  columnSubmitting.value = true
  try {
    if (editingColumn.value) {
      await updateColumn(editingColumn.value.id, columnFormData.value)
      ElMessage.success('更新成功')
    } else {
      await createColumn(columnFormData.value)
      ElMessage.success('创建成功')
    }
    columnDialogVisible.value = false
    const tableId = tableForColumn.value?.id ?? selectedTable.value?.id
    if (tableId) {
      await loadColumnsForColumnTab(tableId)
    }
  } catch (error: any) {
    ElMessage.error(error.message || '操作失败')
  } finally {
    columnSubmitting.value = false
  }
}

// 删除列
const handleDeleteColumn = async (id: number) => {
  try {
    await ElMessageBox.confirm('确定要删除这个列吗？', '提示', {
      type: 'warning',
    })
    await deleteColumn(id)
    ElMessage.success('删除成功')
    const tableId = tableForColumn.value?.id ?? selectedTable.value?.id
    if (tableId) {
      await loadColumnsForColumnTab(tableId)
    }
    if (columnForValue.value?.id === id) {
      columnForValue.value = null
      columnsForValueTab.value = columnsForValueTab.value.filter((c) => c.id !== id)
      samples.value = []
    }
    if (selectedColumn.value?.id === id) {
      selectedColumn.value = null
    }
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '删除失败')
    }
  }
}

const formatSampleDataForDisplay = (sampleData: string): string => {
  if (!sampleData) return ''
  const trimmed = sampleData.trim()
  if (!trimmed) return ''
  try {
    return JSON.stringify(JSON.parse(trimmed), null, 2)
  } catch {
    return sampleData
  }
}

// 截断样本数据用于表格预览
const truncateSampleData = (text: string, maxLen: number): string => {
  if (!text) return '-'
  const singleLine = text.replace(/\s+/g, ' ').trim()
  if (singleLine.length <= maxLen) return singleLine
  return singleLine.slice(0, maxLen) + '...'
}

// 加载样本列表
const loadSamples = async (columnId: number) => {
  samplesLoading.value = true
  try {
    const response = await getSamples({ column_id: columnId })
    const items = Array.isArray(response) ? response : (response?.items ?? [])
    samples.value = items.map((sample) => ({
      ...sample,
      sample_data_display: formatSampleDataForDisplay(sample.sample_data),
    }))
  } catch (error: any) {
    samples.value = []
    ElMessage.error(error.message || '加载样本列表失败')
  } finally {
    samplesLoading.value = false
  }
}

// 创建样本值
const handleCreateSample = () => {
  if (!selectedColumn.value) {
    ElMessage.warning('请先选择列')
    return
  }
  editingSample.value = null
  sampleFormData.value = {
    sample_type: 'enum',
    sample_data_text: '',
  }
  sampleFormJsonError.value = ''
  sampleFormDialogVisible.value = true
}

// 编辑样本值（枚举类型将 JSON 数组转回为每行一个值，便于编辑）
const handleEditSample = (row: SampleRow) => {
  editingSample.value = row
  let displayText = formatSampleDataForDisplay(row.sample_data)
  const type = (row.sample_type as string) || 'enum'
  if (type === 'enum') {
    try {
      const parsed = JSON.parse(row.sample_data)
      if (Array.isArray(parsed)) {
        displayText = parsed.join('\n')
      }
    } catch {
      // 非 JSON 则保持原样
    }
  }
  sampleFormData.value = {
    sample_type: type as 'enum' | 'random',
    sample_data_text: displayText,
  }
  sampleFormJsonError.value = ''
  sampleFormDialogVisible.value = true
}

// 查看样本数据（抽屉展示）
const handleViewSampleData = (row: SampleRow) => {
  viewingSampleData.value = formatSampleDataForDisplay(row.sample_data)
  sampleDataDrawerVisible.value = true
}

// 将样本表单输入转为最终 sample_data（枚举：每行转 JSON 数组）
const resolveSampleDataForSubmit = (): string | null => {
  sampleFormJsonError.value = ''
  const text = sampleFormData.value.sample_data_text?.trim()
  if (!text) return null

  if (sampleFormData.value.sample_type === 'enum') {
    // 每行一个值，转为 JSON 数组
    const lines = text.split(/\n/).map((s) => s.trim()).filter(Boolean)
    if (lines.length === 0) return null
    return JSON.stringify(lines)
  }

  // random 或其他：需为合法 JSON
  try {
    JSON.parse(text)
    return text
  } catch {
    sampleFormJsonError.value = '请输入合法的 JSON 格式'
    return null
  }
}

// 提交样本表单
const handleSubmitSample = async () => {
  const sampleData = resolveSampleDataForSubmit()
  if (!sampleData) {
    if (!sampleFormData.value.sample_data_text?.trim()) {
      ElMessage.warning('请填写样本数据')
    }
    return
  }

  if (!selectedColumn.value) {
    ElMessage.warning('请先选择列')
    return
  }

  sampleSubmitting.value = true
  try {
    const createPayload: SampleCreate = {
      column_id: selectedColumn.value.id,
      sample_type: sampleFormData.value.sample_type,
      sample_data: sampleData,
    }

    if (editingSample.value) {
      const updatePayload: SampleUpdate = {
        sample_type: sampleFormData.value.sample_type,
        sample_data: sampleData,
      }
      await updateSample(editingSample.value.id, updatePayload)
      ElMessage.success('更新成功')
    } else {
      await createSample(createPayload)
      ElMessage.success('创建成功')
    }
    sampleFormDialogVisible.value = false
    if (selectedColumn.value) {
      await loadSamples(selectedColumn.value.id)
    }
  } catch (error: any) {
    ElMessage.error(error.message || '操作失败')
  } finally {
    sampleSubmitting.value = false
  }
}

// 删除样本值
const handleDeleteSample = async (id: string) => {
  try {
    await ElMessageBox.confirm('确定要删除这个样本值吗？', '提示', {
      type: 'warning',
    })
    await deleteSample(id)
    ElMessage.success('删除成功')
    if (selectedColumn.value) {
      await loadSamples(selectedColumn.value.id)
    }
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '删除失败')
    }
  }
}

// 用户修改样本数据时清除校验错误
watch(
  () => sampleFormData.value.sample_data_text,
  () => { sampleFormJsonError.value = '' }
)

onMounted(() => {
  loadDataSources()
})
</script>

<style lang="scss" scoped>
.hidden {
  position: absolute;
  width: 0;
  height: 0;
  opacity: 0;
  pointer-events: none;
}

/* ========================================
   数据源管理 - ChatGPT 风格白色主题
   ======================================== */
.datasource-container {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--bg-primary);
}

.toolbar {
  flex-shrink: 0;
  
  .text-lg {
    color: var(--text-title);
  }
}

.main-tabs {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.main-tabs :deep(.el-tabs__content) {
  flex: 1;
  overflow: auto;
}

.tab-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

/* ========================================
   数据源卡片列表
   ======================================== */
.data-source-list.full-width {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
  gap: 16px;
  align-items: start; /* 卡片按内容高度显示，避免底部留白 */
}

.panel-header {
  padding: 16px;
  border-bottom: 1px solid var(--border-light);
  background: var(--bg-secondary);
}

.data-source-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
}

/* ========================================
   数据源卡片
   ======================================== */
.data-source-card {
  padding: 18px;
  border: 1.5px solid var(--border-medium);
  border-radius: var(--radius-xl);
  cursor: pointer;
  transition: all var(--transition-base);
  background: var(--bg-card);
  box-shadow: var(--shadow-sm);
  position: relative;
  overflow: hidden;

  /* 添加微妙的内阴影增强边框效果 */
  &::before {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: inherit;
    padding: 1.5px;
    background: linear-gradient(135deg, var(--border-medium), var(--border-light));
    -webkit-mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0);
    -webkit-mask-composite: xor;
    mask-composite: exclude;
    pointer-events: none;
    opacity: 0.6;
  }

  &:hover {
    border-color: var(--brand);
    box-shadow: var(--shadow-md), 0 0 0 1px var(--brand-light);
    transform: translateY(-3px);

    &::before {
      background: linear-gradient(135deg, var(--brand), var(--accent-purple));
      opacity: 1;
    }
  }

  &.active {
    border-color: var(--brand);
    background: var(--brand-lighter);
    box-shadow: var(--shadow-md), 0 0 0 1px var(--brand-light);

    &::before {
      background: linear-gradient(135deg, var(--brand), var(--accent-purple));
      opacity: 1;
    }
  }

  .font-semibold {
    color: var(--text-title);
  }
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.card-actions {
  flex-shrink: 0;
  line-height: 0;
}

/* ========================================
   卡片底部操作栏
   ======================================== */
.card-footer {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 10px;
  margin: 16px -18px -18px -18px;
  padding: 14px 18px;
  border-top: 1px solid var(--border-light);
  background: var(--bg-secondary);
  border-radius: 0 0 var(--radius-xl) var(--radius-xl);
}

.card-footer :deep(.footer-btn) {
  font-size: 13px;
  padding: 8px 16px;
  border-radius: var(--radius-lg);
  font-weight: 500;
  transition: all 0.2s ease;
}

.card-footer :deep(.footer-btn-sync) {
  color: var(--brand);
  border-color: var(--border-light);
  background: var(--bg-card);
  
  &:hover {
    color: #fff;
    background: var(--brand);
    border-color: var(--brand);
  }
}

.card-footer :deep(.footer-btn-vectorize) {
  color: var(--accent-green);
  border-color: var(--border-light);
  background: var(--bg-card);
  
  &:hover {
    color: #fff;
    background: var(--accent-green);
    border-color: var(--accent-green);
  }
}

.card-body {
  font-size: 13px;
}

.info-item {
  display: flex;
  align-items: center;
  margin-bottom: 8px;
  gap: 8px;
}

.info-item .label {
  color: var(--text-muted);
  min-width: 60px;
}

.info-item .value {
  color: var(--text-body);
  flex: 1;
}

/* ========================================
   主内容区
   ======================================== */
.main-content {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  
  &::-webkit-scrollbar {
    width: 6px;
  }
  
  &::-webkit-scrollbar-track {
    background: transparent;
  }
  
  &::-webkit-scrollbar-thumb {
    background: transparent;
    border-radius: var(--radius-full);
  }
  
  &:hover::-webkit-scrollbar-thumb {
    background: var(--border-medium);
  }
  
  &::-webkit-scrollbar-thumb:hover {
    background: var(--text-muted);
  }
}

/* ========================================
   内容面板（无额外背景框线）
   ======================================== */
.content-panel {
  /* 不添加额外边框、背景、阴影，内容直接展示 */
  height: 100%;
  display: flex;
  flex-direction: column;
}

.tab-content {
  padding: 20px;
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  
  &::-webkit-scrollbar {
    width: 6px;
  }
  
  &::-webkit-scrollbar-track {
    background: transparent;
  }
  
  &::-webkit-scrollbar-thumb {
    background: transparent;
    border-radius: var(--radius-full);
  }
  
  &:hover::-webkit-scrollbar-thumb {
    background: var(--border-medium);
  }
  
  &::-webkit-scrollbar-thumb:hover {
    background: var(--text-muted);
  }
}

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 200px;
}

/* 样本数据表格单元格 */
.sample-data-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.sample-data-preview {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-body);
  font-size: 13px;
}

.sample-form-error {
  margin-top: 4px;
  font-size: 12px;
  color: var(--el-color-danger);
}

.sample-data-drawer-content {
  margin: 0;
  padding: 16px;
  background: var(--bg-tertiary);
  border-radius: var(--radius-lg);
  font-size: 13px;
  line-height: 1.6;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-all;
}

/* ========================================
   表格样式覆盖
   ======================================== */
:deep(.el-table) {
  border-radius: var(--radius-lg);
  overflow: hidden;
  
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

/* ========================================
   对话框样式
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

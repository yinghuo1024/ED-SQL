<template>
  <div class="settings-container p-8 bg-gray-50 min-h-full">
    <div class="max-w-4xl mx-auto">
      <!-- 页面标题 -->
      <div class="mb-8">
        <h1 class="text-3xl font-bold text-gray-800 mb-2">系统设置</h1>
        <p class="text-gray-600">管理系统配置和偏好设置</p>
      </div>

      <!-- 设置卡片 -->
      <div class="space-y-6">
        <!-- 通用设置 -->
        <el-card class="settings-card" shadow="hover">
          <template #header>
            <div class="flex items-center gap-2">
              <el-icon class="text-blue-500"><Setting /></el-icon>
              <span class="font-semibold text-gray-800">通用设置</span>
            </div>
          </template>
          
          <div class="space-y-6">
            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-base font-medium text-gray-800 mb-1">语言设置</h3>
                  <p class="text-sm text-gray-500">选择系统显示语言</p>
                </div>
                <el-select v-model="settings.language" placeholder="选择语言" style="width: 150px">
                  <el-option label="简体中文" value="zh-CN" />
                  <el-option label="English" value="en-US" />
                </el-select>
              </div>
            </div>

            <el-divider />

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-base font-medium text-gray-800 mb-1">主题设置</h3>
                  <p class="text-sm text-gray-500">选择系统主题模式</p>
                </div>
                <el-select v-model="settings.theme" placeholder="选择主题" style="width: 150px">
                  <el-option label="浅色模式" value="light" />
                  <el-option label="深色模式" value="dark" />
                  <el-option label="跟随系统" value="auto" />
                </el-select>
              </div>
            </div>

            <el-divider />

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-base font-medium text-gray-800 mb-1">自动保存</h3>
                  <p class="text-sm text-gray-500">自动保存对话记录和设置</p>
                </div>
                <el-switch v-model="settings.autoSave" />
              </div>
            </div>
          </div>
        </el-card>

        <!-- AI 模型设置 -->
        <el-card class="settings-card" shadow="hover">
          <template #header>
            <div class="flex items-center gap-2">
              <el-icon class="text-purple-500"><Cpu /></el-icon>
              <span class="font-semibold text-gray-800">AI 模型设置</span>
            </div>
          </template>
          
          <div class="space-y-6">
            <div class="setting-item">
              <div>
                <h3 class="text-base font-medium text-gray-800 mb-1">默认模型</h3>
                <p class="text-sm text-gray-500 mb-3">选择或自定义 AI 模型</p>
                <div class="flex items-center gap-3">
                  <el-select 
                    v-model="settings.defaultModel" 
                    placeholder="选择模型" 
                    style="width: 250px"
                    @change="handleModelSelect"
                  >
                    <el-option label="Qwen3-Next-80B-A3B-Instruct" value="Qwen3-Next-80B-A3B-Instruct" />
                    <el-option label="DeepSeek-V3.1" value="DeepSeek-V3.1" />
                    <el-option label="deepseek-r1" value="deepseek-r1" />
                    <el-option label="自定义" value="custom" />
                  </el-select>
                  <el-input
                    v-if="settings.defaultModel === 'custom' || isCustomModel"
                    v-model="settings.customModelName"
                    placeholder="输入模型名称"
                    style="width: 250px"
                    clearable
                  />
                </div>
              </div>
            </div>

            <el-divider />

            <div class="setting-item">
              <div>
                <h3 class="text-base font-medium text-gray-800 mb-1">模型 API 地址</h3>
                <p class="text-sm text-gray-500 mb-3">配置模型的 API 端点地址</p>
                <el-input
                  v-model="settings.modelApiUrl"
                  placeholder="例如: https://api.openai.com/v1 或 https://dashscope.aliyuncs.com/compatible-mode/v1"
                  clearable
                  style="width: 100%"
                >
                  <template #prefix>
                    <el-icon><Link /></el-icon>
                  </template>
                </el-input>
              </div>
            </div>

            <el-divider />

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-base font-medium text-gray-800 mb-1">温度参数</h3>
                  <p class="text-sm text-gray-500">控制模型输出的随机性 (0-2)</p>
                </div>
                <div class="flex items-center gap-4">
                  <el-slider v-model="settings.temperature" :min="0" :max="2" :step="0.1" style="width: 200px" />
                  <span class="text-sm text-gray-600 w-12 text-right">{{ settings.temperature }}</span>
                </div>
              </div>
            </div>

            <el-divider />

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-base font-medium text-gray-800 mb-1">最大 Token 数</h3>
                  <p class="text-sm text-gray-500">限制单次对话的最大 Token 数量</p>
                </div>
                <el-input-number v-model="settings.maxTokens" :min="100" :max="8000" :step="100" style="width: 150px" />
              </div>
            </div>
          </div>
        </el-card>

        <!-- 通知设置 -->
        <el-card class="settings-card" shadow="hover">
          <template #header>
            <div class="flex items-center gap-2">
              <el-icon class="text-green-500"><Bell /></el-icon>
              <span class="font-semibold text-gray-800">通知设置</span>
            </div>
          </template>
          
          <div class="space-y-6">
            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-base font-medium text-gray-800 mb-1">启用通知</h3>
                  <p class="text-sm text-gray-500">接收系统通知和提醒</p>
                </div>
                <el-switch v-model="settings.notifications.enabled" />
              </div>
            </div>

            <el-divider />

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-base font-medium text-gray-800 mb-1">任务完成通知</h3>
                  <p class="text-sm text-gray-500">任务完成时发送通知</p>
                </div>
                <el-switch v-model="settings.notifications.taskComplete" :disabled="!settings.notifications.enabled" />
              </div>
            </div>

            <el-divider />

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-base font-medium text-gray-800 mb-1">错误通知</h3>
                  <p class="text-sm text-gray-500">发生错误时发送通知</p>
                </div>
                <el-switch v-model="settings.notifications.errors" :disabled="!settings.notifications.enabled" />
              </div>
            </div>
          </div>
        </el-card>

        <!-- 数据设置 -->
        <el-card class="settings-card" shadow="hover">
          <template #header>
            <div class="flex items-center gap-2">
              <el-icon class="text-orange-500"><Files /></el-icon>
              <span class="font-semibold text-gray-800">数据设置</span>
            </div>
          </template>
          
          <div class="space-y-6">
            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-base font-medium text-gray-800 mb-1">数据保留期限</h3>
                  <p class="text-sm text-gray-500">设置对话记录的保留时间</p>
                </div>
                <el-select v-model="settings.dataRetention" placeholder="选择期限" style="width: 150px">
                  <el-option label="7 天" value="7" />
                  <el-option label="30 天" value="30" />
                  <el-option label="90 天" value="90" />
                  <el-option label="永久" value="forever" />
                </el-select>
              </div>
            </div>

            <el-divider />

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-base font-medium text-gray-800 mb-1">自动清理缓存</h3>
                  <p class="text-sm text-gray-500">定期清理系统缓存以释放空间</p>
                </div>
                <el-switch v-model="settings.autoCleanCache" />
              </div>
            </div>
          </div>
        </el-card>

        <!-- 操作按钮 -->
        <div class="flex justify-end gap-4 pt-4">
          <el-button @click="handleReset">重置设置</el-button>
          <el-button type="primary" @click="handleSave">保存设置</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Setting, Cpu, Bell, Files, Link } from '@element-plus/icons-vue'

// 默认设置
const defaultSettings = {
  language: 'zh-CN',
  theme: 'light',
  autoSave: true,
  defaultModel: 'custom',
  customModelName: 'Qwen3-Next-80B-A3B-Instruct',
  modelApiUrl: 'http://172.20.0.89:8011/v1',
  temperature: 0.7,
  maxTokens: 2000,
  notifications: {
    enabled: true,
    taskComplete: true,
    errors: true,
  },
  dataRetention: '30',
  autoCleanCache: false,
}

// 当前设置
const settings = reactive({ ...defaultSettings })

// 保存设置
const handleSave = () => {
  // 这里可以调用 API 保存设置
  localStorage.setItem('app-settings', JSON.stringify(settings))
  ElMessage.success('设置已保存')
}

// 重置设置
const handleReset = () => {
  Object.assign(settings, defaultSettings)
  ElMessage.info('设置已重置为默认值')
}

// 判断是否为自定义模型
const isCustomModel = computed(() => {
  return !['Qwen3-Next-80B-A3B-Instruct', 'DeepSeek-V3.1', 'deepseek-r1'].includes(settings.defaultModel)
})

// 处理模型选择
const handleModelSelect = (value: string) => {
  if (value === 'custom') {
    // 切换到自定义模式时，如果自定义模型名称为空，保持当前值
    if (!settings.customModelName) {
      settings.customModelName = 'Qwen3-Next-80B-A3B-Instruct'
    }
  } else {
    // 选择预设模型时，自动填充模型名称到自定义模型名称字段
    settings.customModelName = value
  }
}

// 加载保存的设置
const loadSettings = () => {
  const saved = localStorage.getItem('app-settings')
  if (saved) {
    try {
      const parsed = JSON.parse(saved)
      Object.assign(settings, parsed)
    } catch (e) {
      console.error('Failed to load settings:', e)
    }
  }
}

// 初始化时加载设置
loadSettings()
</script>

<style lang="scss" scoped>
.settings-container {
  .settings-card {
    border-radius: 12px;
    border: 1px solid #e5e7eb;
    transition: all 0.3s ease;

    &:hover {
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
    }

    :deep(.el-card__header) {
      background: linear-gradient(90deg, #f9fafb 0%, #ffffff 100%);
      border-bottom: 1px solid #e5e7eb;
      padding: 16px 20px;
    }

    :deep(.el-card__body) {
      padding: 24px;
    }
  }

  .setting-item {
    padding: 8px 0;
  }

  .el-divider {
    margin: 16px 0;
  }
}
</style>

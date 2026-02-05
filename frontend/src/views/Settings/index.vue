<template>
  <div class="settings-container p-8 min-h-full">
    <div class="max-w-4xl mx-auto">
      <!-- 页面标题 -->
      <div class="mb-8">
        <h1 class="text-3xl font-bold mb-2 page-title">系统设置</h1>
        <p class="page-subtitle">管理系统配置和偏好设置</p>
      </div>

      <!-- 设置卡片 -->
      <div class="space-y-6">
        <!-- 通用设置 -->
        <div class="settings-card soft-card">
          <div class="card-header-section">
            <div class="flex items-center gap-3">
              <div class="icon-wrapper icon-blue">
                <el-icon :size="18"><Setting /></el-icon>
              </div>
              <span class="font-semibold card-title">通用设置</span>
            </div>
          </div>
          
          <div class="card-body-section">
            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="setting-title">语言设置</h3>
                  <p class="setting-desc">选择系统显示语言</p>
                </div>
                <el-select v-model="settings.language" placeholder="选择语言" style="width: 150px">
                  <el-option label="简体中文" value="zh-CN" />
                  <el-option label="English" value="en-US" />
                </el-select>
              </div>
            </div>

            <div class="setting-divider"></div>

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="setting-title">主题设置</h3>
                  <p class="setting-desc">选择系统主题模式</p>
                </div>
                <el-select v-model="settings.theme" placeholder="选择主题" style="width: 150px">
                  <el-option label="浅色模式" value="light" />
                  <el-option label="深色模式" value="dark" />
                  <el-option label="跟随系统" value="auto" />
                </el-select>
              </div>
            </div>

            <div class="setting-divider"></div>

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="setting-title">自动保存</h3>
                  <p class="setting-desc">自动保存对话记录和设置</p>
                </div>
                <el-switch v-model="settings.autoSave" />
              </div>
            </div>
          </div>
        </div>

        <!-- AI 模型设置 -->
        <div class="settings-card soft-card">
          <div class="card-header-section">
            <div class="flex items-center gap-3">
              <div class="icon-wrapper icon-purple">
                <el-icon :size="18"><Cpu /></el-icon>
              </div>
              <span class="font-semibold card-title">AI 模型设置</span>
            </div>
          </div>
          
          <div class="card-body-section">
            <div class="setting-item">
              <div>
                <h3 class="setting-title">默认模型</h3>
                <p class="setting-desc mb-3">选择或自定义 AI 模型</p>
                <div class="flex items-center gap-3 flex-wrap">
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

            <div class="setting-divider"></div>

            <div class="setting-item">
              <div>
                <h3 class="setting-title">模型 API 地址</h3>
                <p class="setting-desc mb-3">配置模型的 API 端点地址</p>
                <el-input
                  v-model="settings.modelApiUrl"
                  placeholder="例如: https://api.openai.com/v1"
                  clearable
                  style="width: 100%"
                >
                  <template #prefix>
                    <el-icon><Link /></el-icon>
                  </template>
                </el-input>
              </div>
            </div>

            <div class="setting-divider"></div>

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="setting-title">温度参数</h3>
                  <p class="setting-desc">控制模型输出的随机性 (0-2)</p>
                </div>
                <div class="flex items-center gap-4">
                  <el-slider v-model="settings.temperature" :min="0" :max="2" :step="0.1" style="width: 200px" />
                  <span class="text-sm w-12 text-right slider-value">{{ settings.temperature }}</span>
                </div>
              </div>
            </div>

            <div class="setting-divider"></div>

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="setting-title">最大 Token 数</h3>
                  <p class="setting-desc">限制单次对话的最大 Token 数量</p>
                </div>
                <el-input-number v-model="settings.maxTokens" :min="100" :max="8000" :step="100" style="width: 150px" />
              </div>
            </div>
          </div>
        </div>

        <!-- 通知设置 -->
        <div class="settings-card soft-card">
          <div class="card-header-section">
            <div class="flex items-center gap-3">
              <div class="icon-wrapper icon-green">
                <el-icon :size="18"><Bell /></el-icon>
              </div>
              <span class="font-semibold card-title">通知设置</span>
            </div>
          </div>
          
          <div class="card-body-section">
            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="setting-title">启用通知</h3>
                  <p class="setting-desc">接收系统通知和提醒</p>
                </div>
                <el-switch v-model="settings.notifications.enabled" />
              </div>
            </div>

            <div class="setting-divider"></div>

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="setting-title">任务完成通知</h3>
                  <p class="setting-desc">任务完成时发送通知</p>
                </div>
                <el-switch v-model="settings.notifications.taskComplete" :disabled="!settings.notifications.enabled" />
              </div>
            </div>

            <div class="setting-divider"></div>

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="setting-title">错误通知</h3>
                  <p class="setting-desc">发生错误时发送通知</p>
                </div>
                <el-switch v-model="settings.notifications.errors" :disabled="!settings.notifications.enabled" />
              </div>
            </div>
          </div>
        </div>

        <!-- 数据设置 -->
        <div class="settings-card soft-card">
          <div class="card-header-section">
            <div class="flex items-center gap-3">
              <div class="icon-wrapper icon-orange">
                <el-icon :size="18"><Files /></el-icon>
              </div>
              <span class="font-semibold card-title">数据设置</span>
            </div>
          </div>
          
          <div class="card-body-section">
            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="setting-title">数据保留期限</h3>
                  <p class="setting-desc">设置对话记录的保留时间</p>
                </div>
                <el-select v-model="settings.dataRetention" placeholder="选择期限" style="width: 150px">
                  <el-option label="7 天" value="7" />
                  <el-option label="30 天" value="30" />
                  <el-option label="90 天" value="90" />
                  <el-option label="永久" value="forever" />
                </el-select>
              </div>
            </div>

            <div class="setting-divider"></div>

            <div class="setting-item">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="setting-title">自动清理缓存</h3>
                  <p class="setting-desc">定期清理系统缓存以释放空间</p>
                </div>
                <el-switch v-model="settings.autoCleanCache" />
              </div>
            </div>
          </div>
        </div>

        <!-- 操作按钮 -->
        <div class="flex justify-end gap-4 pt-4">
          <el-button size="large" @click="handleReset">重置设置</el-button>
          <el-button type="primary" size="large" @click="handleSave">保存设置</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Setting, Cpu, Bell, Files, Link } from '@element-plus/icons-vue'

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

const settings = reactive({ ...defaultSettings })

const handleSave = () => {
  localStorage.setItem('app-settings', JSON.stringify(settings))
  ElMessage.success('设置已保存')
}

const handleReset = () => {
  Object.assign(settings, defaultSettings)
  ElMessage.info('设置已重置为默认值')
}

const isCustomModel = computed(() => {
  return !['Qwen3-Next-80B-A3B-Instruct', 'DeepSeek-V3.1', 'deepseek-r1'].includes(settings.defaultModel)
})

const handleModelSelect = (value: string) => {
  if (value === 'custom') {
    if (!settings.customModelName) {
      settings.customModelName = 'Qwen3-Next-80B-A3B-Instruct'
    }
  } else {
    settings.customModelName = value
  }
}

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

loadSettings()
</script>

<style lang="scss" scoped>
/* ========================================
   设置页面 - ChatGPT 风格白色主题
   ======================================== */
.settings-container {
  background: var(--bg-primary);
}

.page-title {
  color: var(--text-title);
}

.page-subtitle {
  color: var(--text-secondary);
}

/* ========================================
   设置卡片
   ======================================== */
.settings-card {
  border-radius: var(--radius-2xl);
  overflow: hidden;
}

.card-header-section {
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border-light);
  padding: 18px 24px;
}

.card-title {
  color: var(--text-title);
  font-size: 15px;
}

.card-body-section {
  padding: 24px;
}

/* ========================================
   图标包装
   ======================================== */
.icon-wrapper {
  width: 36px;
  height: 36px;
  border-radius: var(--radius-lg);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
}

.icon-blue {
  background: linear-gradient(135deg, var(--brand) 0%, #818cf8 100%);
}

.icon-purple {
  background: linear-gradient(135deg, var(--accent-purple) 0%, #a78bfa 100%);
}

.icon-green {
  background: linear-gradient(135deg, var(--accent-green) 0%, #34d399 100%);
}

.icon-orange {
  background: linear-gradient(135deg, var(--accent-orange) 0%, #fbbf24 100%);
}

/* ========================================
   设置项
   ======================================== */
.setting-item {
  padding: 4px 0;
}

.setting-title {
  font-size: 14px;
  font-weight: 500;
  color: var(--text-title);
  margin-bottom: 4px;
}

.setting-desc {
  font-size: 13px;
  color: var(--text-muted);
}

.setting-divider {
  height: 1px;
  background: var(--border-light);
  margin: 18px 0;
}

.slider-value {
  color: var(--text-body);
  font-weight: 500;
}
</style>

<template>
  <div class="profile-page page-content-width">
    <h1 class="text-2xl font-bold page-title mb-6">个人信息</h1>

    <div class="profile-card soft-card">
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="100px"
        class="profile-form"
      >
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" placeholder="用户名" maxlength="64" show-word-limit />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="form.email" placeholder="邮箱（选填）" maxlength="255" />
        </el-form-item>
        <el-form-item label="新密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="不修改请留空"
            show-password
            clearable
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="saving" @click="handleSave">
            保存
          </el-button>
        </el-form-item>
      </el-form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { getUser, updateUser, type UserUpdatePayload } from '@/api/user'

const authStore = useAuthStore()
const formRef = ref<FormInstance>()
const saving = ref(false)

const form = reactive({
  username: '',
  email: '',
  password: '',
})

const rules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
}

const currentUserId = computed(() => authStore.user?.id)
const canSave = computed(() => currentUserId.value != null)

async function loadUser() {
  const id = currentUserId.value
  if (!id) return
  try {
    const res = await getUser(id)
    if (res.success && res.data) {
      form.username = res.data.username ?? ''
      form.email = res.data.email ?? ''
      form.password = ''
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '加载用户信息失败')
  }
}

async function handleSave() {
  if (!canSave.value) return
  await formRef.value?.validate().catch(() => {})
  const payload: UserUpdatePayload = {
    username: form.username.trim(),
    email: form.email?.trim() || undefined,
  }
  if (form.password.trim()) {
    payload.password = form.password
  }
  saving.value = true
  try {
    const res = await updateUser(currentUserId.value!, payload)
    if (res.success && res.data) {
      authStore.setUser(res.data)
      form.password = ''
      ElMessage.success('保存成功')
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadUser()
})
</script>

<style lang="scss" scoped>
.profile-page {
  max-width: 560px;
  margin: 0 auto;
}

.page-title {
  color: var(--text-title);
}

.profile-card {
  padding: 24px;
  border-radius: var(--radius-xl);
}

.profile-form {
  :deep(.el-form-item__label) {
    color: var(--text-body);
  }
}
</style>

import { createRouter, createWebHistory } from 'vue-router'
import MainLayout from '@/layout/MainLayout.vue'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'Login',
      component: () => import('@/views/Login/index.vue'),
      meta: { public: true },
    },
    {
      path: '/register',
      name: 'Register',
      component: () => import('@/views/Register/index.vue'),
      meta: { public: true },
    },
    {
      path: '/',
      redirect: '/home',
    },
    {
      path: '/home',
      component: MainLayout,
      meta: { public: true },
      children: [
        {
          path: '',
          name: 'Home',
          component: () => import('@/views/Home/index.vue'),
        },
      ],
    },
    {
      path: '/chat',
      component: MainLayout,
      children: [
        {
          path: '',
          name: 'Chat',
          component: () => import('@/views/Chat/index.vue'),
        },
      ],
    },
    {
      path: '/search',
      component: MainLayout,
      children: [
        {
          path: '',
          name: 'Search',
          component: () => import('@/views/Search/index.vue'),
        },
      ],
    },
    {
      path: '/datasource',
      component: MainLayout,
      children: [
        {
          path: '',
          name: 'DataSource',
          component: () => import('@/views/DataSource/index.vue'),
        },
      ],
    },
    {
      path: '/knowledge',
      component: MainLayout,
      redirect: '/knowledge/synonyms',
      children: [
        {
          path: 'synonyms',
          name: 'KnowledgeSynonyms',
          component: () => import('@/views/Knowledge/Synonyms.vue'),
        },
        {
          path: 'business',
          name: 'KnowledgeBusiness',
          component: () => import('@/views/Knowledge/Business.vue'),
        },
        {
          path: 'memory',
          name: 'KnowledgeMemory',
          component: () => import('@/views/Knowledge/Memory.vue'),
        },
      ],
    },
    {
      path: '/observability',
      component: MainLayout,
      meta: { public: true },
      children: [
        {
          path: '',
          name: 'Observability',
          component: () => import('@/views/Observability/index.vue'),
        },
      ],
    },
    {
      path: '/settings',
      component: MainLayout,
      children: [
        {
          path: '',
          name: 'Settings',
          component: () => import('@/views/Settings/index.vue'),
        },
      ],
    },
    {
      path: '/profile',
      component: MainLayout,
      children: [
        {
          path: '',
          name: 'Profile',
          component: () => import('@/views/Profile/index.vue'),
        },
      ],
    },
  ],
})

// 路由守卫：未登录跳转登录页
router.beforeEach((to, _from, next) => {
  const auth = useAuthStore()
  // auth.restore() 已在 main.ts 中初始化时调用，无需每次路由都调用
  if (to.meta.public) {
    next()
    return
  }
  if (!auth.isLoggedIn) {
    next({ path: '/login', query: { redirect: to.fullPath } })
    return
  }
  next()
})

export default router


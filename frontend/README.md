# 前端项目

基于 Vue 3 + Element Plus + Tailwind CSS 的数据问答智能体前端。

## 技术栈

- **Vue 3** (Composition API + Script Setup)
- **TypeScript**
- **Vite** (构建工具)
- **Element Plus** (UI 组件库)
- **Tailwind CSS** (样式框架)
- **Vue Router** (路由管理)
- **@element-plus/icons-vue** (图标库)

## 项目结构

```
frontend/
├── src/
│   ├── layout/
│   │   └── MainLayout.vue      # 主布局组件（左侧导航 + 右侧内容）
│   ├── views/
│   │   ├── Home/
│   │   │   └── index.vue       # 首页（欢迎页和功能卡片）
│   │   ├── Chat/
│   │   │   └── index.vue       # NL2SQL 对话页面
│   │   ├── DataSource/
│   │   │   └── index.vue       # 数据源管理
│   │   ├── Knowledge/          # 企业记忆管理
│   │   ├── Optimization/       # 优化案例管理
│   │   └── Settings/           # 系统设置
│   ├── router/
│   │   └── index.ts            # 路由配置
│   ├── App.vue                 # 根组件
│   ├── main.ts                 # 入口文件
│   └── style.css               # 全局样式
├── index.html
├── package.json
├── vite.config.ts
├── tsconfig.json
└── tailwind.config.js
```

## 安装依赖

```bash
cd frontend
npm install
# 或
yarn install
# 或
pnpm install
```

## 开发运行

```bash
npm run dev
```

项目将在 `http://localhost:3000` 启动。

## 构建生产版本

```bash
npm run build
```

构建产物将输出到 `dist/` 目录。

## 功能特性

### 1. 主布局 (MainLayout.vue)
- 左侧固定导航栏（240px 宽度）
- 包含 Logo、菜单项和用户信息
- 右侧自适应内容区
- 菜单项支持激活状态和路由跳转

### 2. 首页 (Home/index.vue)
- 欢迎标题和说明文字
- 两个功能卡片：
  - **数据库卡片**：紫色渐变图标，点击跳转到 `/chat`
  - **数据文件卡片**：青色渐变图标，点击跳转到 `/chat`
- 卡片支持 hover 浮起效果和阴影

### 3. 路由配置
- `/` → 重定向到 `/home`
- `/home` → 首页
- `/chat` → NL2SQL 对话页面
- `/datasource` → 数据源管理
- `/knowledge/*` → 企业记忆管理子页面
- `/optimization` → 优化案例管理
- `/settings` → 系统设置

## 样式说明

- 使用 Tailwind CSS 进行布局和间距控制
- 使用 SCSS 进行组件级样式定制
- 卡片使用渐变背景和柔和的阴影效果
- 支持响应式布局（移动端适配）

## API 代理配置

在 `vite.config.ts` 中配置了 API 代理，将 `/api` 请求代理到后端服务器 `http://localhost:8001`。

## 注意事项

- 确保后端服务运行在 `http://localhost:8001`
- 所有页面路由都已配置，但部分页面（如 Chat、DataSource 等）目前为占位组件，需要后续开发


<template>
  <div class="obs-root w-full h-full flex flex-col bg-gray-50 overflow-hidden">
    <!-- 顶部标题 + 过滤器 -->
    <div class="flex items-center justify-between px-5 pt-3 pb-1.5 shrink-0">
      <h1 class="text-lg font-bold text-gray-800 leading-none">系统观测面板</h1>
      <div class="flex items-center gap-2 text-xs">
        <select class="obs-select">
          <option>最近 24 小时</option><option>最近 7 天</option><option>最近 30 天</option>
        </select>
        <select class="obs-select">
          <option>全部数据库</option><option>sales_db</option><option>hr_db</option><option>finance_db</option>
        </select>
        <select class="obs-select">
          <option>全部状态</option><option>成功</option><option>失败</option><option>拦截</option>
        </select>
      </div>
    </div>

    <!-- 状态栏 -->
    <div class="mx-5 mb-1.5 px-4 py-1.5 bg-white rounded-xl shadow-sm border border-gray-100 flex items-center justify-between text-xs shrink-0">
      <div class="flex items-center gap-5">
        <span class="font-semibold text-gray-700 text-sm">ED-SQL</span>
        <span class="flex items-center gap-1"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400" />系统 <b class="text-emerald-600">正常</b></span>
        <span class="flex items-center gap-1"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400" />数据库 <b class="text-gray-700">已连接</b></span>
        <span class="flex items-center gap-1"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400" />向量库 <b class="text-gray-700">在线</b></span>
      </div>
      <div class="flex items-center gap-5 text-gray-400">
        <span>更新: <b class="text-gray-600">2026-03-02 14:32</b></span>
        <span>今日请求: <b class="text-gray-600">1,247</b></span>
        <span>成功率: <b class="text-emerald-600">94.2%</b></span>
      </div>
    </div>

    <!-- KPI 卡片 -->
    <div class="grid grid-cols-6 gap-2 px-5 mb-1.5 shrink-0">
      <div v-for="k in kpi" :key="k.label" class="obs-card px-3 py-2">
        <div class="flex items-center justify-between">
          <span class="text-[10px] font-semibold text-gray-400 uppercase tracking-wide">{{ k.label }}</span>
          <span class="text-sm opacity-30">{{ k.icon }}</span>
        </div>
        <span class="text-xl font-bold text-gray-800 leading-tight">{{ k.value }}</span>
        <span :class="k.up ? 'text-emerald-500' : 'text-amber-500'" class="text-[10px] font-medium">{{ k.delta }} 较上期</span>
      </div>
    </div>

    <!-- 可伸缩内容区 -->
    <div class="flex-1 min-h-0 flex flex-col gap-1.5 px-5 pb-3">
      <!-- 图表区: 三列 (占 5 份) -->
      <div class="grid grid-cols-3 gap-2 min-h-0" style="flex: 5;">
        <!-- 收敛轮次分布 -->
        <div class="obs-card p-3 flex flex-col min-h-0">
          <h3 class="obs-chart-title">收敛轮次分布</h3>
          <p class="obs-chart-sub">各轮次收敛的查询数量</p>
          <div class="flex items-end gap-1 flex-1 min-h-0 mt-1">
            <div v-for="d in roundDist" :key="d.round" class="flex-1 flex flex-col items-center gap-0.5 h-full justify-end">
              <span class="text-[9px] font-medium text-gray-400 shrink-0">{{ d.count }}</span>
              <div class="w-full rounded-t bg-indigo-500 shrink-0" :style="{ height: (d.count / 125) * 100 + '%', maxHeight: '85%', minHeight: '3px', opacity: 0.5 + (d.count / 125) * 0.5 }" />
              <span class="text-[9px] text-gray-400 shrink-0">{{ d.round }}</span>
            </div>
          </div>
        </div>

        <!-- 累计成功率 -->
        <div class="obs-card p-3 flex flex-col min-h-0">
          <h3 class="obs-chart-title">累计成功率</h3>
          <p class="obs-chart-sub">随轮次递增的查询成功占比</p>
          <div class="flex-1 min-h-0 mt-1">
            <svg viewBox="0 0 320 120" class="w-full h-full" preserveAspectRatio="xMidYMid meet">
              <line v-for="v in [0,25,50,75,100]" :key="v" :x1="28" :x2="310" :y1="8 + (100 - v)" :y2="8 + (100 - v)" stroke="#e5e7eb" stroke-width="0.5" />
              <text v-for="v in [0,25,50,75,100]" :key="'t'+v" :x="24" :y="12 + (100 - v)" text-anchor="end" fill="#9ca3af" style="font-size:7px">{{ v }}%</text>
              <defs>
                <linearGradient id="ag" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#6366f1" stop-opacity="0.35" />
                  <stop offset="100%" stop-color="#6366f1" stop-opacity="0.03" />
                </linearGradient>
              </defs>
              <polygon :points="areaPoints" fill="url(#ag)" />
              <polyline :points="linePoints" fill="none" stroke="#6366f1" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
              <circle v-for="p in cumPoints" :key="p.round" :cx="p.x" :cy="p.y" r="2.5" fill="#6366f1" stroke="#fff" stroke-width="1" />
              <text v-for="p in cumPoints" :key="'r'+p.round" :x="p.x" :y="116" text-anchor="middle" fill="#9ca3af" style="font-size:7px">{{ p.round }}</text>
            </svg>
          </div>
        </div>

        <!-- 工具调用分布 -->
        <div class="obs-card p-3 flex flex-col min-h-0">
          <h3 class="obs-chart-title">工具调用分布</h3>
          <p class="obs-chart-sub">各工具类型的总调用次数</p>
          <div class="flex flex-col gap-1.5 mt-1 flex-1 min-h-0 justify-center">
            <div v-for="d in toolDist" :key="d.tool" class="flex items-center gap-2">
              <span class="text-[9px] text-gray-500 w-28 text-right font-mono truncate shrink-0">{{ d.tool }}</span>
              <div class="flex-1 bg-gray-100 rounded-full h-3.5 overflow-hidden">
                <div class="h-full rounded-full" :style="{ width: (d.count / 892) * 100 + '%', backgroundColor: d.color }" />
              </div>
              <span class="text-[9px] font-semibold text-gray-500 w-7 text-right shrink-0">{{ d.count }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 错误分析: 两列 (占 3 份) -->
      <div class="grid grid-cols-2 gap-2 min-h-0" style="flex: 3;">
        <div class="obs-card p-3 flex flex-col min-h-0">
          <h3 class="obs-chart-title">错误类型 Top 5</h3>
          <div class="flex flex-col gap-1.5 mt-1 flex-1 min-h-0 justify-center">
            <div v-for="d in errorTypes" :key="d.type" class="flex items-center gap-2">
              <span class="text-[9px] text-gray-500 w-28 text-right truncate shrink-0">{{ d.type }}</span>
              <div class="flex-1 bg-gray-100 rounded-full h-3 overflow-hidden">
                <div class="h-full rounded-full bg-rose-400" :style="{ width: (d.count / 8) * 100 + '%' }" />
              </div>
              <span class="text-[9px] font-semibold text-gray-500 w-4 text-right shrink-0">{{ d.count }}</span>
            </div>
          </div>
        </div>
        <div class="obs-card p-3 flex flex-col min-h-0">
          <h3 class="obs-chart-title">安全拦截原因 Top 5</h3>
          <div class="flex flex-col gap-1.5 mt-1 flex-1 min-h-0 justify-center">
            <div v-for="d in safetyBlocks" :key="d.reason" class="flex items-center gap-2">
              <span class="text-[9px] text-gray-500 w-28 text-right truncate shrink-0">{{ d.reason }}</span>
              <div class="flex-1 bg-gray-100 rounded-full h-3 overflow-hidden">
                <div class="h-full rounded-full bg-amber-400" :style="{ width: (d.count / 5) * 100 + '%' }" />
              </div>
              <span class="text-[9px] font-semibold text-gray-500 w-4 text-right shrink-0">{{ d.count }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 近期执行记录 (占 5 份) -->
      <div class="obs-card p-3 flex flex-col min-h-0" style="flex: 5;">
        <h3 class="obs-chart-title mb-1">近期执行记录</h3>
        <div class="flex-1 min-h-0 overflow-auto">
          <table class="w-full text-[11px]">
            <thead>
              <tr class="text-left text-gray-400 uppercase border-b border-gray-100">
                <th v-for="h in tableHeaders" :key="h" class="pb-1 pr-3 font-semibold whitespace-nowrap sticky top-0 bg-white">{{ h }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(r, i) in recentRuns" :key="i" class="border-b border-gray-50 hover:bg-gray-50/60">
                <td class="py-1 pr-3 text-gray-500 font-mono">{{ r.time }}</td>
                <td class="pr-3 font-mono text-indigo-600">{{ r.qid }}</td>
                <td class="pr-3 text-gray-700">{{ r.db }}</td>
                <td class="pr-3 text-gray-700 text-center">{{ r.rounds }}</td>
                <td class="pr-3">
                  <span :class="statusClass(r.status)" class="px-1.5 py-0.5 rounded-full text-[10px] font-medium">{{ statusLabel(r.status) }}</span>
                </td>
                <td class="pr-3 text-gray-500">{{ r.stop }}</td>
                <td class="pr-3 text-gray-700 font-mono text-right">{{ r.latency.toLocaleString() }}</td>
                <td class="pr-3 text-gray-700 text-center">{{ r.rows }}</td>
                <td class="pr-3 text-gray-400">{{ r.error }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
const kpi = [
  { label: '成功率',      value: '94.2%',  delta: '+1.3%', up: true,  icon: '✓' },
  { label: '平均轮次',    value: '2.8',    delta: '−0.4',  up: true,  icon: '↻' },
  { label: 'P95 延迟',    value: '3.2 s',  delta: '−0.6s', up: true,  icon: '⏱' },
  { label: '工具调用/查询', value: '6.4',   delta: '+0.2',  up: false, icon: '⚙' },
  { label: '最大轮次命中', value: '4.7%',   delta: '−1.1%', up: true,  icon: '⚠' },
  { label: 'SQL 拦截率',  value: '1.3%',   delta: '−0.3%', up: true,  icon: '🛡' },
]

const roundDist = [
  { round: 1, count: 48 },  { round: 2, count: 125 },
  { round: 3, count: 87 },  { round: 4, count: 45 },
  { round: 5, count: 24 },  { round: 6, count: 14 },
  { round: 7, count: 8 },   { round: 8, count: 4 },
  { round: 9, count: 2 },   { round: 10, count: 1 },
]

const cumSuccess = [
  { round: 1, rate: 12.6 }, { round: 2, rate: 45.5 },
  { round: 3, rate: 68.4 }, { round: 4, rate: 80.3 },
  { round: 5, rate: 86.6 }, { round: 6, rate: 90.3 },
  { round: 7, rate: 92.4 }, { round: 8, rate: 93.4 },
  { round: 9, rate: 93.9 }, { round: 10, rate: 94.2 },
]

const PX = 28, plotW = 282, plotH = 100, PY = 8
const cumPoints = cumSuccess.map((d, i) => ({
  x: PX + (i / 9) * plotW,
  y: PY + plotH - (d.rate / 100) * plotH,
  round: d.round,
}))
const linePoints = cumPoints.map(p => `${p.x},${p.y}`).join(' ')
const areaPoints = `${PX},${PY + plotH} ${linePoints} ${cumPoints[cumPoints.length - 1].x},${PY + plotH}`

const toolDist = [
  { tool: 'execute_sql',        count: 892, color: '#6366f1' },
  { tool: 'validate_sql',       count: 756, color: '#818cf8' },
  { tool: 'get_column_samples', count: 445, color: '#a5b4fc' },
  { tool: 'get_db_schema',      count: 380, color: '#c7d2fe' },
  { tool: 'get_similar_queries',count: 312, color: '#ddd6fe' },
  { tool: 'search_synonyms',    count: 198, color: '#e9d5ff' },
]

const errorTypes = [
  { type: 'SQL 语法错误',      count: 8 },
  { type: 'Schema 未找到',     count: 5 },
  { type: '执行超时',          count: 4 },
  { type: '空结果不匹配',      count: 3 },
  { type: '权限拒绝',          count: 2 },
]

const safetyBlocks = [
  { reason: 'DROP / DELETE 检出', count: 5 },
  { reason: 'UPDATE 无 WHERE',   count: 3 },
  { reason: '敏感表访问',         count: 2 },
  { reason: '跨库 JOIN',         count: 1 },
  { reason: '数据导出限制',       count: 1 },
]

const tableHeaders = ['时间', '查询 ID', '数据库', '轮次', '状态', '终止原因', '延迟(ms)', '行数', '错误类型']

const recentRuns = [
  { time: '14:32:08', qid: 'q-a83f', db: 'sales_db',    rounds: 2,  status: 'success', stop: '收敛',     latency: 1842, rows: 15, error: '-' },
  { time: '14:31:45', qid: 'q-b12e', db: 'hr_db',       rounds: 3,  status: 'success', stop: '收敛',     latency: 2567, rows: 8,  error: '-' },
  { time: '14:31:02', qid: 'q-c7d1', db: 'finance_db',  rounds: 5,  status: 'success', stop: '收敛',     latency: 4210, rows: 42, error: '-' },
  { time: '14:30:18', qid: 'q-d94a', db: 'sales_db',    rounds: 10, status: 'failed',  stop: '最大轮次', latency: 9823, rows: 0,  error: '超时' },
  { time: '14:29:33', qid: 'q-e5f6', db: 'inventory_db',rounds: 1,  status: 'success', stop: '收敛',     latency: 986,  rows: 3,  error: '-' },
  { time: '14:28:50', qid: 'q-f2b8', db: 'sales_db',    rounds: 2,  status: 'blocked', stop: '安全拦截', latency: 412,  rows: 0,  error: 'DROP 检出' },
  { time: '14:28:11', qid: 'q-g0c3', db: 'hr_db',       rounds: 4,  status: 'success', stop: '收敛',     latency: 3104, rows: 27, error: '-' },
  { time: '14:27:29', qid: 'q-h8e7', db: 'finance_db',  rounds: 3,  status: 'success', stop: '收敛',     latency: 2890, rows: 11, error: '-' },
  { time: '14:26:45', qid: 'q-i1d9', db: 'inventory_db',rounds: 6,  status: 'failed',  stop: '最大轮次', latency: 7456, rows: 0,  error: 'Schema 未找到' },
  { time: '14:25:58', qid: 'q-j4a2', db: 'sales_db',    rounds: 2,  status: 'success', stop: '收敛',     latency: 1654, rows: 9,  error: '-' },
]

function statusClass(s: string) {
  if (s === 'success') return 'bg-emerald-50 text-emerald-700'
  if (s === 'failed') return 'bg-rose-50 text-rose-700'
  return 'bg-amber-50 text-amber-700'
}

function statusLabel(s: string) {
  if (s === 'success') return '成功'
  if (s === 'failed') return '失败'
  return '拦截'
}
</script>

<style scoped>
.obs-card {
  background: #fff;
  border-radius: 14px;
  box-shadow: 0 1px 3px rgba(0,0,0,.04), 0 1px 2px rgba(0,0,0,.03);
  border: 1px solid #f3f4f6;
}
.obs-chart-title {
  font-size: 12px;
  font-weight: 600;
  color: #374151;
  line-height: 1;
}
.obs-chart-sub {
  font-size: 10px;
  color: #9ca3af;
  margin-top: 2px;
  line-height: 1;
}
.obs-select {
  border-radius: 8px;
  border: 1px solid #e5e7eb;
  background: #fff;
  padding: 4px 10px;
  font-size: 11px;
  color: #374151;
  outline: none;
}
.obs-select:focus {
  border-color: #a5b4fc;
  box-shadow: 0 0 0 2px rgba(99,102,241,.12);
}
</style>

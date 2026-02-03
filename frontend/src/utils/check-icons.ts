// 此文件用于检查可用的 Element Plus Icons
// 运行后可以在控制台查看所有可用的图标名称
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

export const availableIcons = Object.keys(ElementPlusIconsVue)

// 在开发环境中打印所有可用图标
if (import.meta.env.DEV) {
  console.log('Available Element Plus Icons:', availableIcons.sort())
}


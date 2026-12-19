import type { UserConfigExport } from '@tarojs/cli'

export default {
  mini: {
    // Taro #17350：dev 构建默认用 react_production_min，vite 插件对 `from 'react'`
    // 做朴素替换会误伤 zustand 的 react 模块；debugReact 改用开发版 React 规避。
    debugReact: true,
  },
  h5: {},
} satisfies UserConfigExport<'vite'>

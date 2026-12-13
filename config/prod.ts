import { visualizer } from 'rollup-plugin-visualizer'
import type { UserConfigExport } from '@tarojs/cli'

import { miniSubpackageChunks } from './mini-subpackage-chunks'

const isH5 = process.env.TARO_ENV === 'h5'

export default {
  mini: {},
  h5: {},
  compiler: {
    type: 'vite',
    vitePlugins: [
      miniSubpackageChunks(),
      visualizer({
        filename: `.release/bundle-stats.${isH5 ? 'h5' : 'weapp'}.html`,
        open: false,
        gzipSize: true,
        brotliSize: false,
        emitFile: false,
      }),
    ],
  },
} satisfies UserConfigExport<'vite'>

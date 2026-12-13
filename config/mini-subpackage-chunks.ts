import { existsSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'

import type { Plugin } from 'vite'

const SUBPACKAGE_NAME = 'package-chat'
const SUBPACKAGE_SRC_ROOT = /src[\\/]package-chat[\\/]/
const NODE_MODULES_RE = /node_modules[\\/]/
const REG_TARO_VITE_RUNNER = /node_modules[\\/]@tarojs[\\/]vite-runner/
const REG_BABEL = /node_modules[\\/]@babel[\\/]/
const REG_TARO_SCOPED = /node_modules[\\/]@tarojs[\\/]/
const REG_REACT = /node_modules[\\/](react|react-reconciler|scheduler|tslib)[\\/]/
const APP_JSON_FILE = 'app.json'
const APP_WXSS_FILE = 'app.wxss'
const WXSS_EXTENSION = '.wxss'
const WXSS_IMPORT_PATTERN = /^@import\s+["']([^"']+)["'];?\s*$/
const WXSS_RULE_PATTERN = /([^{}]+)\{([^{}]*)\}/g
// 微信 WXSS 解析器不支持属性选择器（[data-x]），也不支持 ::before/::after
// 以外的伪元素（::marker、::placeholder、::-webkit-* 等），组合器（> + ~）
// 后直接跟伪类/伪元素、通配符或属性选择器同样报错，如 `.a>[data-x]`、
// `.a>:first-child`、`.a>::marker`、`.a>*`；`.a>.b:first-child` 这类中间隔了
// 类/元素选择器的写法可以正常编译。
const WXSS_UNSUPPORTED_SELECTOR_PATTERN = /\[|::(?!before\b|after\b)|[>+~]\s*[:*[\]]/

interface SubpackagePages {
  root: string
  pages: string[]
}

const normalizePath = (value: string): string =>
  value.replace(/\\/g, '/').replace(/^\.\//, '').replace(/^\/+/, '').replace(/\/+$/, '')

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null

const toStringArray = (value: unknown): string[] => {
  if (!Array.isArray(value)) {
    return []
  }
  const result: string[] = []
  for (const item of value as unknown[]) {
    if (typeof item === 'string') {
      result.push(item)
    }
  }
  return result
}

const parseSubpackages = (source: string): SubpackagePages[] => {
  let parsed: unknown
  try {
    parsed = JSON.parse(source)
  } catch {
    return []
  }
  if (!isRecord(parsed)) {
    return []
  }
  const rawSubpackages = parsed.subPackages ?? parsed.subpackages
  if (!Array.isArray(rawSubpackages)) {
    return []
  }
  const subpackages: SubpackagePages[] = []
  for (const item of rawSubpackages as unknown[]) {
    if (!isRecord(item) || typeof item.root !== 'string') {
      continue
    }
    subpackages.push({
      root: normalizePath(item.root),
      pages: toStringArray(item.pages).map(normalizePath).filter(Boolean),
    })
  }
  return subpackages
}

const parseWxssImport = (line: string): string | null =>
  WXSS_IMPORT_PATTERN.exec(line.trim())?.[1] ?? null

const findSubpackageRoot = (assetPath: string, roots: string[]): string | undefined =>
  roots.find((root) => assetPath === root || assetPath.startsWith(`${root}/`))

const relativeImportPath = (fromFile: string, toFile: string): string => {
  const relativePath = path.posix.relative(path.posix.dirname(fromFile), toFile)
  return relativePath.startsWith('.') ? relativePath : `./${relativePath}`
}

const sanitizeWxssSource = (source: string): string =>
  source.replace(WXSS_RULE_PATTERN, (match, selector: string) =>
    WXSS_UNSUPPORTED_SELECTOR_PATTERN.test(selector) ? '' : match,
  )

const sanitizeWxssFiles = (dir: string): void => {
  for (const entry of readdirSync(dir)) {
    const entryPath = path.join(dir, entry)
    if (statSync(entryPath).isDirectory()) {
      sanitizeWxssFiles(entryPath)
      continue
    }
    if (!entry.endsWith(WXSS_EXTENSION)) {
      continue
    }
    const source = readFileSync(entryPath, 'utf8')
    const sanitized = sanitizeWxssSource(source)
    if (sanitized !== source) {
      writeFileSync(entryPath, sanitized, 'utf8')
    }
  }
}

interface ModuleInfo {
  importers?: readonly string[]
  isEntry?: boolean
}

interface ManualChunksContext {
  getModuleInfo: (id: string) => ModuleInfo | null
}

// Taro vite-runner 的 manualChunks 不感知分包（optimizeMainPackage 仅 webpack 生效），
// 这里复刻其 react 分块规则，并把「仅被 package-chat 页面可达」的模块
// 引导到 package-chat/ 目录下的独立 chunk，使 Fluxdown 等重依赖不进主包。
// 只要模块能被任一主包入口（src/pages、src/app.ts 等）到达，就必须留在主包——
// 微信禁止主包文件 require 分包文件。
// 注意：Taro vite 下页面入口是 \0...?page-loader=true 虚拟模块，
// 其 id 仍携带页面路径，用 importers 为空/isEntry 作为边界判定。
export function miniSubpackageChunks(): Plugin {
  return {
    name: 'zai:mini-subpackage-chunks',
    config() {
      if (process.env.TARO_ENV === 'h5') {
        return {}
      }
      const reachabilityCache = new Map<string, boolean>()
      const isOnlyPackageChat = (
        getModuleInfo: ManualChunksContext['getModuleInfo'],
        id: string,
      ): boolean => {
        const visit = (moduleId: string, trail: Set<string>): boolean => {
          const isCached = reachabilityCache.get(moduleId)
          if (isCached !== undefined) {
            return isCached
          }
          if (trail.has(moduleId)) {
            return false
          }
          trail.add(moduleId)
          const info = getModuleInfo(moduleId)
          let isPackageChatOnly = false
          if (info !== null) {
            const importers = info.importers ?? []
            if (info.isEntry === true || importers.length === 0) {
              isPackageChatOnly = SUBPACKAGE_SRC_ROOT.test(moduleId)
            } else {
              isPackageChatOnly = importers.every((importer) => visit(importer, trail))
            }
          }
          trail.delete(moduleId)
          reachabilityCache.set(moduleId, isPackageChatOnly)
          return isPackageChatOnly
        }
        return visit(id, new Set())
      }
      return {
        build: {
          rollupOptions: {
            output: {
              manualChunks(id: string, ctx: ManualChunksContext): string | undefined {
                const cleanId = id.split('?')[0] ?? id
                if (REG_TARO_VITE_RUNNER.test(cleanId)) {
                  return undefined
                }
                if (REG_BABEL.test(cleanId) || cleanId.endsWith('commonjsHelpers.js')) {
                  return 'babelHelpers'
                }
                if (REG_TARO_SCOPED.test(cleanId) || REG_REACT.test(cleanId)) {
                  return 'taro'
                }
                if (isOnlyPackageChat(ctx.getModuleInfo, id)) {
                  return NODE_MODULES_RE.test(cleanId)
                    ? `${SUBPACKAGE_NAME}/vendors`
                    : `${SUBPACKAGE_NAME}/common`
                }
                if (NODE_MODULES_RE.test(cleanId)) {
                  return 'vendors'
                }
                const info = ctx.getModuleInfo(cleanId)
                if (info?.importers !== undefined && info.importers.length > 1) {
                  return 'common'
                }
                return undefined
              },
            },
          },
        },
      }
    },
    writeBundle(options) {
      if (process.env.TARO_ENV === 'h5' || options.dir === undefined) {
        return
      }
      const outputDir = options.dir
      const appJsonPath = path.join(outputDir, APP_JSON_FILE)
      const appWxssPath = path.join(outputDir, APP_WXSS_FILE)
      if (!existsSync(appJsonPath) || !existsSync(appWxssPath)) {
        return
      }
      const subpackages = parseSubpackages(readFileSync(appJsonPath, 'utf8'))
      if (subpackages.length === 0) {
        return
      }
      const pageWxssByRoot = new Map<string, string[]>()
      for (const subpackage of subpackages) {
        const pageWxssPaths = subpackage.pages
          .map((page) => normalizePath(`${subpackage.root}/${page}${WXSS_EXTENSION}`))
          .filter((pagePath) => existsSync(path.join(outputDir, pagePath)))
        if (pageWxssPaths.length > 0) {
          pageWxssByRoot.set(subpackage.root, pageWxssPaths)
        }
      }
      if (pageWxssByRoot.size === 0) {
        return
      }
      const roots = [...pageWxssByRoot.keys()]
      const stylesByRoot = new Map<string, Set<string>>()
      const keptLines: string[] = []
      for (const line of readFileSync(appWxssPath, 'utf8').split(/\r?\n/)) {
        const importPath = parseWxssImport(line)
        const assetPath = importPath === null ? null : normalizePath(importPath)
        const root = assetPath === null ? undefined : findSubpackageRoot(assetPath, roots)
        if (
          assetPath !== null &&
          root !== undefined &&
          assetPath.endsWith(WXSS_EXTENSION) &&
          existsSync(path.join(outputDir, assetPath))
        ) {
          const styles = stylesByRoot.get(root) ?? new Set<string>()
          styles.add(assetPath)
          stylesByRoot.set(root, styles)
          continue
        }
        keptLines.push(line)
      }
      if (stylesByRoot.size === 0) {
        return
      }
      writeFileSync(appWxssPath, keptLines.join('\n'), 'utf8')
      for (const subpackage of subpackages) {
        const stylePaths = stylesByRoot.get(subpackage.root)
        const pageWxssPaths = pageWxssByRoot.get(subpackage.root)
        if (stylePaths === undefined || pageWxssPaths === undefined) {
          continue
        }
        const sortedStylePaths = [...stylePaths].sort()
        for (const pageWxssPath of pageWxssPaths) {
          const pagePath = path.join(outputDir, pageWxssPath)
          if (!existsSync(pagePath)) {
            continue
          }
          const pageSource = readFileSync(pagePath, 'utf8')
          const imports = sortedStylePaths
            .map((stylePath) => `@import "${relativeImportPath(pageWxssPath, stylePath)}";`)
            .filter((importLine) => !pageSource.includes(importLine))
          if (imports.length === 0) {
            continue
          }
          writeFileSync(pagePath, `${imports.join('\n')}\n${pageSource}`, 'utf8')
        }
      }
      sanitizeWxssFiles(outputDir)
    },
  }
}

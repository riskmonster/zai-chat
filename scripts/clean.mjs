import { existsSync, readdirSync, rmSync, statSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const rootDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const allowedTargets = new Set([
  'dist',
  'dist/weapp',
  'dist/h5',
  '.cache',
  '.temp',
  '.swc',
  '.release',
  '.release/weapp',
  '.playwright-mcp',
  '.pnpm-store',
  'node_modules/.cache',
  'node_modules/.vite',
  'tests/node_modules/.vite-temp',
])
const isDirectory = (target) => statSync(target).isDirectory()
const requestedTargets = process.argv.slice(2)

if (requestedTargets.length === 0) {
  console.error('No clean target provided.')
  process.exit(1)
}

for (const target of requestedTargets) {
  const normalized = target.replaceAll('\\', '/').replace(/\/$/, '')
  if (!allowedTargets.has(normalized)) {
    console.error(`Refusing to clean unapproved path: ${target}`)
    process.exit(1)
  }

  const absoluteTarget = path.resolve(rootDir, normalized)
  if (absoluteTarget === rootDir || !absoluteTarget.startsWith(`${rootDir}${path.sep}`)) {
    console.error(`Refusing to clean path outside workspace: ${absoluteTarget}`)
    process.exit(1)
  }

  if (existsSync(absoluteTarget)) {
    try {
      rmSync(absoluteTarget, { recursive: true, force: true })
    } catch (error) {
      // 微信开发者工具打开项目时会锁定 dist 目录本身；退化为清空内容、保留目录。
      if ((error?.code !== 'EPERM' && error?.code !== 'EBUSY') || !isDirectory(absoluteTarget)) {
        throw error
      }
      for (const entry of readdirSync(absoluteTarget)) {
        rmSync(path.join(absoluteTarget, entry), { recursive: true, force: true })
      }
    }
    console.log(`Removed ${normalized}`)
  }
}

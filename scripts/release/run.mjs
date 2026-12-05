import { pathToFileURL } from 'node:url'

import { buildRelease } from './build.mjs'
import { parseBoolean } from './release-config.mjs'
import { runWechatCi, validateWechatCiPrerequisites } from './wechat-ci.mjs'

async function main() {
  const mode = process.argv[2]
  if (mode !== 'preview' && mode !== 'upload') {
    throw new Error('Usage: node ./scripts/release/run.mjs <preview|upload> [options]')
  }

  const allowDirty = process.argv.includes('--allow-dirty')
  const skipHealthCheck =
    process.argv.includes('--skip-health-check') ||
    parseBoolean(process.env.WECHAT_CI_SKIP_HEALTH_CHECK, false)
  const dryRun = process.argv.includes('--dry-run')

  await validateWechatCiPrerequisites({ dryRun, skipHealthCheck })
  await buildRelease({ allowDirty })
  await runWechatCi({ mode, dryRun, skipHealthCheck: true, allowDirty })
}

if (process.argv[1] !== undefined && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((error) => {
    console.error(error instanceof Error ? error.message : error)
    process.exitCode = 1
  })
}

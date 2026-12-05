import { spawnSync } from 'node:child_process'
import { rmSync } from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

import { verifyReleaseArtifact } from './artifact.mjs'
import { rootDir } from './release-config.mjs'
import { runPreflight } from './preflight.mjs'

function run(command, args, options = {}) {
  const result = spawnSync(command, args, {
    cwd: rootDir,
    env: process.env,
    ...options,
    stdio: 'inherit',
  })
  if (result.error !== undefined) {
    throw result.error
  }
  if (result.status !== 0) {
    throw new Error(`${command} ${args.join(' ')} failed with exit code ${result.status}.`)
  }
}

export async function buildRelease({ allowDirty = false } = {}) {
  await runPreflight({ allowDirty })

  rmSync(path.join(rootDir, '.release', 'weapp', 'upload-result.json'), { force: true })
  rmSync(path.join(rootDir, '.release', 'weapp', 'quality-report.json'), { force: true })
  rmSync(path.join(rootDir, '.release', 'weapp', 'preview.png'), { force: true })
  rmSync(path.join(rootDir, '.release', 'weapp', 'compiled-result.zip'), { force: true })
  rmSync(path.join(rootDir, '.release', 'weapp', 'release-manifest.json'), { force: true })

  run(process.execPath, ['scripts/clean.mjs', '.cache', '.temp', '.swc'])
  run(process.execPath, ['scripts/clean.mjs', 'dist/weapp'])
  const pnpmScript = process.env.npm_execpath
  if (pnpmScript !== undefined && process.env.npm_execpath.endsWith('.cjs')) {
    run(process.execPath, [
      pnpmScript,
      'exec',
      'taro',
      'build',
      '--type',
      'weapp',
      '--mode',
      'release',
    ])
  } else {
    const pnpm = process.platform === 'win32' ? 'pnpm.cmd' : 'pnpm'
    run(pnpm, ['exec', 'taro', 'build', '--type', 'weapp', '--mode', 'release'], {
      shell: process.platform === 'win32',
    })
  }

  return verifyReleaseArtifact({
    allowDirty,
    explicitVersion: process.env.RELEASE_VERSION,
  })
}

async function main() {
  const manifest = await buildRelease({
    allowDirty: process.argv.includes('--allow-dirty'),
  })
  console.log(`Release build ready: ${manifest.version} (${manifest.artifact.sha256})`)
}

if (process.argv[1] !== undefined && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((error) => {
    console.error(error instanceof Error ? error.message : error)
    process.exitCode = 1
  })
}

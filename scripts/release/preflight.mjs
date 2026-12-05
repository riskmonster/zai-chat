import { existsSync } from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

import {
  loadReleaseSettings,
  readGitMetadata,
  ReleaseConfigurationError,
  rootDir,
} from './release-config.mjs'

function hasFlag(name) {
  return process.argv.includes(name)
}

async function assertBackendHealth(apiOrigin) {
  const healthUrl = new URL('/api/v1/health', apiOrigin)
  let response
  try {
    response = await fetch(healthUrl, {
      headers: { accept: 'application/json' },
      signal: AbortSignal.timeout(10_000),
    })
  } catch (error) {
    throw new ReleaseConfigurationError(`Backend health check failed for ${healthUrl}: ${error}`)
  }

  if (!response.ok) {
    throw new ReleaseConfigurationError(
      `Backend health check returned ${response.status} for ${healthUrl}.`,
    )
  }
}

export async function runPreflight({ allowDirty = false, checkBackend = false } = {}) {
  const settings = loadReleaseSettings()
  const git = readGitMetadata()

  if (git.dirty && !allowDirty) {
    throw new ReleaseConfigurationError(
      'Release requires a clean Git worktree. Commit changes or preview locally with --allow-dirty.',
    )
  }

  const nodeVersion = process.versions.node
  const [major] = nodeVersion.split('.').map(Number)
  if (major < 22) {
    throw new ReleaseConfigurationError(`Node.js 22 or newer is required; found ${nodeVersion}.`)
  }

  if (!existsSync(path.join(rootDir, 'node_modules', 'miniprogram-ci'))) {
    throw new ReleaseConfigurationError(
      'miniprogram-ci is not installed. Run pnpm install before releasing.',
    )
  }

  if (checkBackend) {
    await assertBackendHealth(settings.apiOrigin)
  }

  return {
    appId: settings.appId,
    apiOrigin: settings.apiOrigin,
    branch: git.branch,
    commit: git.commit,
    dirty: git.dirty,
  }
}

async function main() {
  const result = await runPreflight({
    allowDirty: hasFlag('--allow-dirty'),
    checkBackend: hasFlag('--check-backend'),
  })
  console.log(
    JSON.stringify(
      {
        status: 'ok',
        ...result,
      },
      null,
      2,
    ),
  )
}

if (process.argv[1] !== undefined && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((error) => {
    console.error(error instanceof Error ? error.message : error)
    process.exitCode = 1
  })
}

import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { setDefaultResultOrder } from 'node:dns'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

import miniprogramCi from 'miniprogram-ci'

import {
  loadReleaseSettings,
  manifestPath,
  parseBoolean,
  releaseDir,
  ReleaseConfigurationError,
  rootDir,
  validateAppId,
} from './release-config.mjs'
import { verifyReleaseArtifact } from './artifact.mjs'

setDefaultResultOrder('ipv4first')

function parseRobot(value) {
  const robot = Number.parseInt(value ?? '1', 10)
  if (!Number.isInteger(robot) || robot < 1 || robot > 30) {
    throw new ReleaseConfigurationError('WECHAT_CI_ROBOT must be an integer from 1 to 30.')
  }
  return robot
}

function parseThreads(value) {
  const threads = Number.parseInt(value ?? '4', 10)
  if (!Number.isInteger(threads) || threads < 0 || threads > 32) {
    throw new ReleaseConfigurationError('WECHAT_CI_THREADS must be an integer from 0 to 32.')
  }
  return threads
}

function runtimeValue(runtimeEnv, key) {
  return process.env[key] ?? runtimeEnv[key]
}

function readManifest() {
  if (!existsSync(manifestPath)) {
    throw new ReleaseConfigurationError('Release manifest is missing. Run the release build first.')
  }
  return JSON.parse(readFileSync(manifestPath, 'utf8'))
}

function readPrivateKey(runtimeEnv) {
  const inlineKey = process.env.WECHAT_CI_PRIVATE_KEY
  if (typeof inlineKey === 'string' && inlineKey.trim().length > 0) {
    return inlineKey
  }

  const keyPath = runtimeValue(runtimeEnv, 'WECHAT_CI_PRIVATE_KEY_PATH')
  if (typeof keyPath !== 'string' || keyPath.trim().length === 0) {
    throw new ReleaseConfigurationError(
      'Set WECHAT_CI_PRIVATE_KEY or WECHAT_CI_PRIVATE_KEY_PATH before preview/upload.',
    )
  }

  const resolvedPath = path.isAbsolute(keyPath) ? keyPath : path.resolve(rootDir, keyPath)
  if (!existsSync(resolvedPath)) {
    throw new ReleaseConfigurationError(`WeChat CI private key does not exist: ${resolvedPath}`)
  }
  return readFileSync(resolvedPath, 'utf8')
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

function assertQualityReport(report) {
  if (!Array.isArray(report)) {
    return
  }
  const blockingChecks = report.filter(
    (check) => check.success === false && check.name === 'PACKAGE_SIZE_LIMIT',
  )
  if (blockingChecks.length === 0) {
    const advisoryChecks = report.filter(
      (check) => check.success === false && check.name !== 'PACKAGE_SIZE_LIMIT',
    )
    if (advisoryChecks.length > 0) {
      console.warn(
        `WeChat code quality advisories: ${advisoryChecks.map((check) => check.name).join(', ')}`,
      )
    }
    return
  }
  const failedNames = blockingChecks.map((check) => check.name).join(', ')
  throw new ReleaseConfigurationError(`WeChat code quality checks failed: ${failedNames}`)
}

export async function validateWechatCiPrerequisites({
  dryRun = false,
  skipHealthCheck = false,
} = {}) {
  const settings = loadReleaseSettings()
  parseRobot(runtimeValue(settings.runtimeEnv, 'WECHAT_CI_ROBOT'))
  parseThreads(runtimeValue(settings.runtimeEnv, 'WECHAT_CI_THREADS'))
  if (!dryRun) {
    readPrivateKey(settings.runtimeEnv)
  }
  if (!skipHealthCheck) {
    await assertBackendHealth(settings.apiOrigin)
  }
}

export async function runWechatCi({
  mode,
  dryRun = false,
  skipHealthCheck = false,
  allowDirty = false,
} = {}) {
  if (mode !== 'preview' && mode !== 'upload') {
    throw new ReleaseConfigurationError('WeChat CI mode must be preview or upload.')
  }

  const storedManifest = readManifest()
  const settings = loadReleaseSettings()
  const manifest = verifyReleaseArtifact({
    allowDirty: allowDirty || storedManifest.git.dirty,
    explicitVersion: storedManifest.version,
  })
  if (manifest.artifact.sha256 !== storedManifest.artifact.sha256) {
    throw new ReleaseConfigurationError('Release artifact changed after manifest creation.')
  }

  if (!skipHealthCheck) {
    await assertBackendHealth(manifest.apiOrigin)
  }

  if (dryRun) {
    console.log(
      JSON.stringify(
        {
          status: 'dry-run',
          mode,
          version: manifest.version,
          appId: manifest.appId,
          apiOrigin: manifest.apiOrigin,
          artifactSha256: manifest.artifact.sha256,
        },
        null,
        2,
      ),
    )
    return { mode, version: manifest.version }
  }

  const appId = validateAppId(manifest.appId)
  const privateKey = readPrivateKey(settings.runtimeEnv)
  const robot = parseRobot(runtimeValue(settings.runtimeEnv, 'WECHAT_CI_ROBOT'))
  const threads = parseThreads(runtimeValue(settings.runtimeEnv, 'WECHAT_CI_THREADS'))
  const project = new miniprogramCi.Project({
    appid: appId,
    type: 'miniProgram',
    projectPath: rootDir,
    privateKey,
    ignores: ['.git/**/*', '.release/**/*', 'node_modules/**/*', 'private.*.key', 'tests/**/*'],
  })
  const options = {
    project,
    version: manifest.version,
    desc: manifest.description,
    setting: {
      useProjectConfig: true,
      minify: true,
      minifyJS: true,
      minifyWXML: true,
      minifyWXSS: true,
    },
    robot,
    threads,
    useCOS: manifest.artifact.totalBytes > 5 * 1024 * 1024,
    onProgressUpdate: (progress) => {
      console.log(progress)
    },
  }

  if (
    parseBoolean(runtimeValue(settings.runtimeEnv, 'WECHAT_CI_SKIP_INSPECTION'), false) !== true
  ) {
    const compiledResultPath = path.join(releaseDir, 'compiled-result.zip')
    await miniprogramCi.getCompiledResult(options, compiledResultPath)

    const qualityReport = await miniprogramCi.checkCodeQuality(project)
    writeFileSync(
      path.join(releaseDir, 'quality-report.json'),
      `${JSON.stringify(qualityReport, null, 2)}\n`,
      'utf8',
    )
    assertQualityReport(qualityReport)
  }

  if (mode === 'preview') {
    const qrcodeOutputDest = path.join(releaseDir, 'preview.png')
    const result = await miniprogramCi.preview({
      ...options,
      qrcodeFormat: 'image',
      qrcodeOutputDest,
    })
    writeFileSync(
      path.join(releaseDir, 'preview-result.json'),
      `${JSON.stringify(result, null, 2)}\n`,
      'utf8',
    )
    console.log(`Preview QR code written to ${qrcodeOutputDest}`)
    return result
  }

  const result = await miniprogramCi.upload(options)
  const uploadRecord = {
    ...result,
    uploadedAt: new Date().toISOString(),
    appId,
    robot,
    version: manifest.version,
    artifactSha256: manifest.artifact.sha256,
  }
  writeFileSync(
    path.join(releaseDir, 'upload-result.json'),
    `${JSON.stringify(uploadRecord, null, 2)}\n`,
    'utf8',
  )

  if (parseBoolean(runtimeValue(settings.runtimeEnv, 'WECHAT_CI_FETCH_SOURCE_MAP'), false)) {
    await miniprogramCi.getDevSourceMap({
      project,
      robot,
      sourceMapSavePath: path.join(releaseDir, 'sourcemap.zip'),
    })
  }

  console.log(
    JSON.stringify(
      {
        status: 'uploaded',
        version: manifest.version,
        appId,
        robot,
        subPackageInfo: result.subPackageInfo,
      },
      null,
      2,
    ),
  )
  return result
}

async function main() {
  const mode = process.argv[2]
  const result = await runWechatCi({
    mode,
    dryRun: process.argv.includes('--dry-run'),
    skipHealthCheck:
      process.argv.includes('--skip-health-check') ||
      parseBoolean(process.env.WECHAT_CI_SKIP_HEALTH_CHECK, false),
    allowDirty: process.argv.includes('--allow-dirty'),
  })
  return result
}

if (process.argv[1] !== undefined && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((error) => {
    console.error(error instanceof Error ? error.message : error)
    process.exitCode = 1
  })
}

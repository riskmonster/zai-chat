import { execFileSync, spawnSync } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

import {
  distDir,
  loadReleaseRuntimeEnv,
  loadReleaseSettings,
  manifestPath,
  readGitMetadata,
  readProjectConfig,
  releaseDir,
  ReleaseConfigurationError,
  rootDir,
  validateAppId,
} from './release-config.mjs'
import { buildRelease } from './build.mjs'
import { runWechatCi, validateWechatCiPrerequisites } from './wechat-ci.mjs'

const stagePath = path.join(releaseDir, 'release-stage.json')
const reviewPacketPath = path.join(releaseDir, 'review-packet.md')
const uploadResultPath = path.join(releaseDir, 'upload-result.json')
const previewResultPath = path.join(releaseDir, 'preview-result.json')
const stageOrder = [
  'prepared',
  'built',
  'preview-generated',
  'uploaded',
  'experience-verified',
  'submitted',
  'approved',
  'rejected',
  'released',
  'rolled-back',
]

function hasFlag(name) {
  return process.argv.includes(name)
}

function isPathInside(parent, child) {
  const relative = path.relative(parent, child)
  return relative !== '' && !relative.startsWith('..') && !path.isAbsolute(relative)
}

function findPrivateKeyFiles(directory) {
  const ignoredDirectories = new Set([
    '.cache',
    '.git',
    '.mypy_cache',
    '.pytest_cache',
    '.release',
    '.ruff_cache',
    '.venv',
    'dist',
    'node_modules',
  ])
  const result = []
  let entries
  try {
    entries = readdirSync(directory, { withFileTypes: true })
  } catch {
    return result
  }
  for (const entry of entries) {
    if (entry.isDirectory()) {
      if (!ignoredDirectories.has(entry.name)) {
        result.push(...findPrivateKeyFiles(path.join(directory, entry.name)))
      }
      continue
    }
    if (entry.isFile() && /\.key$/i.test(entry.name)) {
      result.push(path.join(directory, entry.name))
    }
  }
  return result
}

function readPrivateKeyStatus(runtimeEnv) {
  const inlineKey = process.env.WECHAT_CI_PRIVATE_KEY
  if (typeof inlineKey === 'string' && inlineKey.trim().length > 0) {
    return {
      source: 'WECHAT_CI_PRIVATE_KEY',
      path: null,
      valid:
        inlineKey.includes('-----BEGIN PRIVATE KEY-----') ||
        inlineKey.includes('-----BEGIN RSA PRIVATE KEY-----'),
    }
  }

  const configuredPath =
    process.env.WECHAT_CI_PRIVATE_KEY_PATH ?? runtimeEnv.WECHAT_CI_PRIVATE_KEY_PATH
  if (typeof configuredPath !== 'string' || configuredPath.trim().length === 0) {
    return { source: 'missing', path: null, valid: false }
  }

  const resolvedPath = path.isAbsolute(configuredPath)
    ? configuredPath
    : path.resolve(rootDir, configuredPath)
  if (!existsSync(resolvedPath) || !statSync(resolvedPath).isFile()) {
    return { source: 'WECHAT_CI_PRIVATE_KEY_PATH', path: resolvedPath, valid: false }
  }
  if (isPathInside(rootDir, resolvedPath)) {
    return { source: 'WECHAT_CI_PRIVATE_KEY_PATH', path: resolvedPath, valid: false }
  }
  const content = readFileSync(resolvedPath, 'utf8')
  return {
    source: 'WECHAT_CI_PRIVATE_KEY_PATH',
    path: resolvedPath,
    valid:
      (content.includes('-----BEGIN PRIVATE KEY-----') ||
        content.includes('-----BEGIN RSA PRIVATE KEY-----')) &&
      (content.includes('-----END PRIVATE KEY-----') ||
        content.includes('-----END RSA PRIVATE KEY-----')),
  }
}

function ghExecutable() {
  const candidates = ['C:\\Program Files\\GitHub CLI\\gh.exe', 'gh']
  return candidates.find((candidate) => candidate === 'gh' || existsSync(candidate)) ?? null
}

function readGitHubToken() {
  if (typeof process.env.GH_TOKEN === 'string' && process.env.GH_TOKEN.length > 0) {
    return process.env.GH_TOKEN
  }
  const result = spawnSync('git', ['credential', 'fill'], {
    cwd: rootDir,
    encoding: 'utf8',
    input: 'protocol=https\nhost=github.com\n\n',
    stdio: ['pipe', 'pipe', 'ignore'],
  })
  if (result.status !== 0) {
    return null
  }
  for (const line of result.stdout.split(/\r?\n/)) {
    if (line.startsWith('password=')) {
      return line.slice('password='.length)
    }
  }
  return null
}

function runGh(args, ghToken) {
  const command = ghExecutable()
  if (command === null) {
    return { ok: false, output: 'GitHub CLI is not installed.' }
  }
  const result = spawnSync(command, args, {
    cwd: rootDir,
    encoding: 'utf8',
    env: ghToken === null ? process.env : { ...process.env, GH_TOKEN: ghToken },
    stdio: ['ignore', 'pipe', 'pipe'],
  })
  return {
    ok: result.status === 0,
    output: result.status === 0 ? result.stdout.trim() : result.stderr.trim(),
  }
}

function verifyGitHubEnvironment() {
  const ghToken = readGitHubToken()
  const auth = runGh(['auth', 'status'], ghToken)
  if (!auth.ok) {
    return {
      authenticated: false,
      error: 'GitHub CLI is not authenticated.',
      secretNames: [],
      variableNames: [],
    }
  }

  const secrets = runGh(
    [
      'secret',
      'list',
      '--env',
      'wechat-release',
      '--repo',
      'riskmonster/zai-chat',
      '--json',
      'name',
    ],
    ghToken,
  )
  const variables = runGh(
    [
      'variable',
      'list',
      '--env',
      'wechat-release',
      '--repo',
      'riskmonster/zai-chat',
      '--json',
      'name',
    ],
    ghToken,
  )
  const secretNames = secrets.ok ? JSON.parse(secrets.output).map((item) => item.name) : []
  const variableNames = variables.ok ? JSON.parse(variables.output).map((item) => item.name) : []
  return {
    authenticated: true,
    error: null,
    secretNames,
    variableNames,
  }
}

async function readEgressIp() {
  try {
    const response = await fetch('https://api.ipify.org?format=json', {
      signal: AbortSignal.timeout(5_000),
    })
    if (!response.ok) {
      return null
    }
    const payload = await response.json()
    return typeof payload.ip === 'string' ? payload.ip : null
  } catch {
    return null
  }
}

async function verifyBackendConfiguration(apiOrigin) {
  const healthUrl = new URL('/api/v1/health', apiOrigin)
  const health = await fetch(healthUrl, {
    headers: { accept: 'application/json' },
    signal: AbortSignal.timeout(10_000),
  })
  if (!health.ok) {
    return { ready: false, reason: `Health endpoint returned ${health.status}.` }
  }

  const loginUrl = new URL('/api/v1/auth/wx-login', apiOrigin)
  const login = await fetch(loginUrl, {
    method: 'POST',
    headers: {
      accept: 'application/json',
      'content-type': 'application/json',
    },
    body: JSON.stringify({ code: 'configuration-probe', privacyVersion: '2026-11' }),
    signal: AbortSignal.timeout(10_000),
  })
  const payload = await login.json()
  if (login.status === 503 && payload.code === 'WECHAT_NOT_CONFIGURED') {
    return { ready: false, reason: 'WeChat login is not configured on the backend.' }
  }
  if (login.status === 503 && payload.code === 'WECHAT_CREDENTIALS_INVALID') {
    return { ready: false, reason: 'WeChat AppID or AppSecret is invalid on the backend.' }
  }
  if (login.status >= 500) {
    return { ready: false, reason: `Login probe returned ${login.status}.` }
  }

  const toolsUrl = new URL('/api/v1/health/tools', apiOrigin)
  const tools = await fetch(toolsUrl, {
    headers: { accept: 'application/json' },
    signal: AbortSignal.timeout(60_000),
  })
  if (!tools.ok) {
    return { ready: false, reason: `Tools probe returned ${tools.status}.` }
  }
  const toolsPayload = await tools.json()
  const toolEntries =
    toolsPayload.tools !== null && typeof toolsPayload.tools === 'object'
      ? Object.entries(toolsPayload.tools)
      : []
  if (toolEntries.length === 0) {
    return { ready: false, reason: 'No tools are configured on the backend.' }
  }
  for (const [toolId, entry] of toolEntries) {
    const status = entry !== null && typeof entry === 'object' ? entry.status : undefined
    // env-driven enable flag: disabled tools are intentionally off, not a blocker
    if (status === 'disabled') {
      continue
    }
    // unconfigured = declared but credentials/deps absent (e.g. optional
    // CINII_APP_ID); the tool degrades via route error_note by design
    if (status === 'unconfigured') {
      console.warn(`release doctor: tool ${toolId} is unconfigured, skipping.`)
      continue
    }
    if (status !== 'ok') {
      const code =
        entry !== null && typeof entry === 'object' && typeof entry.code === 'string'
          ? entry.code
          : 'UNKNOWN'
      return {
        ready: false,
        reason: `Tool ${toolId} is not ready: ${String(code)}.`,
      }
    }
  }
  return { ready: true, reason: null }
}

function readJsonIfExists(filePath) {
  if (!existsSync(filePath)) {
    return null
  }
  return JSON.parse(readFileSync(filePath, 'utf8'))
}

function readStage() {
  const stored = readJsonIfExists(stagePath)
  if (stored !== null && typeof stored.stage === 'string' && stageOrder.includes(stored.stage)) {
    return stored
  }
  if (existsSync(uploadResultPath)) {
    return { stage: 'uploaded', updatedAt: null, note: null }
  }
  if (existsSync(previewResultPath)) {
    return { stage: 'preview-generated', updatedAt: null, note: null }
  }
  if (existsSync(manifestPath)) {
    return { stage: 'built', updatedAt: null, note: null }
  }
  return { stage: 'prepared', updatedAt: null, note: null }
}

function writeStage(stage, note = null) {
  if (!stageOrder.includes(stage)) {
    throw new ReleaseConfigurationError(`Unknown release stage: ${stage}`)
  }
  mkdirSync(releaseDir, { recursive: true })
  const record = {
    stage,
    updatedAt: new Date().toISOString(),
    note,
  }
  writeFileSync(stagePath, `${JSON.stringify(record, null, 2)}\n`, 'utf8')
  return record
}

function nextActionForStage(stage) {
  const nextActions = {
    prepared: '填写生产 API URL，运行 pnpm sop:doctor',
    built: '运行 pnpm sop:preview 或 pnpm sop:upload',
    'preview-generated': '扫码完成真机预览，然后运行 pnpm sop:upload',
    uploaded: '在公众平台设置体验版并验收，然后记录 experience-verified',
    'experience-verified': '在公众平台提交审核，然后记录 submitted',
    submitted: '等待审核结果，记录 approved 或 rejected',
    approved: '在公众平台全量或分阶段发布，然后记录 released',
    rejected: '修复问题后上传新版本，不要重复上传同一错误版本',
    released: '执行线上冒烟和监控；异常时记录 rolled-back',
    'rolled-back': '复盘并创建新的修复版本',
  }
  return nextActions[stage]
}

const reviewFieldKeys = [
  ['RELEASE_REVIEW_CATEGORY_L1', '一级类目'],
  ['RELEASE_REVIEW_CATEGORY_L2', '二级类目'],
  ['RELEASE_REVIEW_CATEGORY_L3', '三级类目'],
  ['RELEASE_REVIEW_PAGE_PATH', '提审页面路径'],
  ['RELEASE_REVIEW_PAGE_TITLE', '页面标题'],
  ['RELEASE_REVIEW_VERSION_DESC', '版本说明'],
  ['RELEASE_REVIEW_UGC_SCENE', 'UGC 场景'],
  ['RELEASE_REVIEW_UGC_SAFETY', 'UGC 内容安全机制'],
  ['RELEASE_REVIEW_PRIVACY_VERSION', '用户隐私保护指引版本'],
  ['RELEASE_REVIEW_EVIDENCE_PATHS', '截图/录屏文件路径'],
  ['RELEASE_REVIEW_TEST_ACCOUNT', '测试账号或测试路径'],
]

function reviewField(runtimeEnv, key) {
  const value = process.env[key] ?? runtimeEnv[key]
  return typeof value === 'string' && value.trim().length > 0 ? value.trim() : '待填写'
}

function generateReviewPacket() {
  const manifest = readJsonIfExists(manifestPath)
  if (manifest === null) {
    throw new ReleaseConfigurationError('Release manifest is missing. Build or upload first.')
  }
  const upload = readJsonIfExists(uploadResultPath)
  const runtimeEnv = loadReleaseRuntimeEnv()
  const reviewLines = reviewFieldKeys.map(
    ([key, label]) => `- ${label}：${reviewField(runtimeEnv, key)}`,
  )
  const lines = [
    '# 微信小程序提审材料',
    '',
    `- AppID：${manifest.appId}`,
    `- 版本号：${manifest.version}`,
    `- Git commit：${manifest.git.commit}`,
    `- API origin：${manifest.apiOrigin}`,
    `- 产物 SHA256：${manifest.artifact.sha256}`,
    `- 上传 robot：${upload?.robot ?? '待上传'}`,
    `- 上传时间：${upload?.uploadedAt ?? '待上传'}`,
    '',
    '## 提审填写项',
    '',
    '以下字段由 `.env.release.local` 的 `RELEASE_REVIEW_*` 变量自动填充，缺失项标记为待填写：',
    '',
    ...reviewLines,
    '',
    '## 必验项',
    '',
    '- [ ] 体验版扫码登录成功',
    '- [ ] 消息发送和历史回读成功',
    '- [ ] SSE 与断线恢复成功',
    '- [ ] 合法域名、隐私授权和内容安全说明已配置',
    '- [ ] 自定义 tabbar、Taroify、输入区和安全区可见',
    '- [ ] Console 无新增错误，Network 无非法域名和阻断错误',
    '',
  ]
  const content = lines.join('\n')
  writeFileSync(reviewPacketPath, content, 'utf8')
  return reviewPacketPath
}

export async function runDoctor({ skipBackendCheck = false } = {}) {
  const runtimeEnv = loadReleaseRuntimeEnv()
  const blockers = []
  const warnings = []
  let settings = null

  try {
    settings = loadReleaseSettings()
  } catch (error) {
    blockers.push(error instanceof Error ? error.message : String(error))
  }

  const git = readGitMetadata()
  if (git.dirty) {
    blockers.push('Git worktree is dirty. Commit changes before upload.')
  }

  const projectConfig = readProjectConfig()
  try {
    validateAppId(projectConfig.appid ?? '')
  } catch (error) {
    blockers.push(error instanceof Error ? error.message : String(error))
  }

  const privateKey = readPrivateKeyStatus(runtimeEnv)
  if (!privateKey.valid) {
    blockers.push('WeChat CI private key is missing, invalid, or stored inside the repository.')
  }
  if (privateKey.path !== null && isPathInside(rootDir, privateKey.path)) {
    blockers.push('WeChat CI private key must be outside the repository.')
  }

  const repositoryKeyFiles = findPrivateKeyFiles(rootDir)
  if (repositoryKeyFiles.length > 0) {
    blockers.push(`Repository contains key files: ${repositoryKeyFiles.join(', ')}`)
  }

  if (!existsSync(distDir)) {
    warnings.push('dist/weapp is missing; the release build has not been generated yet.')
  }
  if (!existsSync(path.join(rootDir, 'node_modules', 'miniprogram-ci'))) {
    blockers.push('miniprogram-ci is not installed.')
  }

  if (settings !== null && !skipBackendCheck) {
    try {
      const backend = await verifyBackendConfiguration(settings.apiOrigin)
      if (!backend.ready) {
        blockers.push(backend.reason)
      }
    } catch (error) {
      blockers.push(
        `Backend readiness check failed: ${error instanceof Error ? error.message : String(error)}`,
      )
    }
  }

  const gitHub = verifyGitHubEnvironment()
  if (!gitHub.authenticated) {
    warnings.push('GitHub CLI is not authenticated; remote Environment checks were skipped.')
  } else {
    if (!gitHub.secretNames.includes('WECHAT_CI_PRIVATE_KEY')) {
      blockers.push('GitHub Environment secret WECHAT_CI_PRIVATE_KEY is missing.')
    }
    for (const variableName of [
      'WECHAT_APP_ID',
      'TARO_APP_API_BASE_URL',
      'WECHAT_CI_ROBOT',
      'WECHAT_CI_THREADS',
    ]) {
      if (!gitHub.variableNames.includes(variableName)) {
        warnings.push(`GitHub Environment variable ${variableName} is missing.`)
      }
    }
  }

  const egressIp = await readEgressIp()
  if (egressIp === null) {
    warnings.push('Unable to determine the current public egress IP.')
  }

  return {
    appId: projectConfig.appid ?? null,
    apiOrigin: settings?.apiOrigin ?? null,
    blockers,
    warnings,
    privateKey: {
      source: privateKey.source,
      path: privateKey.path,
      valid: privateKey.valid,
    },
    git,
    githubEnvironment: gitHub,
    egressIp,
    stage: readStage(),
  }
}

const qualityGateSteps = ['format:check', 'contract:check', 'typecheck', 'lint', 'test:run']

function runQualityGate(scriptName) {
  const pnpm = process.platform === 'win32' ? 'pnpm.cmd' : 'pnpm'
  const result = spawnSync(pnpm, [scriptName], {
    cwd: rootDir,
    env: process.env,
    shell: process.platform === 'win32',
    stdio: 'inherit',
  })
  if (result.error !== undefined) {
    throw result.error
  }
  if (result.status !== 0) {
    throw new ReleaseConfigurationError(
      `Release quality gate "pnpm ${scriptName}" failed with exit code ${result.status}.`,
    )
  }
}

function runQualityGates() {
  for (const scriptName of qualityGateSteps) {
    console.log(`\n=== release gate: pnpm ${scriptName} ===`)
    runQualityGate(scriptName)
  }
}

export async function runSop({
  command,
  allowDirty = false,
  skipHealthCheck = false,
  dryRun = false,
  note = null,
}) {
  if (command === 'all') {
    if (!dryRun) {
      runQualityGates()
    }
    command = 'upload'
  }
  if (command === 'doctor') {
    return runDoctor()
  }
  if (command === 'status') {
    const stage = readStage()
    return {
      ...stage,
      nextAction: nextActionForStage(stage.stage),
      manifest: readJsonIfExists(manifestPath),
      upload: readJsonIfExists(uploadResultPath),
      reviewPacket: existsSync(reviewPacketPath) ? reviewPacketPath : null,
    }
  }
  if (command === 'stage') {
    const stage = process.argv
      .slice(3)
      .find((argument) => argument !== '--' && !argument.startsWith('--'))
    if (stage === undefined) {
      throw new ReleaseConfigurationError('Usage: pnpm sop:stage -- <stage> --note "details"')
    }
    return writeStage(stage, note)
  }
  if (command === 'packet') {
    return { path: generateReviewPacket() }
  }
  if (command !== 'preview' && command !== 'upload') {
    throw new ReleaseConfigurationError(
      'Usage: node ./scripts/release/sop.mjs <all|doctor|preview|upload|status|stage|packet>',
    )
  }

  if (!dryRun) {
    const doctor = await runDoctor({ skipBackendCheck: skipHealthCheck })
    const blockers = doctor.blockers.filter(
      (message) =>
        !(allowDirty && message === 'Git worktree is dirty. Commit changes before upload.'),
    )
    if (blockers.length > 0) {
      throw new ReleaseConfigurationError(`Release doctor failed: ${blockers.join('; ')}`)
    }
  }

  await validateWechatCiPrerequisites({ dryRun, skipHealthCheck })
  writeStage('prepared')
  await buildRelease({ allowDirty })
  writeStage('built')
  const result = await runWechatCi({
    mode: command,
    dryRun,
    skipHealthCheck: true,
    allowDirty,
  })
  const stage = dryRun ? 'built' : command === 'preview' ? 'preview-generated' : 'uploaded'
  writeStage(stage)

  let packetPath = null
  if (command === 'upload' && !dryRun) {
    packetPath = generateReviewPacket()
  }
  return { result, stage: readStage(), packetPath }
}

function parseNote() {
  const index = process.argv.indexOf('--note')
  return index >= 0 && process.argv[index + 1] !== undefined ? process.argv[index + 1] : null
}

async function main() {
  const command = process.argv[2]
  const result = await runSop({
    command,
    allowDirty: hasFlag('--allow-dirty'),
    skipHealthCheck: hasFlag('--skip-health-check'),
    dryRun: hasFlag('--dry-run'),
    note: parseNote(),
  })
  console.log(JSON.stringify(result, null, 2))
}

if (process.argv[1] !== undefined && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main()
    .catch((error) => {
      console.error(error instanceof Error ? error.message : error)
      process.exitCode = 1
    })
    .finally(() => {
      // miniprogram-ci keeps handles (http agents/child processes) open after
      // upload resolves; the CLI result is already printed, so exit explicitly.
      process.exit(process.exitCode ?? 0)
    })
}

import { spawnSync } from 'node:child_process'
import { readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const scriptDir = path.dirname(fileURLToPath(import.meta.url))
const rootDir = path.resolve(scriptDir, '..')

const production = JSON.parse(readFileSync(path.join(rootDir, 'deploy', 'production.json'), 'utf8'))

const sshTarget = `${production.ssh.user}@${production.publicIp}`
const sshPort = production.ssh.port ?? 22
const identityFile = production.ssh.identityFile
const deployDirectory = production.deployDirectory

const syncExcludes = [
  'backend/.env',
  'backend/.venv',
  'backend/.venv/*',
  'backend/.pytest_cache',
  'backend/.pytest_cache/*',
  'backend/.ruff_cache',
  'backend/.ruff_cache/*',
  'backend/.mypy_cache',
  'backend/.mypy_cache/*',
  '*/__pycache__',
  '*.pyc',
  'deploy/backend.env.production',
  'deploy/production.local.json',
  'backend/config/tools/*.local.yaml',
  // 语料库不随代码包传输：由 corpus-sync 服务按 manifest 从对象存储物化。
  'backend/shared_documents',
  'backend/shared_documents/*',
  '*/.venv',
]

const backendRootExcludes = new Set([
  '.env',
  '.mypy_cache',
  '.pytest_cache',
  '.ruff_cache',
  '.venv',
  '__pycache__',
  'shared_documents',
])

const backendTarPaths = readdirSync(path.join(rootDir, 'backend'), { withFileTypes: true })
  .map((entry) => entry.name)
  .filter((name) => !backendRootExcludes.has(name))
  .sort()
  .map((name) => `backend/${name}`)

const tarArgs = [
  '-czf',
  '-',
  ...syncExcludes.flatMap((pattern) => ['--exclude', pattern]),
  '-C',
  rootDir,
  ...backendTarPaths,
  'deploy',
]

const sshBaseArgs = [
  '-i',
  identityFile,
  '-p',
  String(sshPort),
  '-o',
  'BatchMode=yes',
  '-o',
  'ConnectTimeout=10',
  '-o',
  'StrictHostKeyChecking=accept-new',
]

const COMPOSE_TIMEOUT_SECONDS = 2700
const SSH_TIMEOUT_MS = (COMPOSE_TIMEOUT_SECONDS + 120) * 1000

function runOrThrow(command, args, options = {}) {
  const result = spawnSync(command, args, {
    cwd: rootDir,
    stdio: 'inherit',
    timeout: SSH_TIMEOUT_MS,
    ...options,
  })
  if (result.error !== undefined) {
    throw result.error
  }
  if (result.status !== 0) {
    throw new Error(`${command} ${args.join(' ')} failed with exit code ${result.status}.`)
  }
}

function remoteMirrorSyncCommand() {
  return [
    'set -eu',
    `stage_dir="$(mktemp -d '${deployDirectory}/.deploy-stage.XXXXXX')"`,
    'cleanup() { rm -rf -- "$stage_dir"; }',
    'trap cleanup EXIT',
    'tar -xzf - -C "$stage_dir" --no-same-owner',
    'for item in .env .mypy_cache .pytest_cache .ruff_cache .venv shared_documents; do',
    `  if [ -e "${deployDirectory}/backend/$item" ] || [ -L "${deployDirectory}/backend/$item" ]; then`,
    `    mv "${deployDirectory}/backend/$item" "$stage_dir/backend/$item"`,
    '  fi',
    'done',
    `for path in "${deployDirectory}"/deploy/backend.env.production* "${deployDirectory}"/deploy/production.local.json; do`,
    '  if [ -e "$path" ] || [ -L "$path" ]; then',
    '    mv "$path" "$stage_dir/deploy/"',
    '  fi',
    'done',
    `rm -rf -- "${deployDirectory}/backend" "${deployDirectory}/deploy"`,
    `mv "$stage_dir/backend" "${deployDirectory}/backend"`,
    `mv "$stage_dir/deploy" "${deployDirectory}/deploy"`,
    'trap - EXIT',
    'rm -rf -- "$stage_dir"',
  ].join('\n')
}

function syncCode() {
  const tar = spawnSync('tar', tarArgs, {
    cwd: rootDir,
    stdio: ['ignore', 'pipe', 'inherit'],
    maxBuffer: 1024 * 1024 * 1024,
  })
  if (tar.error !== undefined) {
    throw tar.error
  }
  if (tar.status !== 0) {
    throw new Error(`tar pack failed with exit code ${tar.status}.`)
  }

  const ssh = spawnSync('ssh', [...sshBaseArgs, sshTarget, remoteMirrorSyncCommand()], {
    cwd: rootDir,
    input: tar.stdout,
    stdio: ['pipe', 'inherit', 'inherit'],
  })
  if (ssh.error !== undefined) {
    throw ssh.error
  }
  if (ssh.status !== 0) {
    throw new Error(`ssh sync failed with exit code ${ssh.status}.`)
  }
  console.log(`Synced backend/ and deploy/ to ${sshTarget}:${deployDirectory}`)
}

function remote(command) {
  runOrThrow('ssh', [...sshBaseArgs, sshTarget, command])
}

function remoteBestEffort(command, label) {
  const result = spawnSync('ssh', [...sshBaseArgs, sshTarget, command], {
    cwd: rootDir,
    stdio: 'inherit',
    timeout: 120_000,
  })
  if (result.status !== 0) {
    console.warn(`${label} failed (non-fatal, exit ${result.status ?? 'timeout'})`)
  }
}

function killStaleCompose() {
  // [d]ocker avoids the pattern matching this ssh command's own cmdline.
  remote(`pkill -f '[d]ocker compose' || true`)
}

function cleanupRemote() {
  remoteBestEffort(
    'docker image prune -f; docker container prune -f; docker builder prune -af --filter until=24h',
    'Remote cleanup',
  )
}

async function waitForHealth(retries = 30) {
  const healthUrl = `${production.publicApi.origin}${production.publicApi.healthPath}`
  for (let attempt = 1; attempt <= retries; attempt += 1) {
    try {
      const response = await fetch(healthUrl, {
        headers: { accept: 'application/json' },
        signal: AbortSignal.timeout(5_000),
      })
      if (response.ok) {
        console.log(`Backend healthy: ${healthUrl}`)
        return
      }
      console.log(`Health check attempt ${attempt}/${retries}: HTTP ${response.status}`)
    } catch (error) {
      console.log(
        `Health check attempt ${attempt}/${retries}: ${error instanceof Error ? error.message : error}`,
      )
    }
    await new Promise((resolve) => setTimeout(resolve, 10_000))
  }
  throw new Error(`Backend did not become healthy at ${healthUrl}.`)
}

async function main() {
  const args = process.argv.slice(2)
  const skipBuild = args.includes('--sync-only')
  const skipHealth = args.includes('--skip-health')
  const skipCorpusSync = args.includes('--skip-corpus-sync')

  syncCode()

  if (!skipBuild) {
    killStaleCompose()
    const compose =
      'docker compose --env-file deploy/backend.env.production -f deploy/docker-compose.production.yml'
    // 先构建镜像并物化语料卷（manifest 增量下载），再启动 api/worker。
    // corpus-sync 属于 corpus-tools profile，`compose build` 不会构建它；
    // 必须靠 `run --build` 保证同步容器跑的是本次部署的最新代码。
    const corpusSync = skipCorpusSync
      ? ''
      : ` && timeout ${COMPOSE_TIMEOUT_SECONDS}s ${compose} run --rm --build corpus-sync`
    remote(
      `cd ${deployDirectory} && ${compose} build${corpusSync} && timeout ${COMPOSE_TIMEOUT_SECONDS}s ${compose} up -d`,
    )
  }

  if (!skipHealth) {
    await waitForHealth()
    cleanupRemote()
  }
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : error)
  process.exitCode = 1
})

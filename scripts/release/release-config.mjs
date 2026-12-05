import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync } from 'node:fs'
import { isIP } from 'node:net'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { dotenvParse } from '@tarojs/helper'

const scriptDir = path.dirname(fileURLToPath(import.meta.url))
export const rootDir = path.resolve(scriptDir, '..', '..')
export const releaseDir = path.join(rootDir, '.release', 'weapp')
export const distDir = path.join(rootDir, 'dist', 'weapp')
export const manifestPath = path.join(releaseDir, 'release-manifest.json')

export class ReleaseConfigurationError extends Error {
  constructor(message) {
    super(message)
    this.name = 'ReleaseConfigurationError'
  }
}

function assert(condition, message) {
  if (!condition) {
    throw new ReleaseConfigurationError(message)
  }
}

function stripIpv6Brackets(hostname) {
  return hostname.startsWith('[') && hostname.endsWith(']') ? hostname.slice(1, -1) : hostname
}

function parseIpv4(hostname) {
  const parts = hostname.split('.').map((part) => Number.parseInt(part, 10))
  return parts.length === 4 &&
    parts.every((part) => Number.isInteger(part) && part >= 0 && part <= 255)
    ? parts
    : null
}

function isPrivateIpv4(hostname) {
  const parts = parseIpv4(hostname)
  if (parts === null) {
    return false
  }
  const [first, second] = parts
  return (
    first === 0 ||
    first === 10 ||
    first === 127 ||
    (first === 169 && second === 254) ||
    (first === 172 && second >= 16 && second <= 31) ||
    (first === 192 && second === 168) ||
    (first === 100 && second >= 64 && second <= 127)
  )
}

function isPrivateIpv6(hostname) {
  const normalized = stripIpv6Brackets(hostname).toLowerCase()
  return (
    normalized === '::' ||
    normalized === '::1' ||
    normalized.startsWith('fc') ||
    normalized.startsWith('fd') ||
    normalized.startsWith('fe8') ||
    normalized.startsWith('fe9') ||
    normalized.startsWith('fea') ||
    normalized.startsWith('feb') ||
    normalized.startsWith('::ffff:127.') ||
    normalized.startsWith('::ffff:10.') ||
    normalized.startsWith('::ffff:192.168.')
  )
}

export function isPrivateHost(hostname) {
  const normalized = stripIpv6Brackets(hostname).toLowerCase()
  const family = isIP(normalized)
  if (family === 4) {
    return isPrivateIpv4(normalized)
  }
  if (family === 6) {
    return isPrivateIpv6(normalized)
  }
  return false
}

export function isPlaceholderHost(hostname) {
  const normalized = stripIpv6Brackets(hostname).toLowerCase()
  return (
    (isIP(normalized) === 0 && !normalized.includes('.')) ||
    normalized === 'localhost' ||
    normalized.endsWith('.localhost') ||
    normalized.endsWith('.local') ||
    normalized.endsWith('.test') ||
    normalized.endsWith('.invalid') ||
    normalized.endsWith('.example') ||
    normalized.endsWith('.example.com') ||
    normalized.endsWith('.your-domain.com') ||
    normalized.includes('example') ||
    normalized.includes('your-domain') ||
    normalized.includes('your_domain') ||
    normalized.includes('changeme')
  )
}

export function validateReleaseApiUrl(value) {
  assert(typeof value === 'string' && value.trim().length > 0, 'TARO_APP_API_BASE_URL is required.')

  let parsed
  try {
    parsed = new URL(value.trim())
  } catch {
    throw new ReleaseConfigurationError(`TARO_APP_API_BASE_URL is not a valid URL: ${value}`)
  }

  assert(parsed.protocol === 'https:', 'TARO_APP_API_BASE_URL must use HTTPS.')
  assert(parsed.username === '' && parsed.password === '', 'API URL must not contain credentials.')
  assert(parsed.search === '' && parsed.hash === '', 'API URL must not contain a query or hash.')
  assert(
    parsed.pathname === '/' || parsed.pathname === '',
    'API URL must be an origin without a path.',
  )
  assert(parsed.port === '' || parsed.port === '443', 'API URL must use the default HTTPS port.')
  assert(!isPrivateHost(parsed.hostname), 'API URL must not use a loopback or private IP address.')
  assert(!isPlaceholderHost(parsed.hostname), 'API URL must not use a placeholder hostname.')

  return parsed.origin
}

export function validateAppId(value) {
  assert(/^wx[a-f0-9]{16}$/i.test(value), `Invalid WeChat AppID: ${value}`)
  return value
}

export function normalizeMiniprogramRoot(value) {
  return value.replaceAll('\\', '/').replace(/^\.\//, '').replace(/\/$/, '')
}

export function loadTaroReleaseEnv(baseDir = rootDir) {
  return dotenvParse(baseDir, ['TARO_APP_'], 'release')
}

function unquote(value) {
  if (
    value.length >= 2 &&
    ((value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'")))
  ) {
    return value.slice(1, -1)
  }
  return value
}

export function loadReleaseRuntimeEnv(baseDir = rootDir) {
  const values = {}
  for (const fileName of ['.env', '.env.local', '.env.release', '.env.release.local']) {
    const envPath = path.join(baseDir, fileName)
    if (!existsSync(envPath)) {
      continue
    }
    for (const rawLine of readFileSync(envPath, 'utf8').split(/\r?\n/)) {
      const line = rawLine.trim()
      if (line.length === 0 || line.startsWith('#')) {
        continue
      }
      const match = /^(?:export\s+)?([A-Z0-9_]+)=(.*)$/i.exec(line)
      if (match !== null) {
        values[match[1]] = unquote(match[2].trim())
      }
    }
  }
  return values
}

export function readProjectConfig(baseDir = rootDir) {
  const configPath = path.join(baseDir, 'project.config.json')
  assert(existsSync(configPath), `Missing project.config.json at ${configPath}`)
  let config
  try {
    config = JSON.parse(readFileSync(configPath, 'utf8'))
  } catch {
    throw new ReleaseConfigurationError(`Invalid project.config.json at ${configPath}`)
  }
  assert(
    typeof config === 'object' && config !== null,
    'project.config.json must contain an object.',
  )
  return config
}

export function loadReleaseSettings(baseDir = rootDir) {
  const env = loadTaroReleaseEnv(baseDir)
  const projectConfig = readProjectConfig(baseDir)
  assert(
    typeof env.TARO_APP_ID === 'string' && env.TARO_APP_ID.length > 0,
    'Release environment requires TARO_APP_ID. Copy .env.release.example to .env.release.local.',
  )
  assert(
    typeof env.TARO_APP_API_BASE_URL === 'string' && env.TARO_APP_API_BASE_URL.length > 0,
    'Release environment requires TARO_APP_API_BASE_URL.',
  )
  const appId = validateAppId(env.TARO_APP_ID ?? '')
  const apiOrigin = validateReleaseApiUrl(env.TARO_APP_API_BASE_URL)
  const projectAppId = validateAppId(projectConfig.appid ?? '')

  assert(appId === projectAppId, 'TARO_APP_ID must match project.config.json appid.')

  const miniprogramRoot = projectConfig.miniprogramRoot
  assert(
    typeof miniprogramRoot === 'string' && miniprogramRoot.length > 0,
    'project.config.json must define miniprogramRoot.',
  )
  assert(
    normalizeMiniprogramRoot(miniprogramRoot) === 'dist/weapp',
    'project.config.json miniprogramRoot must point to dist/weapp.',
  )

  return {
    appId,
    apiOrigin,
    miniprogramRoot,
    projectConfig,
    env,
    runtimeEnv: loadReleaseRuntimeEnv(baseDir),
  }
}

export function readPackageVersion(baseDir = rootDir) {
  const packageJson = JSON.parse(readFileSync(path.join(baseDir, 'package.json'), 'utf8'))
  assert(
    typeof packageJson.version === 'string' && packageJson.version.length > 0,
    'package.json must contain a version.',
  )
  return packageJson.version
}

function runGit(args) {
  try {
    return execFileSync('git', args, {
      cwd: rootDir,
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'pipe'],
    }).trim()
  } catch {
    throw new ReleaseConfigurationError(`Unable to run git ${args.join(' ')}.`)
  }
}

export function readGitMetadata() {
  const status = runGit(['status', '--porcelain'])
  return {
    commit: runGit(['rev-parse', 'HEAD']),
    branch: runGit(['branch', '--show-current']) || 'HEAD',
    dirty: status.length > 0,
  }
}

export function createReleaseVersion({ commit, dirty, explicitVersion }) {
  const requested =
    typeof explicitVersion === 'string' && explicitVersion.trim().length > 0
      ? explicitVersion.trim()
      : `${readPackageVersion()}-${commit.slice(0, 8)}${dirty ? '-dirty' : ''}`

  assert(requested.length <= 64, 'Release version must be 64 characters or fewer.')
  assert(
    /^[0-9A-Za-z][0-9A-Za-z._-]*$/.test(requested),
    'Release version contains invalid characters.',
  )
  return requested
}

export function parseBoolean(value, defaultValue) {
  if (value === undefined) {
    return defaultValue
  }
  return ['1', 'true', 'yes', 'on'].includes(value.toLowerCase())
}

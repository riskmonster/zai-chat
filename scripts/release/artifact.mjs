import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'

import {
  createReleaseVersion,
  distDir,
  loadReleaseSettings,
  manifestPath,
  readGitMetadata,
  releaseDir,
  ReleaseConfigurationError,
  rootDir,
  validateAppId,
} from './release-config.mjs'

const forbiddenArtifactNames = ['.env', '.key', '.map', '.pem', '.p12']
const forbiddenContent = [
  'http://127.0.0.1',
  'http://localhost',
  'https://127.0.0.1',
  'https://localhost',
  'api.example.com',
  'api.your-domain.com',
  'WX_APP_SECRET=',
  'JWT_SECRET=',
  'CONTEXT7_API_KEY=',
  'BEGIN PRIVATE KEY',
]
const textExtensions = new Set(['.html', '.js', '.json', '.txt', '.wxml', '.wxss', '.wxs'])

function listFiles(directory, prefix = '') {
  const entries = readdirSync(directory, { withFileTypes: true })
  const files = []
  for (const entry of entries) {
    const relativePath = prefix.length > 0 ? `${prefix}/${entry.name}` : entry.name
    const absolutePath = path.join(directory, entry.name)
    if (entry.isDirectory()) {
      files.push(...listFiles(absolutePath, relativePath))
    } else if (entry.isFile()) {
      files.push({ absolutePath, relativePath })
    }
  }
  return files
}

function sha256(content) {
  return createHash('sha256').update(content).digest('hex')
}

function assertArtifactFile(file) {
  const lowerName = file.relativePath.toLowerCase()
  for (const forbiddenName of forbiddenArtifactNames) {
    if (
      path.posix.basename(lowerName) === forbiddenName ||
      lowerName.endsWith(forbiddenName) ||
      path.posix.basename(lowerName).startsWith(`${forbiddenName}.`)
    ) {
      throw new ReleaseConfigurationError(`Forbidden release artifact file: ${file.relativePath}`)
    }
  }

  if (!textExtensions.has(path.extname(lowerName))) {
    return
  }

  const text = readFileSync(file.absolutePath, 'utf8')
  for (const token of forbiddenContent) {
    if (text.includes(token)) {
      throw new ReleaseConfigurationError(
        `Forbidden release content "${token}" found in ${file.relativePath}`,
      )
    }
  }
}

function assertApiOriginIsBundled(files, apiOrigin) {
  const matched = files.some((file) => {
    if (!textExtensions.has(path.extname(file.relativePath.toLowerCase()))) {
      return false
    }
    return readFileSync(file.absolutePath, 'utf8').includes(apiOrigin)
  })
  if (!matched) {
    throw new ReleaseConfigurationError(
      `Release artifact does not contain configured API origin ${apiOrigin}.`,
    )
  }
}

function assertAppJson(appJson) {
  if (!Array.isArray(appJson.pages) || appJson.pages.length === 0) {
    throw new ReleaseConfigurationError('dist/weapp/app.json must define at least one page.')
  }
  for (const pagePath of appJson.pages) {
    if (typeof pagePath !== 'string' || pagePath.length === 0) {
      throw new ReleaseConfigurationError('dist/weapp/app.json contains an invalid page path.')
    }
  }
}

export function verifyReleaseArtifact({ allowDirty = false, explicitVersion } = {}) {
  const settings = loadReleaseSettings()
  const git = readGitMetadata()
  if (git.dirty && !allowDirty) {
    throw new ReleaseConfigurationError(
      'Release artifact verification requires a clean Git worktree.',
    )
  }
  if (!existsSync(distDir)) {
    throw new ReleaseConfigurationError('dist/weapp does not exist. Build before verifying.')
  }

  const generatedProjectPath = path.join(distDir, 'project.config.json')
  const appJsonPath = path.join(distDir, 'app.json')
  if (!existsSync(generatedProjectPath) || !existsSync(appJsonPath)) {
    throw new ReleaseConfigurationError('dist/weapp is missing project.config.json or app.json.')
  }

  const generatedProject = JSON.parse(readFileSync(generatedProjectPath, 'utf8'))
  const appId = validateAppId(generatedProject.appid ?? '')
  if (appId !== settings.appId) {
    throw new ReleaseConfigurationError(
      `Generated project AppID ${appId} does not match release AppID ${settings.appId}.`,
    )
  }

  const appJson = JSON.parse(readFileSync(appJsonPath, 'utf8'))
  assertAppJson(appJson)

  const files = listFiles(distDir)
    .map((file) => {
      const content = readFileSync(file.absolutePath)
      return {
        path: file.relativePath,
        size: statSync(file.absolutePath).size,
        sha256: sha256(content),
      }
    })
    .sort((left, right) => left.path.localeCompare(right.path))

  for (const file of files) {
    assertArtifactFile({
      absolutePath: path.join(distDir, ...file.path.split('/')),
      relativePath: file.path,
    })
  }
  assertApiOriginIsBundled(
    files.map((file) => ({
      absolutePath: path.join(distDir, ...file.path.split('/')),
      relativePath: file.path,
    })),
    settings.apiOrigin,
  )

  const artifactHash = sha256(
    files.map((file) => `${file.path}\0${file.size}\0${file.sha256}`).join('\n'),
  )
  const version = createReleaseVersion({
    commit: git.commit,
    dirty: git.dirty,
    explicitVersion: explicitVersion ?? process.env.RELEASE_VERSION,
  })
  const manifest = {
    schemaVersion: 1,
    createdAt: new Date().toISOString(),
    appId: settings.appId,
    apiOrigin: settings.apiOrigin,
    version,
    description: `Release ${version} from ${git.branch} (${git.commit.slice(0, 8)})`,
    git,
    artifact: {
      path: path.relative(rootDir, distDir).replaceAll('\\', '/'),
      fileCount: files.length,
      totalBytes: files.reduce((sum, file) => sum + file.size, 0),
      sha256: artifactHash,
    },
    files,
  }

  mkdirSync(releaseDir, { recursive: true })
  writeFileSync(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`, 'utf8')
  return manifest
}

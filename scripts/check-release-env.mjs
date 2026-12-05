import { loadReleaseSettings } from './release/release-config.mjs'

try {
  const settings = loadReleaseSettings()
  console.log(`Release configuration check passed: ${settings.apiOrigin}`)
} catch (error) {
  console.error(error instanceof Error ? error.message : error)
  process.exitCode = 1
}

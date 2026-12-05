import { pathToFileURL } from 'node:url'

import { verifyReleaseArtifact } from './artifact.mjs'

async function main() {
  const manifest = verifyReleaseArtifact({
    allowDirty: process.argv.includes('--allow-dirty'),
    explicitVersion: process.env.RELEASE_VERSION,
  })
  console.log(
    JSON.stringify(
      {
        status: 'ok',
        version: manifest.version,
        artifactSha256: manifest.artifact.sha256,
        fileCount: manifest.artifact.fileCount,
        totalBytes: manifest.artifact.totalBytes,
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

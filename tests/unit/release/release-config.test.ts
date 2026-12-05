// @vitest-environment node

import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'

import { describe, expect, it } from 'vitest'

import {
  createReleaseVersion,
  loadReleaseRuntimeEnv,
  loadReleaseSettings,
  validateAppId,
  validateReleaseApiUrl,
} from '../../../scripts/release/release-config.mjs'

const appId = 'wx0b7d4bcc943343c6'

function createFixture(apiOrigin: string): string {
  const directory = mkdtempSync(path.join(tmpdir(), 'release-config-'))
  mkdirSync(directory, { recursive: true })
  writeFileSync(
    path.join(directory, 'project.config.json'),
    JSON.stringify({
      appid: appId,
      miniprogramRoot: './dist/weapp',
    }),
  )
  writeFileSync(
    path.join(directory, '.env.release'),
    [`TARO_APP_ID=${appId}`, 'TARO_APP_API_BASE_URL=https://api.your-domain.com'].join('\n'),
  )
  writeFileSync(
    path.join(directory, '.env.release.local'),
    [`TARO_APP_ID=${appId}`, `TARO_APP_API_BASE_URL=${apiOrigin}`, 'WECHAT_CI_ROBOT=7'].join('\n'),
  )
  return directory
}

describe('release configuration', () => {
  it('accepts a public HTTPS API origin and matching AppID', () => {
    const directory = createFixture('https://api.zai-chat.com')
    try {
      const settings = loadReleaseSettings(directory)
      expect(settings.apiOrigin).toBe('https://api.zai-chat.com')
      expect(settings.appId).toBe(appId)
      expect(
        (loadReleaseRuntimeEnv(directory) as Record<string, string>).TARO_APP_API_BASE_URL,
      ).toBe('https://api.zai-chat.com')
      expect((loadReleaseRuntimeEnv(directory) as Record<string, string>).WECHAT_CI_ROBOT).toBe('7')
    } finally {
      rmSync(directory, { recursive: true, force: true })
    }
  })

  it.each([
    'http://api.zai-chat.com',
    'https://127.0.0.1:8000',
    'https://10.0.0.1',
    'https://api.example.com',
    'https://api.your-domain.com',
    'https://api.zai-chat.local',
    'https://api',
    'https://api.zai-chat.com:8443',
    'https://api.zai-chat.com/backend',
  ])('rejects unsafe API URL %s', (url: string) => {
    expect(() => {
      validateReleaseApiUrl(url)
    }).toThrow()
  })

  it('rejects malformed AppIDs', () => {
    expect(() => {
      validateAppId('wx123')
    }).toThrow()
  })

  it('rejects a generated project with a mismatched AppID', () => {
    const directory = createFixture('https://api.zai-chat.com')
    try {
      writeFileSync(
        path.join(directory, 'project.config.json'),
        JSON.stringify({
          appid: 'wxaaaaaaaaaaaaaaaa',
          miniprogramRoot: './dist/weapp',
        }),
      )
      expect(() => {
        loadReleaseSettings(directory)
      }).toThrow('TARO_APP_ID must match project.config.json appid')
    } finally {
      rmSync(directory, { recursive: true, force: true })
    }
  })

  it('creates deterministic dirty and clean release versions', () => {
    expect(
      createReleaseVersion({
        commit: '1234567890abcdef',
        dirty: false,
        explicitVersion: undefined,
      }),
    ).toBe('1.0.0-12345678')
    expect(
      createReleaseVersion({
        commit: '1234567890abcdef',
        dirty: true,
        explicitVersion: 'v1.2.3-preview',
      }),
    ).toBe('v1.2.3-preview')
  })
})

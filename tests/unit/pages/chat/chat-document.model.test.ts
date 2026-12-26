import { describe, expect, it } from 'vitest'

import {
  imageFileNameFromPath,
  TRANSLATION_PICK_EXTENSIONS,
} from '@/pages/chat/models/chat-document.model'

describe('imageFileNameFromPath', () => {
  it('keeps the extension from the temp path', () => {
    expect(imageFileNameFromPath('/tmp/xxx/abc123.JPG')).toBe('photo.jpg')
    expect(imageFileNameFromPath('http://tmp/xx.png?x=1')).toBe('photo.png')
  })

  it('falls back to jpg when no extension exists', () => {
    expect(imageFileNameFromPath('/tmp/noext')).toBe('photo.jpg')
  })
})

describe('TRANSLATION_PICK_EXTENSIONS', () => {
  it('only accepts pdf for the document picker', () => {
    expect(TRANSLATION_PICK_EXTENSIONS).toEqual(['pdf'])
  })
})

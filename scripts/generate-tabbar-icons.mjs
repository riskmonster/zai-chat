import { deflateSync } from 'node:zlib'
import { writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const rootDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const SIZE = 100
const STAR_POINTS = [
  [50, 6],
  [66, 34],
  [94, 50],
  [66, 66],
  [50, 94],
  [34, 66],
  [6, 50],
  [34, 34],
]

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n
  for (let k = 0; k < 8; k += 1) {
    c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
  }
  return c >>> 0
})

function crc32(buffer) {
  let crc = 0xffffffff
  for (const byte of buffer) {
    crc = CRC_TABLE[(crc ^ byte) & 0xff] ^ (crc >>> 8)
  }
  return (crc ^ 0xffffffff) >>> 0
}

function chunk(type, data) {
  const length = Buffer.alloc(4)
  length.writeUInt32BE(data.length)
  const body = Buffer.concat([Buffer.from(type, 'ascii'), data])
  const crc = Buffer.alloc(4)
  crc.writeUInt32BE(crc32(body))
  return Buffer.concat([length, body, crc])
}

function isInsideStar(x, y) {
  let inside = false
  for (let i = 0, j = STAR_POINTS.length - 1; i < STAR_POINTS.length; j = i, i += 1) {
    const [xi, yi] = STAR_POINTS[i]
    const [xj, yj] = STAR_POINTS[j]
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) {
      inside = !inside
    }
  }
  return inside
}

function renderPng(color) {
  const ihdr = Buffer.alloc(13)
  ihdr.writeUInt32BE(SIZE, 0)
  ihdr.writeUInt32BE(SIZE, 4)
  ihdr[8] = 8
  ihdr[9] = 6

  const raw = Buffer.alloc(SIZE * (SIZE * 4 + 1))
  for (let y = 0; y < SIZE; y += 1) {
    const rowStart = y * (SIZE * 4 + 1)
    raw[rowStart] = 0
    for (let x = 0; x < SIZE; x += 1) {
      const offset = rowStart + 1 + x * 4
      if (isInsideStar(x + 0.5, y + 0.5)) {
        raw[offset] = color[0]
        raw[offset + 1] = color[1]
        raw[offset + 2] = color[2]
        raw[offset + 3] = 255
      }
    }
  }

  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', ihdr),
    chunk('IDAT', deflateSync(raw)),
    chunk('IEND', Buffer.alloc(0)),
  ])
}

const icons = [
  { file: 'skills.png', color: [111, 125, 120] },
  { file: 'skills-active.png', color: [8, 127, 104] },
]

for (const icon of icons) {
  const target = path.join(rootDir, 'src', 'assets', 'tabbar', icon.file)
  writeFileSync(target, renderPng(icon.color))
  console.log(`wrote ${path.relative(rootDir, target)}`)
}

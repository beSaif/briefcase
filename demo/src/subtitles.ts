import type { Line } from './data'

export type Cue = { from: number; until: number; text: string }

const MAX = 64

/** Splits a line into subtitle-sized pieces at sentence ends, then at commas if still long. */
function chunks(text: string): string[] {
  const sentences = text.split(/(?<=[.?!])\s+/)
  const out: string[] = []
  for (const s of sentences) {
    if (s.length <= MAX) {
      out.push(s)
      continue
    }
    let cur = ''
    for (const part of s.split(/(?<=,|\.\.\.)\s+/)) {
      if (cur && (cur + ' ' + part).length > MAX) {
        out.push(cur)
        cur = part
      } else cur = cur ? `${cur} ${part}` : part
    }
    if (cur) out.push(cur)
  }
  return out
}

/** Subtitle cues, timed by each piece's share of the line's characters. */
export function cues(lines: Line[]): Cue[] {
  const all: Cue[] = []
  for (const line of lines) {
    const parts = chunks(line.text)
    const total = parts.reduce((a, p) => a + p.length, 0)
    const span = line.seconds - 0.15
    let t = line.at
    for (const p of parts) {
      const d = (span * p.length) / total
      all.push({ from: t, until: t + d, text: p.replace(/\.\.\.$/, '…').replace(/\.\.\./g, '…') })
      t += d
    }
  }
  return all
}

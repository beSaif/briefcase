/**
 * Everything that is specific to this video. Times are seconds on the output timeline.
 * Clips come from capture/cuts.json (written by `pnpm record`), voice durations from voice/manifest.json
 * (written by `pnpm voice`), so re-filming or re-voicing re-times the cut by itself.
 */
import cutsJson from '../capture/cut.json'
import manifestJson from '../voice/manifest.json'
import linesJson from '../voice/lines.json'
import type { Key } from './Camera'
import { C } from './theme'

export const VIDEO = 'rec/cut.mp4' // the clips edit.json picks, joined by capture/recut.ts

/** Where the footage sits in the frame. Subtitles are not burned in (they ship as out/walkthrough.srt), so the box fills the frame. */
export const SCREEN = { x: 64, y: 36, w: 1792, h: 1008 }

// --- end card ---------------------------------------------------------------------------------
export const TITLE = 'briefcase' // drawn as the app's luggage-tag logo
export const TAGLINE = 'Every case, briefed.'
export const CREDIT = 'Hack Apertus Zurich 2026 · Suva challenge · Apertus v1.5 70B'

/** Tag colour per role passed to roll(); leave `who` empty there to show no tags. */
export const ROLE_COLORS: Record<string, string> = { Admin: C.accent, User: C.navy }

// --- clips ------------------------------------------------------------------------------------
export type Cut = { name: string; who: string; from: number; until: number }
export const CUTS = cutsJson as unknown as Cut[]
export const VIDEO_END = CUTS.at(-1)?.until ?? 0

const clip = (name: string) => CUTS.find((c) => c.name === name)

/** `s` seconds after clip `name` starts. */
export function after(name: string, s = 0.3): number {
  const c = clip(name)
  if (!c) throw new Error(`no clip "${name}" in capture/cuts.json`)
  return c.from + s
}

// --- narration --------------------------------------------------------------------------------
/** `after: <id>` starts the line `gap` s (default 0.5) after that line ends, e.g. over the held last frame. */
type LineSpec = { id: string; clip: string; offset?: number; after?: string; gap?: number; text: string }
export type Line = { id: string; at: number; seconds: number; text: string }

const voice = manifestJson as unknown as Record<string, { seconds: number }>

const placed: Record<string, Line> = {}
export const NARRATION: Line[] = (linesJson as LineSpec[]).flatMap((l) => {
  if (!clip(l.clip)) {
    console.warn(`line ${l.id}: no clip "${l.clip}" (run pnpm record?)`)
    return []
  }
  if (!voice[l.id]) {
    console.warn(`line ${l.id}: no voice clip (run pnpm voice)`)
    return []
  }
  const prev = l.after ? placed[l.after] : undefined
  if (l.after && !prev) {
    console.warn(`line ${l.id}: "after" names ${l.after}, which is not an earlier voiced line`)
    return []
  }
  const at = prev ? prev.at + prev.seconds + (l.gap ?? 0.5) : after(l.clip, l.offset ?? 0.3)
  return [(placed[l.id] = { id: l.id, at, seconds: voice[l.id].seconds, text: l.text })]
})

NARRATION.forEach((l, i) => {
  const prev = NARRATION[i - 1]
  if (prev && prev.at + prev.seconds > l.at) console.warn(`line ${l.id} starts ${(prev.at + prev.seconds - l.at).toFixed(2)} s before ${prev.id} ends`)
})

/** The footage holds its last frame until the end card, which follows the last line after a breath. */
const lastEnd = NARRATION.reduce((a, l) => Math.max(a, l.at + l.seconds), VIDEO_END)
export const CARD_AT = lastEnd + 0.8
export const TOTAL = CARD_AT + 3

// --- camera -----------------------------------------------------------------------------------
/**
 * Points are in 1920×1080 px of the footage; s = 1 shows the whole screen. Stay wide; zoom only where the
 * narration is about text too small to read, at most ~1.25, never framing out what is being clicked.
 */
const WIDE = { x: 960, y: 540, s: 1 }
const k = (t: number, v: { x: number; y: number; s: number }): Key => ({ t, ...v })

/** Jump to `point` at `from` (put it on a cut), stay until `until`, then ease back over `ease` s (0 = jump, for a cut). */
export function zoom(from: number, point: { x: number; y: number; s: number }, until: number, ease = 0.9): Key[] {
  return [k(from, WIDE), k(from, point), k(until, point), k(until + ease, WIDE)]
}

/** Keys must be in time order. Example: ...zoom(after('dials', 0), { x: 768, y: 432, s: 1.25 }, after('reply', 0), 0) */
const POPUP = { x: 965, y: 530, s: 1.25 } // "How we got 75": its text is too small to read at full width
export const CAMERA: Key[] = [
  k(0, WIDE),
  // ease in once the popup is open, hold, and jump back out on the cut to the cite clip
  k(after('score', 2.2), WIDE), k(after('score', 3.0), POPUP), k(after('cite', 0), POPUP), k(after('cite', 0), WIDE),
]

/**
 * The cut: picks clips out of the full footage, without filming anything again.
 *
 *   capture/edit.json   which clips, in order; `until` (seconds into the clip) trims its tail
 *   →  public/rec/cut.mp4 + capture/cut.json (the clips on the cut's own timeline, read by src/data.ts)
 *
 * The full footage (public/rec/screen.mp4, capture/cuts.json) stays as `pnpm record` left it, so the
 * 3:25 walkthrough can come back by listing every clip in edit.json.
 */
import { execFileSync } from 'node:child_process'
import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const ROOT = new URL('..', import.meta.url).pathname
type Cut = { name: string; who: string; from: number; until: number }
const full: Cut[] = JSON.parse(readFileSync(join(ROOT, 'capture', 'cuts.json'), 'utf8'))
const edit: { name: string; until?: number }[] = JSON.parse(readFileSync(join(ROOT, 'capture', 'edit.json'), 'utf8'))

const FPS = 30
const fr = (s: number) => Math.round(s * FPS) / FPS // keep every boundary on a frame
let t = 0
const out: Cut[] = []
const parts: string[] = []
for (const [i, e] of edit.entries()) {
  const c = full.find((x) => x.name === e.name)
  if (!c) throw new Error(`no clip "${e.name}" in capture/cuts.json`)
  const from = fr(c.from)
  const until = fr(e.until === undefined ? c.until : Math.min(c.until, c.from + e.until))
  parts.push(`[0:v]trim=start=${from.toFixed(4)}:end=${until.toFixed(4)},setpts=PTS-STARTPTS[v${i}]`)
  out.push({ name: c.name, who: c.who, from: +t.toFixed(3), until: +(t + until - from).toFixed(3) })
  t += until - from
}
const graph = `${parts.join(';')};${edit.map((_, i) => `[v${i}]`).join('')}concat=n=${edit.length}:v=1:a=0[out]`
execFileSync('ffmpeg', [
  '-y', '-loglevel', 'error', '-i', join(ROOT, 'public', 'rec', 'screen.mp4'),
  '-filter_complex', graph, '-map', '[out]', '-r', String(FPS),
  '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
  join(ROOT, 'public', 'rec', 'cut.mp4'),
], { stdio: 'inherit' })
writeFileSync(join(ROOT, 'capture', 'cut.json'), JSON.stringify(out, null, 2) + '\n')
console.log(`cut: ${out.map((c) => c.name).join(' → ')}  ${t.toFixed(1)} s of footage`)

/**
 * The whole video, resumable:  pnpm make
 *
 *   1. voice   ElevenLabs, only lines whose text changed (voice/manifest.json)
 *   2. film    only clips whose code in capture/record.ts, narration, the app's UI or film.ts changed,
 *              or whose file is missing (a crash leaves the unfinished clip missing; earlier ones are kept)
 *   3. cut     the clips capture/edit.json picks → public/rec/cut.mp4 (the 2-min submission cut)
 *   4. render  only if anything it reads changed (src/, footage, voice, lines)
 *   5. srt     out/walkthrough.srt (subtitles are never burned in) + contact sheets
 *
 * If a stage breaks, fix it and run `pnpm make` again: it picks up where it stopped.
 *   pnpm make --film=cite,french   force re-filming these clips
 *   pnpm make --render             force a re-render
 * Stamps live in .cache/stamps.json.
 */
import { execFileSync, spawnSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { cpus } from 'node:os'
import { join, relative } from 'node:path'

const ROOT = new URL('.', import.meta.url).pathname
const at = (...p: string[]) => join(ROOT, ...p)
const STAMPS = at('.cache', 'stamps.json')
const CLIPS = at('out', 'clips')
const VIDEO = at('out', 'walkthrough.mp4')

const arg = (k: string) => process.argv.find((a) => a.startsWith(`--${k}`))
const forceFilm = new Set((arg('film')?.split('=')[1] ?? '').split(',').filter(Boolean))
const forceRender = !!arg('render')

type Stamps = { clips: Record<string, string>; cut?: string; render?: string }
mkdirSync(at('.cache'), { recursive: true })
const stamps: Stamps = existsSync(STAMPS) ? JSON.parse(readFileSync(STAMPS, 'utf8')) : { clips: {} }
const save = () => writeFileSync(STAMPS, JSON.stringify(stamps, null, 2) + '\n')

const sha = (...parts: (string | Buffer)[]) => {
  const h = createHash('sha1')
  for (const p of parts) h.update(p).update('\0')
  return h.digest('hex').slice(0, 16)
}
const files = (dir: string): string[] =>
  readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? files(join(dir, e.name)) : [join(dir, e.name)])).sort()
/** Content hash for small files, size+mtime for big media. */
const fingerprint = (paths: string[]) =>
  sha(...paths.map((p) => (statSync(p).size > 2_000_000 ? `${relative(ROOT, p)}:${statSync(p).size}:${statSync(p).mtimeMs}` : Buffer.concat([Buffer.from(relative(ROOT, p)), readFileSync(p)]))))

function step(name: string, cmd: string, args: string[], env: Record<string, string> = {}) {
  console.log(`\n▸ ${name}`)
  const r = spawnSync(cmd, args, { cwd: ROOT, stdio: 'inherit', env: { ...process.env, ...env } })
  if (r.status !== 0) {
    save()
    console.error(`\n✗ ${name} failed. Fix it and run \`pnpm make\` again: finished work is kept.`)
    process.exit(r.status ?? 1)
  }
}
const tsx = (script: string, ...args: string[]) => ['exec', 'tsx', script, ...args]

// 1. voice ------------------------------------------------------------------------------------------
step('voice', 'pnpm', tsx('voice/tts.ts'))

// 2. film -------------------------------------------------------------------------------------------
const record = readFileSync(at('capture', 'record.ts'), 'utf8')
const rolls = [...record.matchAll(/roll\(\w+,\s*'([\w-]+)'/g)]
const order = rolls.map((m) => m[1])
const lines: { id: string; clip: string; offset?: number; after?: string; text: string }[] = JSON.parse(readFileSync(at('voice', 'lines.json'), 'utf8'))
const voice: Record<string, { seconds: number }> = JSON.parse(readFileSync(at('voice', 'manifest.json'), 'utf8'))
// anything that changes every clip: the helpers, the launcher, the app's UI, the code before the first clip
const global = sha(
  fingerprint([at('capture', 'film.ts'), at('capture', 'app.ts'), ...files(join(ROOT, '..', 'src', 'suva', 'web'))]),
  record.slice(0, rolls[0]?.index ?? 0),
)
const clipHash = Object.fromEntries(
  rolls.map((m, i) => {
    const code = record.slice(m.index, rolls[i + 1]?.index ?? record.length)
    const narration = lines.filter((l) => l.clip === m[1] && !l.after).map((l) => `${l.offset ?? ''}|${l.text}|${voice[l.id]?.seconds ?? ''}`)
    return [m[1], sha(global, code, ...narration)]
  }),
)
const stale = order.filter((n) => forceFilm.has(n) || stamps.clips[n] !== clipHash[n] || !existsSync(join(CLIPS, `${n}.mp4`)))
const joined = existsSync(at('public', 'rec', 'screen.mp4')) && existsSync(at('capture', 'cuts.json'))
const cutsNames = joined ? (JSON.parse(readFileSync(at('capture', 'cuts.json'), 'utf8')) as { name: string }[]).map((c) => c.name).join(',') : ''

if (stale.length || cutsNames !== order.join(',')) {
  const only = stale.length ? stale : [order.at(-1)!] // rejoin only: refilm the cheapest-to-place last clip
  console.log(`\nfilming: ${only.join(', ')}  (keeping ${order.filter((n) => !only.includes(n)).join(', ') || 'nothing'})`)
  const t0 = Date.now()
  const r = spawnSync('pnpm', tsx('capture/record.ts'), { cwd: ROOT, stdio: 'inherit', env: { ...process.env, ONLY: only.join(','), CLIP_ORDER: order.join(',') } })
  // stamp every clip that this run finished, even if a later one broke
  for (const n of only) {
    const f = join(CLIPS, `${n}.mp4`)
    if (existsSync(f) && statSync(f).mtimeMs >= t0) stamps.clips[n] = clipHash[n]
  }
  save()
  if (r.status !== 0) {
    console.error(`\n✗ filming failed. Clips filmed so far are kept; fix it and run \`pnpm make\` again to film the rest.`)
    process.exit(r.status ?? 1)
  }
} else console.log('\nfilm: all clips up to date')

// 2b. cut: the clips capture/edit.json picks, joined into public/rec/cut.mp4 (capture/recut.ts) -------
const cutHash = fingerprint([at('capture', 'edit.json'), at('capture', 'cuts.json'), at('capture', 'recut.ts'), at('public', 'rec', 'screen.mp4')])
if (stamps.cut !== cutHash || !existsSync(at('public', 'rec', 'cut.mp4'))) {
  step('cut', 'pnpm', tsx('capture/recut.ts'))
  stamps.cut = cutHash
  save()
} else console.log('\ncut: up to date')

// 3. render -----------------------------------------------------------------------------------------
const renderHash = fingerprint([
  ...files(at('src')),
  at('capture', 'cut.json'),
  at('public', 'rec', 'cut.mp4'),
  at('capture', 'cuts.json'),
  at('voice', 'lines.json'),
  at('voice', 'manifest.json'),
  at('public', 'rec', 'screen.mp4'),
  ...files(at('public', 'rec', 'voice')),
  ...files(at('public', 'brand')),
])
if (forceRender || stamps.render !== renderHash || !existsSync(VIDEO)) {
  const part = at('out', 'walkthrough.part.mp4')
  step('render', 'pnpm', [
    'exec', 'remotion', 'render', 'Walkthrough', part,
    '--codec', 'h264', '--crf', '20', '--x264-preset', 'fast', '--concurrency', String(cpus().length), '--log', 'warn',
  ])
  renameSync(part, VIDEO)
  stamps.render = renderHash
  save()
} else console.log('\nrender: up to date')

// 4. subtitles (separate file only) + contact sheets ------------------------------------------------
step('srt', 'pnpm', tsx('voice/srt.ts'))
for (const f of readdirSync(at('out'))) if (/^sheet-\d+\.jpg$/.test(f)) rmSync(at('out', f))
execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', VIDEO, '-vf', 'fps=1/4,scale=384:-2,tile=5x5', at('out', 'sheet-%02d.jpg')])
const secs = Number(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', VIDEO]).toString().trim())
console.log(`\n✓ out/walkthrough.mp4  ${Math.floor(secs / 60)}:${String(Math.round(secs % 60)).padStart(2, '0')}  ${(statSync(VIDEO).size / 1e6).toFixed(1)} MB  + out/walkthrough.srt`)

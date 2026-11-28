/**
 * Filming helpers: a visible cursor, human-paced input, and a recorder that films only between
 * roll() and cut(). Frames are high-DPR screenshots (sharper than Playwright's recordVideo, which is
 * soft VP8), each stamped with its time so the clip plays back in real time.
 *
 *   await roll(page, 'start', 'Admin')   ... on camera ...   await cut()
 *   await slowThing()                    // off camera: waits, retries
 *   await roll(page, 'result', 'Admin')  ...                 await cut()
 *   await finish()                       // → public/rec/screen.mp4 + capture/cuts.json
 *
 * Re-film only some clips:  ONLY=result,share pnpm record
 * The other clips keep their file from the last run; their actions still run (so the app ends up in the
 * same state) but without pacing: no holds, instant cursor moves, typing at full speed.
 *
 * Each clip is encoded in the background while filming carries on, and gets a contact sheet
 * (out/clips/<name>.jpg, 20 frames across the clip) so it can be checked in one image.
 */
import { execFile } from 'node:child_process'
import { existsSync, mkdirSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { promisify } from 'node:util'
import type { BrowserContext, Locator, Page } from 'playwright'

export const SIZE = { width: 1440, height: 810 }
/** 1.5 keeps text crisp in the 1728 px screen box; drop to 1.25 if clips report < 20 fps. */
export const DPR = 1.5
const QUALITY = 90

const ROOT = new URL('..', import.meta.url).pathname
const CLIPS = join(ROOT, 'out', 'clips')
const SCREEN_OUT = join(ROOT, 'public', 'rec', 'screen.mp4')
const CUTS_OUT = join(ROOT, 'capture', 'cuts.json')

const run = promisify(execFile)
const ONLY = new Set((process.env.ONLY ?? '').split(',').map((s) => s.trim()).filter(Boolean))
/** Every clip in story order (set by make.ts). With ONLY, filming stops early once no later clip needs re-filming. */
const ORDER = (process.env.CLIP_ORDER ?? '').split(',').map((s) => s.trim()).filter(Boolean)

/** Thrown by roll() when every remaining clip keeps its file: record.ts catches it and calls finish(). */
export class StopEarly extends Error {}
/** True while a clip that is not being re-filmed plays through: same actions, no pacing. */
let fast = false

export const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))
/** A human-paced pause; skipped while a kept clip plays through. */
const pace = (ms: number) => (fast ? Promise.resolve() : sleep(ms))
/** Hold the current frame for a moment (on camera). */
export const hold = (ms: number) => pace(ms)
const log = (m: string) => console.log(`${new Date().toISOString().slice(11, 19)} ${m}`)

// --- cursor and input --------------------------------------------------------------------------
const CURSOR_SCRIPT = `
  (() => {
    const make = () => {
      if (document.getElementById('__cur')) return
      const c = document.createElement('div')
      c.id = '__cur'
      c.style.cssText = 'position:fixed;left:0;top:0;width:22px;height:30px;pointer-events:none;z-index:2147483647;transform:translate(-3px,-2px);transition:opacity .2s;opacity:0'
      c.innerHTML = '<svg width="22" height="30" viewBox="0 0 22 30"><path d="M2 2 L2 23 L7.5 18 L11 27 L15 25.5 L11.5 16.5 L19 16.5 Z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>'
      document.documentElement.appendChild(c)
      window.addEventListener('mousemove', (e) => { c.style.opacity = '1'; c.style.transform = 'translate(' + (e.clientX - 3) + 'px,' + (e.clientY - 2) + 'px)' }, true)
      window.addEventListener('mousedown', () => { c.firstElementChild.style.transform = 'scale(.85)'; c.firstElementChild.style.transformOrigin = '3px 2px' }, true)
      window.addEventListener('mouseup', () => { c.firstElementChild.style.transform = '' }, true)
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', make)
    else make()
  })()
`

/** Call once per browser context, before opening pages. */
export async function prepare(ctx: BrowserContext) {
  await ctx.addInitScript(CURSOR_SCRIPT)
}

const mouseAt = new WeakMap<Page, { x: number; y: number }>()

/** Glide the cursor to (x, y), in more steps the further it goes. */
export async function moveTo(page: Page, x: number, y: number) {
  const from = mouseAt.get(page) ?? { x: SIZE.width / 2, y: SIZE.height / 2 }
  const steps = fast ? 1 : Math.max(8, Math.min(28, Math.round(Math.hypot(x - from.x, y - from.y) / 25)))
  await page.mouse.move(x, y, { steps })
  mouseAt.set(page, { x, y })
}

/** Scroll the element to a comfortable spot and move the cursor onto it, without clicking. */
export async function point(page: Page, target: Locator) {
  await target.first().waitFor({ state: 'visible' })
  await target.first().evaluate((el, behavior) => el.scrollIntoView({ block: 'center', behavior }), (fast ? 'instant' : 'smooth') as ScrollBehavior)
  await pace(300)
  const box = await target.first().boundingBox()
  if (!box) throw new Error('no box')
  await moveTo(page, box.x + box.width / 2 + (Math.random() * 6 - 3), box.y + box.height / 2 + (Math.random() * 4 - 2))
}

/** Point at the element and click it like a person would. */
export async function click(page: Page, target: Locator, opts: { settle?: number } = {}) {
  await point(page, target)
  await pace(120)
  await page.mouse.down()
  await pace(70)
  await page.mouse.up()
  await pace(opts.settle ?? 250)
}

/**
 * Click the field, then type: the first `lead` characters at a careful pace, the rest at `cps`.
 * Rough speeds: names 14, titles 26, chat 90–110, notes 150, long prose 400+.
 */
export async function type(page: Page, target: Locator, text: string, opts: { cps?: number; lead?: number } = {}) {
  await click(page, target, { settle: 200 })
  if (fast) {
    await target.first().pressSequentially(text)
    return
  }
  const cps = opts.cps ?? 40
  const lead = Math.min(text.length, opts.lead ?? 12)
  await target.first().pressSequentially(text.slice(0, lead), { delay: 1000 / Math.min(cps, 18) })
  if (text.length > lead) await target.first().pressSequentially(text.slice(lead), { delay: 1000 / cps })
  await sleep(250)
}

/** Ease-in-out scroll of the window by `dy` px. */
export async function smoothScroll(page: Page, dy: number, ms = 1200) {
  if (fast) return void (await page.evaluate(`window.scrollBy(0, ${dy})`))
  // passed as a string: tsx's keepNames helper (__name) does not exist inside the page
  await page.evaluate(
    `new Promise((done) => {
      const dy = ${dy}, ms = ${ms}, y0 = window.scrollY, t0 = performance.now()
      const tick = () => {
        const p = Math.min(1, (performance.now() - t0) / ms)
        const e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2
        window.scrollTo(0, y0 + dy * e)
        if (p < 1) requestAnimationFrame(tick); else done()
      }
      requestAnimationFrame(tick)
    })`,
  )
}

// --- filming -----------------------------------------------------------------------------------
type Frame = { file: string; t: number }
type Rolling = { name: string; dir: string; file: string; t0: number; frames: Frame[]; stop: { v: boolean }; loop: Promise<void> }
type Clip = { name: string; who: string; file: string; done: Promise<void> }

let rolling: Rolling | null = null
let rolledAt = Date.now()

/**
 * Hold until the current clip has run `seconds` (less `reserve`, kept for actions still to come), so a clip
 * lasts exactly as long as its narration and not a frame more. Skipped while a kept clip plays through.
 */
export async function fillTo(seconds: number, reserve = 0) {
  if (fast) return
  const left = seconds - reserve - (Date.now() - rolledAt) / 1000
  if (left > 0) await sleep(left * 1000)
}
const clips: Clip[] = []

/** Start filming `page` as a new clip. `who` is the role tag shown under the screen ('' for none). */
export async function roll(page: Page, name: string, who = '') {
  await cut()
  if (clips.some((c) => c.name === name)) throw new Error(`clip name "${name}" used twice`)
  const file = join(CLIPS, `${name}.mp4`)
  if (ONLY.size && ORDER.length) {
    const rest = ORDER.slice(ORDER.indexOf(name))
    if (ORDER.includes(name) && !rest.some((n) => ONLY.has(n))) {
      for (const n of rest) {
        const f = join(CLIPS, `${n}.mp4`)
        if (!existsSync(f)) throw new Error(`clip "${n}" has no file from an earlier run; add it to ONLY`)
        clips.push({ name: n, who, file: f, done: Promise.resolve() })
      }
      log(`keep ${rest.join(', ')} (nothing left to film)`)
      throw new StopEarly()
    }
  }
  if (ONLY.size && !ONLY.has(name)) {
    if (!existsSync(file)) throw new Error(`clip "${name}" has no file from an earlier run; add it to ONLY`)
    clips.push({ name, who, file, done: Promise.resolve() })
    fast = true
    log(`keep ${name}`)
    return
  }
  fast = false
  // a crash before this clip is encoded must leave it missing, so the next run films it again
  rmSync(file, { force: true })
  rmSync(file.replace(/\.mp4$/, '.jpg'), { force: true })
  const dir = join(CLIPS, name)
  rmSync(dir, { recursive: true, force: true })
  mkdirSync(dir, { recursive: true })
  const frames: Frame[] = []
  const stop = { v: false }
  const t0 = Date.now()
  const loop = (async () => {
    while (!stop.v) {
      const t = (Date.now() - t0) / 1000
      const frame = join(dir, `${String(frames.length).padStart(5, '0')}.jpg`)
      try {
        await page.screenshot({ path: frame, type: 'jpeg', quality: QUALITY })
      } catch (e) {
        if (page.isClosed()) break // closed while rolling: the clip ends there
        throw e
      }
      frames.push({ file: frame, t })
    }
  })()
  rolling = { name, dir, file, t0, frames, stop, loop }
  rolledAt = t0
  clips.push({ name, who, file, done: Promise.resolve() })
  log(`roll ${name}`)
}

/** Encode the frames into the clip and its contact sheet, then drop the frames. */
async function encode(r: Rolling, end: number) {
  // concat list with per-frame durations, so the clip plays in real time
  const list = r.frames.map((f, i) => `file '${f.file}'\nduration ${((r.frames[i + 1]?.t ?? end) - f.t).toFixed(3)}`).join('\n')
  writeFileSync(join(r.dir, 'list.txt'), `${list}\nfile '${r.frames.at(-1)!.file}'\n`)
  // veryfast at CRF 14 is still near-lossless, and the final render re-encodes anyway; 2 threads leave
  // the CPU to the screenshot loop of the clip being filmed meanwhile
  await run('ffmpeg', [
    '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', join(r.dir, 'list.txt'),
    '-vf', 'fps=30,crop=trunc(iw/2)*2:trunc(ih/2)*2:0:0,format=yuv420p',
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-threads', '2', '-movflags', '+faststart', '-f', 'mp4', r.file + '.part',
  ])
  renameSync(r.file + '.part', r.file) // only a complete clip ever has its final name
  await run('ffmpeg', [
    '-y', '-loglevel', 'error', '-i', r.file,
    '-vf', `fps=${(20 / Math.max(end, 1)).toFixed(4)},scale=384:-2,tile=5x4`, '-frames:v', '1', '-q:v', '4', r.file.replace(/\.mp4$/, '.jpg'),
  ])
  rmSync(r.dir, { recursive: true, force: true })
}

/** Stop filming; the clip encodes in the background. Everything until the next roll() stays off camera. */
export async function cut() {
  fast = false
  if (!rolling) return
  const r = rolling
  rolling = null
  r.stop.v = true
  await r.loop
  const end = (Date.now() - r.t0) / 1000
  if (!r.frames.length) throw new Error(`clip ${r.name} has no frames`)
  const clip = clips.find((c) => c.name === r.name)!
  clip.done = encode(r, end)
  clip.done.catch(() => {}) // reported by finish()
  const fps = r.frames.length / end
  log(`cut  ${r.name}: ${end.toFixed(1)} s, ${fps.toFixed(1)} fps captured${fps < 20 ? '  (low: lower DPR or QUALITY in film.ts)' : ''}`)
}

/** Wait for clips already handed to the encoder, so a crash later in the story still keeps them. */
export async function drain() {
  await Promise.allSettled(clips.map((c) => c.done))
}

const duration = async (file: string) =>
  Number((await run('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', file])).stdout.trim())

/** Wait for the encodes, join all clips into public/rec/screen.mp4 and write their times on the output timeline to capture/cuts.json. */
export async function finish() {
  await cut()
  if (!clips.length) throw new Error('nothing filmed')
  await Promise.all(clips.map((c) => c.done))
  mkdirSync(join(ROOT, 'public', 'rec'), { recursive: true })
  const list = join(CLIPS, 'clips.txt')
  writeFileSync(list, clips.map((c) => `file '${c.file}'`).join('\n') + '\n')
  await run('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', '-movflags', '+faststart', SCREEN_OUT])
  let at = 0
  const cuts = []
  for (const c of clips) {
    const d = await duration(c.file)
    cuts.push({ name: c.name, who: c.who, from: +at.toFixed(3), until: +(at + d).toFixed(3) })
    at += d
  }
  writeFileSync(CUTS_OUT, JSON.stringify(cuts, null, 2) + '\n')
  log(`screen.mp4: ${clips.length} clips, ${at.toFixed(1)} s → ${SCREEN_OUT}`)
}

/**
 * Starts Briefcase for filming on a throwaway database, so every run (and every resumed run) begins from
 * the same state: nothing approved yet. The pristine DB is built (`suva db init`, ~15 s) and cached in
 * demo/.cache/pristine, and rebuilt whenever a file in results/ is newer; each run gets an APFS clone of it in
 * demo/.cache/run. The real var/suva.db is never touched.
 * The server reads the repo's .env (LLM_*): the chat clip makes a live Apertus call, waited out off camera.
 */
import { execFileSync, spawn } from 'node:child_process'
import { existsSync, mkdirSync, readdirSync, rmSync, statSync } from 'node:fs'
import { join } from 'node:path'

const DEMO = new URL('..', import.meta.url).pathname
const REPO = join(DEMO, '..')
const PRISTINE = join(DEMO, '.cache', 'pristine')
const RUN = join(DEMO, '.cache', 'run')

export const PORT = Number(new URL(process.env.DEMO_BASE ?? 'http://127.0.0.1:8777').port || 8777)

/** Newest mtime under results/: the DB is built from it, so a newer result means a stale pristine copy. */
function resultsTime() {
  const dir = join(REPO, 'results')
  return Math.max(0, ...readdirSync(dir).map((f) => statSync(join(dir, f)).mtimeMs))
}

function pristine() {
  const db = join(PRISTINE, 'suva.db')
  if (existsSync(db) && statSync(db).mtimeMs > resultsTime()) return
  console.log('building the pristine demo database (once)…')
  rmSync(PRISTINE, { recursive: true, force: true })
  mkdirSync(PRISTINE, { recursive: true })
  execFileSync('uv', ['run', 'suva', 'db', 'init'], { cwd: REPO, env: { ...process.env, SUVA_VAR_DIR: PRISTINE }, stdio: 'inherit' })
}

async function up(base: string, ms: number) {
  const until = Date.now() + ms
  while (Date.now() < until) {
    try {
      if ((await fetch(`${base}/api/meta`)).ok) return
    } catch {}
    await new Promise((r) => setTimeout(r, 300))
  }
  throw new Error(`Briefcase did not come up at ${base}`)
}

/** Fresh DB clone + server; returns a stop function. */
export async function startApp(): Promise<() => void> {
  pristine()
  rmSync(RUN, { recursive: true, force: true })
  mkdirSync(RUN, { recursive: true })
  // APFS clone: instant, and the 470 MB pristine copy stays untouched
  for (const f of readdirSync(PRISTINE)) if (f.startsWith('suva.db')) execFileSync('cp', ['-c', join(PRISTINE, f), join(RUN, f)])
  // the fitted triage model: without it "How we got this score" can't show the factor breakdown
  const model = join(REPO, 'var', 'triage_model.json')
  if (existsSync(model)) execFileSync('cp', [model, join(RUN, 'triage_model.json')])
  try {
    execFileSync('lsof', ['-t', '-i', `:${PORT}`, '-sTCP:LISTEN'])
    throw new Error(`port ${PORT} is busy; stop that server or set DEMO_BASE to another port`)
  } catch (e) {
    if ((e as Error).message.startsWith('port')) throw e // lsof exits 1 when the port is free
  }
  const server = spawn('uv', ['run', 'suva', 'serve', '--port', String(PORT)], {
    cwd: REPO,
    env: { ...process.env, SUVA_VAR_DIR: RUN },
    stdio: ['ignore', 'ignore', 'inherit'],
  })
  const stop = () => {
    if (server.exitCode === null) server.kill('SIGTERM')
  }
  process.on('exit', stop)
  await up(`http://127.0.0.1:${PORT}`, 60_000)
  return stop
}

if (process.argv[1]?.endsWith('app.ts')) {
  // `pnpm app`: run it by hand to look around (Ctrl-C to stop)
  startApp().then(() => console.log(`Briefcase on http://127.0.0.1:${PORT}/ (fresh demo DB)`))
}

/**
 * Starts Briefcase for filming on a throwaway database, so every run (and every resumed run) begins from
 * the same state: nothing approved yet. The pristine DB is built once (`suva db init`, ~15 s) and cached in
 * demo/.cache/pristine; each run gets an APFS clone of it in demo/.cache/run. The real var/suva.db is never touched.
 * The server reads the repo's .env, so with an LLM key the "no language model" banner stays hidden.
 * Nothing on camera calls the model.
 */
import { execFileSync, spawn } from 'node:child_process'
import { existsSync, mkdirSync, readdirSync, rmSync } from 'node:fs'
import { join } from 'node:path'

const DEMO = new URL('..', import.meta.url).pathname
const REPO = join(DEMO, '..')
const PRISTINE = join(DEMO, '.cache', 'pristine')
const RUN = join(DEMO, '.cache', 'run')

export const PORT = Number(new URL(process.env.DEMO_BASE ?? 'http://127.0.0.1:8777').port || 8777)

function pristine() {
  if (existsSync(join(PRISTINE, 'suva.db'))) return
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

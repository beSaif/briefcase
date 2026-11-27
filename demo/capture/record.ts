/**
 * The story, filmed. Run through `pnpm make` (films only clips that changed or are missing), or by hand:
 *
 *   pnpm record                    film everything
 *   ONLY=cite,french pnpm record   re-film just these; the rest keep last run's file and play through unpaced
 *
 * Briefcase is started here on a fresh clone of the demo DB (capture/app.ts), so every run starts from the
 * same state. Each clip lasts exactly as long as its narration (fillTo), read from voice/manifest.json.
 * Everything between cut() and the next roll() is off camera.
 */
import 'dotenv/config'
import { readFileSync } from 'node:fs'
import { chromium, type Page } from 'playwright'
import { startApp } from './app'
import { DPR, SIZE, StopEarly, click, cut, drain, fillTo, finish, hold, moveTo, point, roll, smoothScroll, type, prepare } from './film'

const BASE = process.env.DEMO_BASE ?? 'http://127.0.0.1:8777'
const RULING = '20-05-2026-8C_686-2025'

// --- how long each clip has to last: its narration (+ offset), plus a short breath ------------------
type Line = { id: string; clip: string; offset?: number; after?: string; text: string }
const LINES: Line[] = JSON.parse(readFileSync(new URL('../voice/lines.json', import.meta.url), 'utf8'))
const VOICE: Record<string, { seconds: number }> = JSON.parse(readFileSync(new URL('../voice/manifest.json', import.meta.url), 'utf8'))
const TAIL = 0.35
/** Seconds the clip must run so its lines finish on it (lines chained with `after` play over the held last frame). */
function need(clip: string) {
  return LINES.filter((l) => l.clip === clip && !l.after).reduce((a, l) => {
    const s = VOICE[l.id]?.seconds ?? l.text.split(/\s+/).length / 2.5
    return Math.max(a, (l.offset ?? 0.3) + s + TAIL)
  }, 0)
}
const fill = (clip: string, reserve = 0) => fillTo(need(clip), reserve)

async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  await page.evaluate('document.fonts.ready')
}

async function main() {
  const stopApp = await startApp()
  const browser = await chromium.launch()
  try {
    const ctx = await browser.newContext({ viewport: SIZE, deviceScaleFactor: DPR })
    await prepare(ctx)
    const page = await ctx.newPage()
    page.on('dialog', (d) => d.accept())

    // 1. start: the briefcase intro plays, then Start ------------------------------------------------
    await page.goto(`${BASE}/#/start`)
    await settle(page)
    await page.evaluate(`(() => { const v = document.querySelector('video'); if (v) { v.pause(); v.currentTime = 0 } })()`)
    await moveTo(page, 1040, 560)
    await roll(page, 'start')
    await page.evaluate(`document.querySelector('video')?.play()`)
    await hold(1200)
    await point(page, page.locator('.start-tag'))
    await fill('start', 1.6)
    await click(page, page.getByRole('link', { name: 'Start' }), { settle: 150 })
    await fill('start')
    await cut()

    // 2. the list: 43 picked from 2,096, each with its reason ----------------------------------------
    await page.locator('.rcard, .grid tbody tr').first().waitFor()
    await settle(page)
    await roll(page, 'list')
    await hold(900)
    await point(page, page.locator('h1').first())
    await hold(1600)
    await smoothScroll(page, 260, 1100)
    await point(page, page.locator('.rc-reason').first())
    await hold(1500)
    await point(page, page.locator('.rc-reason').nth(1))
    await fill('list', 3.6)
    await type(page, page.locator('input.filter-q'), '686', { cps: 8, lead: 3 })
    await hold(500)
    await click(page, page.getByRole('link', { name: 'Read' }).first(), { settle: 100 })
    await fill('list')
    await cut()

    // 3. the ruling: why it matters, and the brief ----------------------------------------------------
    await page.waitForURL(`**/#/d/${RULING}*`)
    await page.locator('.sum-card').waitFor()
    await settle(page)
    await roll(page, 'ruling')
    await hold(1200)
    await point(page, page.locator('.dec-hero').first())
    await hold(3800)
    await point(page, page.locator('#pane-de .sum-title').first())
    await fill('ruling', 1.4)
    await smoothScroll(page, 330, 1100)
    await fill('ruling')
    await cut()

    // 4. click a cited consideration: its passage lights up --------------------------------------------
    await roll(page, 'cite')
    await hold(700)
    await click(page, page.locator('#pane-de .cite', { hasText: '3.3' }).first())
    await hold(2600)
    await point(page, page.locator('.passage'))
    await hold(1800)
    await click(page, page.locator('#pane-de .cite', { hasText: '5.3' }).first())
    await fill('cite')
    await cut()

    // 5. French brief, and its checks ------------------------------------------------------------------
    await page.evaluate('window.scrollTo(0, 0)')
    await roll(page, 'french')
    await hold(500)
    await click(page, page.getByRole('tab', { name: /French/ }))
    await hold(2600)
    await point(page, page.locator('#pane-fr .meta-box').first())
    await fill('french')
    await cut()

    // 6. approve both: the case opens ------------------------------------------------------------------
    await roll(page, 'approve')
    await hold(400)
    await click(page, page.getByRole('button', { name: 'Looks good. Approve' }))
    await page.locator('.done').waitFor()
    await moveTo(page, 1000, 620)
    await fill('approve')
    await cut()

    // 7. nothing missed? the test (stats load off camera) ------------------------------------------------
    await page.goto(`${BASE}/#/validation`)
    await page.getByText('in our top 30').first().waitFor({ timeout: 60_000 })
    await settle(page)
    await moveTo(page, 600, 200)
    await roll(page, 'missed')
    await hold(1200)
    await point(page, page.locator('.lead').first())
    await hold(3500)
    await point(page, page.locator('.val-q').first())
    await hold(2000)
    await point(page, page.locator('.val-q').nth(1))
    await fill('missed')
    await cut()

    // 8. the numbers, quarter by quarter -------------------------------------------------------------------
    await roll(page, 'numbers')
    await point(page, page.getByText('in our top 30').first())
    await hold(3800)
    await point(page, page.getByText('in our top 100').first())
    await hold(3000)
    await point(page, page.getByText('in our top 100').nth(1))
    await fill('numbers')
    await cut()

    // 9. one by one: Suva's rulings and our rank -------------------------------------------------------------
    await roll(page, 'onebyone')
    await smoothScroll(page, 560, 1300)
    await hold(600)
    await point(page, page.locator('.val-table tbody tr').nth(2))
    await hold(2000)
    await point(page, page.locator('.val-table tbody tr').nth(5))
    await fill('onebyone')
    await cut()

    await finish()
  } catch (e) {
    if (e instanceof StopEarly) await finish()
    else {
      await drain() // keep every clip that was already filmed, so the next run resumes after it
      throw e
    }
  } finally {
    await browser.close()
    stopApp()
  }
}

main().catch((e) => {
  console.error(e)
  process.exit(1)
})

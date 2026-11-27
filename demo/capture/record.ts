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
    await page.locator('a.start-in').waitFor() // the button only works once the drop has played (matters when replayed fast)
    await click(page, page.getByRole('link', { name: 'Start' }), { settle: 150 })
    await fill('start')
    await cut()

    // 2. the list: 29 important, 12 maybe of 2,096; Read flies the card into the ruling page ----------------------------------------
    /** Move the cursor onto an element that is already on screen, without scrolling (point() re-centres). */
    const aim = async (target: ReturnType<Page['locator']>) => {
      const box = await target.first().boundingBox()
      if (box) await moveTo(page, box.x + box.width / 2, box.y + box.height / 2)
    }

    // Start opens the Reading screen: ~6 s of sheets sorting into bands, then "Show the 29"
    await page.locator('.rd').waitFor()
    await roll(page, 'list')
    await page.locator('.rd-done').waitFor({ timeout: 20_000 })
    await hold(500)
    await click(page, page.locator('.rd-done a.btn-pill'))
    await page.locator('.rcard').first().waitFor()
    await hold(300)
    await aim(page.locator('h1').first())
    await hold(500)
    await aim(page.locator('.rc-reason').first())
    await hold(900)
    await aim(page.locator('.rc-reason').nth(1))
    await fill('list', 3.6)
    await type(page, page.locator('input.filter-q'), '686', { cps: 8, lead: 3 })
    await hold(500)
    const card = page.locator('.rcard', { hasText: '8C_686/2025' })
    await card.waitFor() // the filter applies after a short debounce (matters when replayed fast)
    await click(page, card.getByRole('link', { name: 'Read' }), { settle: 100 })
    await fill('list')
    await cut()

    // 3. the ruling: the case, in a line or two ---------------------------------------------------------
    await page.waitForURL(`**/#/d/${RULING}*`)
    await page.locator('.sum-card').waitFor()
    await settle(page)
    await roll(page, 'ruling')
    await hold(1200)
    await aim(page.locator('.dec-hero .hero-title'))
    await hold(3000)
    await aim(page.locator('.dec-hero .expl'))
    await hold(3500)
    await aim(page.locator('#pane-de .sum-title'))
    await fill('ruling')
    await cut()

    // 4. how the score came about ------------------------------------------------------------------------
    await roll(page, 'score')
    await hold(400)
    await click(page, page.getByRole('button', { name: 'How we got this score' }))
    await page.locator('.how-dlg').waitFor()
    await hold(1500)
    await aim(page.locator('.how-dlg h2, .how-dlg .how-top').first())
    await hold(2500)
    await aim(page.locator('.how-dlg').getByText('of the rulings that scored'))
    await fill('score')
    await cut()

    // 5. the original ruling beside the brief: click a cited paragraph, it jumps there; step to the next ---
    await page.keyboard.press('Escape')
    await page.locator('.how-dlg').waitFor({ state: 'hidden' })
    await page.evaluate('window.scrollTo(0, 330)')
    await roll(page, 'cite')
    await hold(600)
    await aim(page.locator('.cite-nav .cite-lbl'))
    await hold(2400)
    await aim(page.locator('.src-panel .cited.on'))
    await hold(1400)
    await click(page, page.locator('#pane-de .cite', { hasText: '3.3' }).first())
    await fill('cite', 1.6)
    const next = page.getByRole('button', { name: 'Next cited passage' })
    await aim(next)
    await hold(150)
    await next.click()
    await fill('cite')
    await cut()

    // 6. French brief, and its checks ------------------------------------------------------------------
    await page.evaluate('window.scrollTo(0, 0)')
    await roll(page, 'french')
    await hold(500)
    await click(page, page.getByRole('tab', { name: /French/ }))
    await hold(3500)
    await point(page, page.locator('#pane-fr .meta-box').first())
    await fill('french')
    await cut()

    // 7. fix the French: "glissade" is feminine; save; show the changes from the AI draft --------------
    await roll(page, 'edit')
    await hold(300)
    // back up from the checks box first: point()'s smooth scroll is too long here to measure the button mid-way
    await smoothScroll(page, -(await page.evaluate('window.scrollY') as number), 900)
    await hold(300)
    await click(page, page.locator('#pane-fr').getByRole('button', { name: 'Edit text' }))
    const ta = page.locator('#pane-fr .ed-text')
    await ta.waitFor()
    await hold(600)
    /** Select `len` chars at `from` inside the first occurrence of `needle` and type over them, like a person would. */
    const fix = async (needle: string, from: number, len: number, text: string) => {
      const at = async () =>
        // a real function, not a string: a string is evaluated as an expression and never gets the argument.
        // No named functions inside, or tsx injects __name, which the page doesn't have.
        await ta.evaluate((el: HTMLTextAreaElement, needle: string) => {
          const i = el.value.indexOf(needle)
          if (i < 0) return null
          const cs = getComputedStyle(el)
          const d = document.createElement('div')
          for (const k of ['fontFamily', 'fontSize', 'fontWeight', 'lineHeight', 'letterSpacing', 'wordSpacing', 'paddingTop', 'paddingLeft', 'paddingRight', 'borderTopWidth', 'borderLeftWidth', 'borderRightWidth', 'boxSizing', 'width'])
            (d.style as unknown as Record<string, string>)[k] = (cs as unknown as Record<string, string>)[k]
          Object.assign(d.style, { position: 'absolute', visibility: 'hidden', whiteSpace: 'pre-wrap', overflowWrap: 'break-word', top: '0', left: '0' })
          d.textContent = el.value.slice(0, i)
          const s = document.createElement('span')
          s.textContent = needle
          d.appendChild(s)
          document.body.appendChild(d)
          const r = el.getBoundingClientRect()
          const out = { i, x: r.left + s.offsetLeft + 14, y: r.top + s.offsetTop + s.offsetHeight / 2 - el.scrollTop }
          d.remove()
          return out
        }, needle)
      let p = await at()
      if (!p) throw new Error(`"${needle}" not in the French text`)
      if (p.y < 160 || p.y > 650) {
        await smoothScroll(page, p.y - 405, 900)
        p = (await at())!
      }
      await moveTo(page, p.x, p.y)
      await hold(250)
      await page.mouse.down(); await page.mouse.up()
      await ta.evaluate((el: HTMLTextAreaElement, r: number[]) => { el.focus(); el.setSelectionRange(r[0], r[1]) }, [p.i + from, p.i + from + len])
      await hold(450)
      await page.keyboard.type(text, { delay: 60 })
      await hold(300)
    }
    await fix('aucun glissade', 0, 5, 'aucune')
    await fix('n’est mentionné;', 6, 9, 'mentionnée')
    await fix('un glissade suivi', 0, 17, 'une glissade suivie')
    /** Smooth-scroll a far-off button into view first, then click: point() measures it mid-scroll and misses. */
    const press = async (target: ReturnType<Page['locator']>) => {
      await target.first().waitFor()
      const box = (await target.first().boundingBox())!
      const dy = box.y + box.height / 2 - 405
      if (Math.abs(dy) > 250) await smoothScroll(page, dy, 900)
      await click(page, target)
    }
    await press(page.locator('#pane-fr').getByRole('button', { name: 'Save', exact: true }))
    await page.locator('.toast', { hasText: 'Saved' }).first().waitFor()
    await hold(700)
    await press(page.locator('#pane-fr').getByRole('button', { name: 'Changes from the AI draft' }))
    await hold(1500)
    await fill('edit')
    await cut()

    // Off camera: the passage re-check flags the corrected sentence, because Apertus answers with a French
    // paraphrase that can't be found word for word in the German ruling (a false positive). Let its toast
    // come and go, and show the German tab, before rolling again.
    await page.locator('.toast', { hasText: 'no passage' }).first().waitFor({ timeout: 60_000 }).catch(() => {})
    await page.locator('.toast', { hasText: 'no passage' }).first().waitFor({ state: 'hidden', timeout: 30_000 }).catch(() => {})
    await page.getByRole('tab', { name: /German/ }).click()
    await page.evaluate('window.scrollTo(0, 0)')
    await hold(500)

    // 8. approve both: the case opens ------------------------------------------------------------------
    await roll(page, 'approve')
    await hold(400)
    await click(page, page.getByRole('button', { name: 'Looks good. Approve' }))
    await page.locator('.done').waitFor()
    await moveTo(page, 1000, 620)
    await fill('approve')
    await cut()

    // 9. a Maybe that isn't Suva's business: mark it Not important ---------------------------------------
    await page.goto(`${BASE}/#/`)
    await page.locator('.rcard').first().waitFor()
    await settle(page)
    await page.locator('input.filter-q').fill('') // the list keeps the "686" filter from the list clip
    await page.locator('.rcard', { hasText: '8C_256/2025' }).waitFor()
    await moveTo(page, 700, 300)
    await roll(page, 'notimportant')
    await hold(500)
    await click(page, page.locator('.band-seg button', { hasText: 'Maybe' }))
    await hold(500)
    await type(page, page.locator('input.filter-q'), '8C_72', { cps: 10, lead: 5 })
    const maybe = page.locator('.rcard', { hasText: '8C_72/2026' })
    await maybe.waitFor() // the filter applies after a short debounce (matters when replayed fast)
    await hold(400)
    await click(page, maybe.getByRole('link', { name: 'Read' }), { settle: 100 })
    await page.locator('.dec-hero').waitFor()
    await hold(900)
    await aim(page.locator('.dec-hero .expl'))
    await fill('notimportant', 1.4)
    await click(page, page.getByRole('button', { name: 'Not important' }))
    await fill('notimportant')
    await cut()

    // 10. summarise any ruling: search last July's 8C_178/2025, hit Summarise (the model's wait is cut) ----
    await page.goto(`${BASE}/#/search`)
    await page.locator('button.try.case').waitFor()
    await settle(page)
    await moveTo(page, 720, 300)
    await roll(page, 'summarise')
    await hold(600)
    await click(page, page.locator('button.try.case'))
    const hit = page.locator('a.hit-row', { hasText: '8C_178/2025' }).first()
    await hit.waitFor()
    await hold(900)
    await click(page, hit.locator('.case'), { settle: 100 })
    await page.locator('.sum-card').waitFor()
    await hold(1200)
    await aim(page.locator('#pane-de .empty-sum p').first())
    await fill('summarise', 2.2)
    await click(page, page.locator('#pane-de').getByRole('button', { name: 'Summarise' }))
    await hold(1200)
    await fill('summarise')
    await cut()

    // 11. the new brief: its style models include the one just fixed; then Suva's own, side by side -----
    await page.locator('#pane-de .sum-title').waitFor({ timeout: 480_000 })
    await page.locator('#pane-de .shots').waitFor({ timeout: 60_000 })
    await hold(2500) // let the "ready" toast pass
    await page.evaluate('window.scrollTo(0, 0)')
    await moveTo(page, 420, 560)
    await roll(page, 'compare')
    await hold(600)
    await point(page, page.locator('#pane-de .shots'))
    await hold(3800)
    await press(page.locator('#pane-de').getByRole('button', { name: "Suva's own" }))
    await hold(1200)
    await aim(page.locator('#pane-de .note-box'))
    await fill('compare')
    await cut()

    // 12. Ask Apertus on the list: hover the briefcase (the A peeks out), ask, the answer starts ---------------
    await page.goto(`${BASE}/#/`)
    await page.locator('.rcard').first().waitFor()
    await settle(page)
    await moveTo(page, 900, 420)
    await roll(page, 'ask')
    const askAt = Date.now()
    await hold(500)
    await point(page, page.locator('.chat-fab'))
    await hold(700)
    await click(page, page.locator('.chat-fab'))
    await hold(300)
    await type(page, page.locator('#chat-input'), 'Which important rulings is Suva a party in?', { cps: 100, lead: 12 })
    await hold(400)
    await click(page, page.locator('.chat-send'), { settle: 100 })
    await page.locator('.chat-msg.bot:not(.wait)').first().waitFor({ timeout: 2500 }).catch(() => {})
    await hold(900)
    // replayed at full speed when kept, so take its filmed length from the last run's cuts.json
    const keptAsk = !!process.env.ONLY && !process.env.ONLY.split(',').includes('ask')
    const lastAsk = (JSON.parse(readFileSync(new URL('./cuts.json', import.meta.url), 'utf8')) as { name: string; from: number; until: number }[]).find((c) => c.name === 'ask')
    const asked = keptAsk && lastAsk ? lastAsk.until - lastAsk.from : (Date.now() - askAt) / 1000
    await cut()

    // 13. the finished answer (the rest of the model's wait is cut; retried off camera if it fails) ------------
    const answered = page.locator('.chat-msg.bot:not(.streaming) .chat-meta')
    for (let i = 0; i < 3 && !(await answered.count()); i++) {
      await answered.or(page.locator('.chat-msg.bot.err')).first().waitFor({ timeout: 180_000 })
      if (await page.locator('.chat-msg.bot.err').count()) await page.locator('.chat-msg.bot.err button').click()
    }
    await answered.waitFor({ timeout: 180_000 })
    await hold(400)
    await roll(page, 'chat')
    await hold(400)
    await aim(page.locator('a.chat-case').last())
    await hold(1300)
    await aim(page.locator('.chat-meta'))
    await hold(600)
    await fillTo(need('ask') - asked)
    await cut()

    // 14. nothing missed? the test (stats load off camera) ------------------------------------------------
    await page.locator('.chat-x').click()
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

    // 15. the numbers, quarter by quarter; its last frame holds under the closing line -------------------------------------------------------------------
    await roll(page, 'numbers')
    await point(page, page.getByText('in our top 30').first())
    await hold(3800)
    await point(page, page.getByText('in our top 100').first())
    await hold(3000)
    await point(page, page.getByText('in our top 100').nth(1))
    await fill('numbers')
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

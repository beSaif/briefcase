// Renders pitch/deck/deck.html to pitch/deck/Briefcase_Pitch.pdf (and PNG previews with --png).
// Uses the Playwright install from demo/: `node pitch/deck/build.mjs` from the repo root.
import { createRequire } from 'node:module'
import { fileURLToPath, pathToFileURL } from 'node:url'
import path from 'node:path'

const here = path.dirname(fileURLToPath(import.meta.url))
const require = createRequire(path.join(here, '../../demo/package.json'))
const { chromium } = require('playwright')

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
await page.goto(pathToFileURL(path.join(here, 'deck.html')).href, { waitUntil: 'networkidle' })
await page.evaluate(() => document.fonts.ready)
await page.pdf({ path: path.join(here, 'Briefcase_Pitch.pdf'), width: '1920px', height: '1080px', printBackground: true })

if (process.argv.includes('--png')) {
  const out = process.argv[process.argv.indexOf('--png') + 1]
  const slides = await page.$$('section.slide')
  for (const [i, s] of slides.entries()) await s.screenshot({ path: path.join(out, `slide-${String(i + 1).padStart(2, '0')}.png`) })
}
await browser.close()
console.log('wrote', path.join(here, 'Briefcase_Pitch.pdf'))

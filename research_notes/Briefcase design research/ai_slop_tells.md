# AI slop tells in UI, logo and microcopy, with "do instead" rules for Briefcase

Context: Briefcase is a Suva prototype. It finds relevant Swiss Federal Supreme Court (BGer) rulings and writes DE/FR summaries for lawyers. The audience is Suva legal experts and a hackathon jury. The target style is minimal, with very short sentences and a hand-drawn or low-poly 3D look.

Source quality, read this first: most sources on UI and visual "slop" are practitioner blogs, Product Hunt posts, Medium and dev.to pieces, and vendor blogs from 2025 to 2026. None are studies. They agree with each other a lot, but they are not independent. The writing sources (Wikipedia, GOV.UK, NN/g, MIT) are stronger.

## 1. Visual UI tells of AI-generated / vibe-coded web apps

### Takeaway
The tell designers cite most is one bundle: Inter (or system-ui), a purple-to-blue gradient on the hero or H1, a centered hero with a pill badge above it, a three-card feature grid with icons, the same rounded corners and soft shadows everywhere, and glassmorphism, glow or emoji icons. The underlying problem is sameness from unchosen defaults, not any single colour.

### Cited Findings
- Anthropic's frontend-design guidance names the clichés to avoid: "Overused font families (Inter, Roboto, Arial, system fonts)", "Clichéd color schemes (particularly purple gradients on white backgrounds)", "Predictable layouts and component patterns" and "Cookie-cutter design that lacks context-specific character". — [Claude blog: Improving frontend design through Skills](https://www.claude.com/blog/improving-frontend-design-through-skills)
- The same guidance gives these remedies: pick distinctive fonts ("Avoid generic fonts like Arial and Inter"), "Commit to a cohesive aesthetic", and note that "Dominant colors with sharp accents outperform timid, evenly-distributed palettes". It prefers one orchestrated page-load animation with staggered reveals over scattered micro-interactions, and backgrounds with atmosphere and depth over flat solid colours. — [Claude blog](https://www.claude.com/blog/improving-frontend-design-through-skills)
- Origin of the purple look: Tailwind creator Adam Wathan posted in August 2025, apologising for making every Tailwind UI button `bg-indigo-500` five years earlier. He had chosen it as a neutral demo placeholder, and the tweet passed 1M views. The article lists the typical AI landing page as Inter or system-ui, a white or light-grey background, about 0.5rem radius on everything, subtle low-opacity shadows, a three-column icon feature grid, a hero with gradient text, and a purple CTA. — [dev.to, alanwest](https://dev.to/alanwest/why-every-ai-built-website-looks-the-same-blame-tailwinds-indigo-500-3h2p)
- Fixes from the same piece: give a hex palette, name a reference site (Stripe, Vercel), choose the font explicitly, describe the layout, and point at a design system (Material 3, Radix Themes). — [dev.to](https://dev.to/alanwest/why-every-ai-built-website-looks-the-same-blame-tailwinds-indigo-500-3h2p)
- Kosta Canatselis, "Spot the Slop" (23 July 2026), lists seven tells, each with a fix:
  - Inter with no display face. Fix: one display face plus one body face; he calls this "the highest-leverage first change".
  - Purple-to-blue decorative gradients. Fix: give colours a function (action, warning, success) and name tokens by function.
  - Generic headlines like "Build the future of work". Fix: write lines the founder would say out loud.
  - Identical padding, radius and card height everywhere. Fix: make the primary element bigger, closer or heavier.
  - No empty, loading or error states. Fix: design them, with a next step in each.
  - No motion, or the same fade-in on everything. Fix: put motion on primary controls only.
  - Every panel shown at once. Fix: progressive disclosure.
  - He also flags a coloured left-edge line on panels as a tell. — [world.hey.com/kostac](https://world.hey.com/kostac/spot-the-slop-a-ui-designer-s-guide-to-fixing-ai-defaults-4c448c9c)
- The community "Anti AI slop ban list" (about 75 items) includes:
  - Visual: purple-to-blue gradient backgrounds, glow on everything, rainbow gradient headline text (at most one gradient element per page), glassmorphism on every panel (at most one), neon glow, one border radius for everything (vary it by element type), skeuomorphic fake-3D shadows ("commit to true 3D, or stay flat").
  - Typography: Inter as display font, Title Case everywhere (use sentence case), centred everything (left-align body), headlines that "read like AI prompts".
  - Layout: three equal cards in a row (use 1 large + 2 small, or a bento grid), centred stacked hero (left-aligned editorial or a 60/40 split), decorative floating shapes, two equal-weight CTAs.
  - Content: "John Doe" testimonials, round-number stats (use specific figures like "8,432"), filler verbs like "empower" and "leverage", opening with a welcome, emoji in headings.
  - Components: wrapping everything in cards, emoji as UI icons, mixed icon styles, default chart styling, spinners where skeletons fit. — [GitHub: Laith0003/ux-skill wiki, Anti AI slop ban list](https://github.com/Laith0003/ux-skill/wiki/Anti-AI-slop-ban-list)
- Tanya Donska (Built In; the page shows Nov 2026 published and Jun 2026 reviewed, so the dates are inconsistent) lists:
  - Soft "orbital, vaguely optimistic" gradient blobs, plus abstract-shape or "floating torsos" hero illustrations.
  - Card dashboards with a donut chart top right.
  - Three-step onboarding with progress dots.
  - Stock empty states with a friendly illustration and two generic lines.
  - Polite errors that don't say what went wrong.
  - Her test: could you identify the product without its brief? She could not tell a dozen-plus SaaS products apart. — [Built In](https://builtin.com/articles/ai-design-slop-era)
- Counterpoint: purple itself is not bad. Sameness is the problem. — summarised in search results from [dev.to: AI purple problem](https://dev.to/jaainil/ai-purple-problem-make-your-ui-unmistakable-3ono) (snippet only, not fetched)

### Inferences
Checkable rules for Briefcase:
- No gradients on text, buttons or backgrounds. If you want one, use one per page, tied to meaning.
- Choose one accent colour with a meaning (for example, the colour for "relevant ruling" or "action"). Everything else is neutral. Avoid indigo/violet (#6366F1-ish) as the accent.
- Don't use Inter for headings. Pair a distinctive display face with a readable body face. Lawyers read long text, so a serif body or a sturdy humanist sans fits.
- No glassmorphism, glow, neon dark mode or animated borders.
- No three-equal-card feature grid and no centred hero with a pill badge. The first screen should be the working tool (a search, a list of rulings), not a marketing hero.
- Vary radius and weight on purpose. Don't put `rounded-2xl shadow-lg` on every box. Use whitespace and rules before cards.
- No emoji in headings or as icons, and no sparkle (✨) "AI" icon. Use one icon set with one stroke weight, or none.
- Design empty, loading and error states with real wording, for example: "Keine Urteile für Q2 2026 gefunden. Zeitraum ändern?"
- One primary CTA per screen.
- Sentence case everywhere and left-aligned body text.

### Gaps
- I found no rigorous survey that ranks which tells designers cite most. The ranking above comes from how often the same items recur across about six practitioner sources.
- I did not verify whether the "sparkle icon for AI features" tell has a primary designer source. It is widely discussed but was not in the fetched pages.
- I could not read the Medium/UX Collective "AI frontend look is the new Bootstrap" pieces because of paywalls.

## 2. Logo and illustration tells of AI image generators

### Takeaway
Garbled or malformed lettering is still the most reliable tell. After that come over-smoothness: plastic or airbrushed sheen, oversaturated "dreamy" palettes, golden-hour glow, centred symmetric framing, generic attractive faces and detail spread evenly everywhere. For 3D, the tells are mushy, high-poly, blobby meshes with baked lighting. Eyeballing is unreliable, so judge by intent and specificity.

### Cited Findings
- Garbled or inconsistent text is the most-cited AI logo tell. Near-perfect mirror symmetry and mathematically even spacing are also flagged. — [Lovart blog (AI vendor; treat with caution)](https://www.lovart.ai/ko/blog/how-to-detect-ai-generated-content-design)
- In a Lovart-hosted blind test, designers identified AI logos only about 47% of the time, roughly chance. Text remained the dependable indicator, and other tells are fading. — [Lovart blind test (vendor)](https://www.lovart.ai/de/blog/ai-vs-human-design-can-you-tell-difference)
- AI logo output converges on a conventional, "safe" look that can look good but mean little. Ask whether the mark reflects what the brand actually does. — [UX Planet](https://uxplanet.org/how-to-spot-ai-generated-design-697aaabe76c8); [worldvectorlogo blog](https://worldvectorlogo.com/blog/how-to-spot-an-ai-generated-logo-and-why-it-matters-more-than-you-think/) (the latter returned 403, so this is from the search snippet only)
- OpenArt (29 May 2026) lists six default AI image clichés:
  - Airbrushed mannequin skin with a glossy sheen.
  - Universal golden-hour backlit glow.
  - Centred symmetrical framing.
  - Uniform over-decoration with no focal point.
  - Generically attractive, symmetric, ageless faces.
  - Unmotivated shallow-depth-of-field blur.
  - Its point: these are "the safe choices a model reaches for when nobody tells it otherwise." — [OpenArt blog](https://openart.ai/blog/visual-cliches-that-scream-made-by-ai/)
- AI 3D models show baked-in lighting, mushy meshes and high polygon counts. — [Game Developer](https://gamedeveloper.com/art/how-devs-can-spot-ai-generated-3d-models) (search snippet). AI 3D meshes also often meld into blobs rather than clean symmetric forms. — [Creative Bloq](https://creativebloq.com/ai/this-is-how-to-spot-ai-generated-3d-models) (search snippet)
- Oversaturated, too-perfect palettes and "injection-molded plastic" textures are common descriptions. Human designers put detail unevenly, at focal points. — search-result summaries of [Medium: Why does all AI art look like that?](https://medium.com/@keithkisser/why-does-all-ai-art-look-like-that-f74e2a9e1c87) and [Fast Company: the gen-AI aesthetic is already a tired trope](https://fastcompany.com/91001568/one-year-in-the-gen-ai-aesthetic-is-already-a-tired-trope) (not fetched)
- Stock-style 3D illustrations and default illustration packs are named as AI design patterns. — [UX Planet](https://uxplanet.org/how-to-spot-ai-generated-design-697aaabe76c8) (snippet); [Built In](https://builtin.com/articles/ai-design-slop-era)

### Inferences
Rules for the Briefcase logo and art:
- Draw the wordmark by hand or set it in a real font. Never ship generated lettering. Check every letter at 16px and at 512px.
- Low-poly 3D is the antidote to the AI blob look only if it really is low-poly: few visible facets, flat shading, a deliberate silhouette. That means no subsurface gloss, no soft glow, no high-poly smooth "Pixar" render and no baked golden light.
- Hand-drawn should show human evidence: varied line weight, slight overshoot at corners, an asymmetric mark, a limited ink palette (one ink plus one accent), and paper-flat fills with no gradients.
- Give the mark one specific idea tied to the product, such as a briefcase, a court file, a ruling stamp or a Swiss federal tribunal motif. A generic "AI brain / spark / orb" fails the "could this be any brand?" test.
- Avoid a symmetric, smiling mascot face. If you use a character, make it off-centre and specific, or skip faces.
- Keep detail at the focal point only. Leave negative space.

### Gaps
- I found no reliable source on tells of AI-faked hand-drawn style, such as uniform jitter or wobble that doesn't follow pen pressure. That list is my own inference.
- The logo-detection sources are mostly AI-vendor blogs (Lovart), so treat their percentages with caution.

## 3. Writing and microcopy tells

### Takeaway
Wikipedia's "Signs of AI writing" is the best catalogue. The main groups are: era-specific vocabulary, inflated significance, trailing "-ing" analyses, copula avoidance ("serves as" instead of "is"), negative parallelisms ("not just X but Y"), rule of three, vague attributions, promotional tone, bold and Markdown overuse, em dash overuse, and chatbot phrasing aimed at the user. GOV.UK's words-to-avoid list covers much of the same corporate vocabulary.

### Cited Findings
- **Vocabulary by era:**
  - 2023 to mid-2024: "delve", "tapestry", "testament", "intricate", "garner", "meticulously", "pivotal", "underscore", "vibrant", "boasts", "bolstered", "Additionally".
  - Mid-2024 to mid-2025: "align with", "enhance", "fostering", "showcasing", "highlighting".
  - More recent (as summarised in the fetch): "leverage", "multifaceted", "prioritize", "quietly", "matters", "foster", "echoed".
  - Also: "robust", "showcase", "landscape" (abstract), "interplay". — [Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
- **Inflated significance:** "stands/serves as", "is a testament/reminder", "setting the stage for", "marks a shift", "evolving landscape", "pivotal/crucial/vital role", "indelible mark". — [Wikipedia](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
- **Superficial analysis:** trailing "-ing" clauses ("highlighting…", "underscoring…", "ensuring…", "reflecting…"), plus "valuable insights" and "resonate with". — [Wikipedia](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
- **Copula avoidance:** "serves as", "stands as", "functions as", "boasts", "features" used where "is" or "has" would do. — [Wikipedia](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
- **Negative parallelisms:** "Not just X, but also Y", "It's not…, it's…", "no…, no…, just…", "Y rather than X". The **rule of three** shows up as triads of adjectives, nouns or examples. — [Wikipedia](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
- **Vague attributions:** "Experts argue", "Industry reports", "Observers have cited". Also formulaic "Despite these challenges…" and "Future outlook" sections. — [Wikipedia](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
- **Formatting:** Markdown in the wrong place, excessive boldface, and em dash overuse (listed as a current indicator). Chatbot phrasing aimed at the user ("Here are several…", "Recommended:") and placeholder text are also signs. — [Wikipedia](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
- Wikipedia warns that these signs are descriptive, not proof of AI use. — [Wikipedia](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
- **GOV.UK words to avoid (plain English is mandatory):**
  - With replacements: agenda, advance, collaborate ("work with"), combat, commit/pledge, counter, deliver, deploy, dialogue, empower ("allow"), facilitate, focus, foster, impact, incentivise, initiate ("start"), key, land, leverage ("use"), liaise, overarching, progress, promote, robust, slim down, streamline ("simplify"), strengthening, tackle, transform, utilise ("use").
  - Avoid metaphors: drive, going forward, "in order to", hub/portal/one-stop shop. — [GOV.UK A to Z style guide](https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/style-guides/a-to-z-style-guide/)
- Headlines that "read like AI prompts", filler verbs ("empower", "leverage"), throat-clearing welcomes and emoji in headings are all on the anti-slop ban list. — [Anti AI slop ban list](https://github.com/Laith0003/ux-skill/wiki/Anti-AI-slop-ban-list)
- Generic headlines like "Build the future of work" are a tell. The test is whether the founder would say the line out loud. — [Canatselis](https://world.hey.com/kostac/spot-the-slop-a-ui-designer-s-guide-to-fixing-ai-defaults-4c448c9c)

### Inferences
Rules for Briefcase copy:
- No em dashes in UI copy or summaries. Use a full stop or a colon. GOV.UK also bans dashes in ranges: write "April to June 2026", not "Apr–Jun".
- Ban list for UI, pitch and generated summaries:
  - English: seamless, unlock, empower, leverage, delve, robust, streamline, transform, cutting-edge, game-changer, revolutionize, harness, elevate, journey, landscape, pivotal, crucial, testament, "in today's…", "not just X but Y".
  - German: "nahtlos", "revolutionär", "innovativ", "ganzheitlich", "Mehrwert", "zukunftsweisend".
  - French: "révolutionnaire", "innovant", "sans faille", "au cœur de".
  - These DE/FR terms are my own suggestions, not from a cited list.
- No triads by default. If a list has three items, check that there really are three.
- Use "is" and "has", not "serves as" or "boasts".
- No sycophancy or chatbot voice: no "Great question!", "Here's a summary…" or "I hope this helps". Summaries open with the holding, not with a preamble.
- No vague attributions. Every claim in a summary points to a BGer case number (e.g. 8C_123/2026), a consideration (E. 4.2) and a statute (UVG Art. X).
- Bold at most once per block. No emoji bullets.
- Apply the same rules to the Apertus summary prompt, and add a post-filter that flags banned words, em dashes and "nicht nur… sondern auch" / "non seulement… mais aussi".

### Gaps
- The Wikipedia page is about 250k characters and only the first 100k was read. Sections on sycophancy, emoji and title case may exist further down but were not confirmed.
- The "mid-2026 onward" vocabulary list came from a summarising fetch. Check it on the live page before quoting it word for word.
- I found no published DE/FR equivalent of the AI-vocabulary list.

## 4. What respected product teams do instead

### Takeaway
The remedies the sources agree on: constrain the system first (named palette with hex codes, named fonts, a reference design system or reference site), use real data and real copy in mockups, assign colour by function with one dominant accent, build hierarchy through deliberate variation, and design the unhappy paths. Taste and judgment, not generation, is where the value now sits.

### Cited Findings
- Give the model or team an explicit hex palette, a named font, a described layout and a reference design system (Material 3, Radix Themes) or reference site (Stripe, Vercel). — [dev.to](https://dev.to/alanwest/why-every-ai-built-website-looks-the-same-blame-tailwinds-indigo-500-3h2p)
- "Dominant colors with sharp accents outperform timid, evenly-distributed palettes"; "Commit to a cohesive aesthetic". — [Claude blog](https://www.claude.com/blog/improving-frontend-design-through-skills)
- Name colour tokens by function (primary action, warning, success), not by look. — [Canatselis](https://world.hey.com/kostac/spot-the-slop-a-ui-designer-s-guide-to-fixing-ai-defaults-4c448c9c)
- Real names and specific numbers ("8,432 partners") instead of "John Doe" and round numbers. Use real screenshots, not decorative images. Use one illustration system or none. — [Anti AI slop ban list](https://github.com/Laith0003/ux-skill/wiki/Anti-AI-slop-ban-list)
- Generic output comes from missing constraints. Encode design rules as hard constraints and generate against a shared system, not one screen at a time. — [Product Hunt: Baroque](https://www.producthunt.com/p/baroque/ai-design-tools-don-t-have-bad-taste-they-have-no-taste-that-s-worse) (search snippet; vendor)
- As generation becomes effectively free, design value moves from execution to judgment. — [UX Collective: AI made everyone a creator, not a designer](https://uxdesign.cc/ai-made-everyone-a-creator-not-a-designer-e28deb6e603b) (search snippet)
- Specificity test: could someone identify the product without its brief? — [Built In](https://builtin.com/articles/ai-design-slop-era)

### Inferences
Concrete practice for Briefcase:
- Mock up with real BGer data from the Q2 2026 crawl. Show real case numbers, real dates, real Rechtsgebiet labels (UVG, IVG) and a real excerpt. Never use lorem ipsum or "Case #1234".
- Pick a reference system before building, for example the Swiss federal design system (CD Bund) as a tone reference for typography and restraint, or a printed legal reporter (BGE volumes) for a serif reading layout.
- One accent colour. Write the tokens down (`--accent`, `--relevant`, `--warning`) before any component work.
- Show precise numbers: "14 relevante Urteile, 3 neu seit 1. Juni 2026", not "Dozens of insights".
- The jury test: would a Suva lawyer recognise their own workflow on the first screen?

### Gaps
- I found no first-party essay from Linear, Stripe or similar on avoiding AI slop. Those names appear only as reference sites in third-party advice.
- I did not verify a CD Bund (Swiss federal corporate design) public spec in this session.

## 5. Short, plain UI copy for lawyers

### Takeaway
Plain language works for experts and lawyers too. MIT research shows lawyers understand and prefer plain-English versions of legal documents, and NN/g found experts want short, scannable text. Use GOV.UK limits (split sentences over 25 words, sentence case, no negative contractions, no "&"), keep technical terms where they are needed, and write NN/g-length sentences (15 to 20 words at most; UI microcopy much shorter).

### Cited Findings
- NN/g (Hoa Loranger, 2017) studied domain experts in science, technology and medicine:
  - Experts want quick summaries, familiar terms, clear headings and concise writing.
  - They leave pages with unfamiliar branded or invented terms.
  - Interrupting to explain concepts experts already know risks alienating them.
  - Guidance figures: web copy under 50% of the words used in print; sentences of no more than 15 to 20 words; about a 10th to 12th grade reading level for experts. — [NN/g: The Myth of Plain Language / Even experts prefer plain language](https://www.nngroup.com/articles/plain-language-experts/)
- MIT (Eric Martínez et al., 2023): lawyers recall and understand legal documents better than non-lawyers, but still understand plain-English versions more easily. In a follow-up, more than 100 lawyers rated plain-English versions higher in quality, more likely to be signed by clients, and no less enforceable. — [MIT News](https://news.mit.edu/2023/new-study-lawyers-legalese-0529); [Scientific American](https://www.scientificamerican.com/article/even-lawyers-dont-understand-legalese-new-study-shows/) (search snippet)
- GOV.UK rules:
  - "Check sentences with more than 25 words to see if you can split them."
  - "Always use sentence case, even in page titles and service names."
  - Avoid negative contractions (write "cannot").
  - Use "and", not "&".
  - Use "to" in date and time ranges, not dashes.
  - "Legal content can still be written in plain English."
  - "Use technical terms where you need to. They're not jargon."
  - Publish a plain-English summary for legal jargon. — [GOV.UK A to Z style guide](https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/style-guides/a-to-z-style-guide/)
- Swiss Federal Chancellery (Bundeskanzlei): the Sprachdienste publish "Schreibweisungen" for official federal texts, a gender-inclusive language guide (3rd ed.), recommendations on anglicisms (March 2020), a Botschaftsleitfaden (April 2026) and a note on Behördenbriefe. Its Gesetzessprache document stresses that legal texts must be understandable. — [BK Gesetzessprache PDF](https://www.bk.admin.ch/dam/bk/de/dokumente/sprachdienste/sprachdienst_de/Gesetzessprache.pdf.download.pdf/Gesetzessprache.pdf); [BK Empfehlungen Anglizismen](https://www.bk.admin.ch/dam/bk/de/dokumente/sprachdienste/empfehlungen-anglizismen-maerz-2020.pdf.download.pdf/empfehlungen-anglizismen-maerz-2020.pdf); [BK Merkblatt Behördenbriefe](https://www.bk.admin.ch/dam/de/sd-web/MZboVMAV5D-v/merkblatt-behoerdenbriefe.pdf); [BK Leitfaden geschlechtergerechte Sprache](https://www.bk.admin.ch/dam/bk/de/dokumente/sprachdienste/leitfaden-geschlechtergerechte-sprache.pdf.download.pdf/leitfaden_geschlechtergerechte_sprache_3aufl.pdf) (titles from search results; contents not read)
- Zurich canton's Leichte Sprache rules: short sentences, avoid subordinate clauses, split long sentences. — [zh.ch](https://www.zh.ch/de/webangebote-entwickeln-und-gestalten/inhalt/barrierefreiheit/regeln-fuer-leichte-sprache.html) (search snippet; this is Leichte Sprache, simpler than lawyers need)

### Inferences
Microcopy rules for Briefcase:
- Labels: 1 to 3 words, verb first. Examples: "Urteile suchen", "Zusammenfassung kopieren", "Als relevant markieren".
- Helper and empty-state text: one sentence, 12 words or fewer.
- Summaries: sentences of 20 words or fewer, front-loaded with the result (Dispositiv) first, and a fixed structure (Sachverhalt, Erwägungen, Ergebnis, Relevanz für Suva).
- Keep legal terms exact (e.g. "Kausalzusammenhang", "Integritätsentschädigung", "Rückweisung"). Don't explain terms lawyers already know. Do explain Briefcase's own scores (e.g. "Relevanz 0.82: warum?").
- No invented brand jargon inside the tool. "Briefcase" is the product name. Features get plain names ("Suche", "Liste", "Export"), not names like "Insight Engine".
- Avoid anglicisms in DE/FR UI where a standard term exists, per the BK recommendations on anglicisms. Use Swiss spelling (ss, not ß).
- Sentence case, "und" instead of "&", ranges written with "bis" / "au".

### Gaps
- I did not read the full text of the Bundeskanzlei Schreibweisungen. I have no sourced Swiss figure for sentence length in German or French.
- I did not reach the NN/g microcopy-specific articles (e.g. on error messages or button labels) in this session. The NN/g figures above come from the experts article only.
- No source found specifically on UI copy for Swiss lawyers or court-database tools.

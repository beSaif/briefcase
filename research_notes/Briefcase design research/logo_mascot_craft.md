# Logo and mascot craft for "Briefcase" (hand-drawn and low-poly 3D, ~1 day)

Scope: how to make a credible logo + mascot (likely a briefcase character) for the Briefcase legal-tech prototype for Suva, without it reading as AI-generated. Primary evidence is the two sprintd-winning repos (local clones under `/private/tmp/claude-502/-Users-saif-Work-suva/e5e1f1a6-9fe8-4840-9beb-bfc423c74354/scratchpad/winners/`), the team's playbook (`/Users/saif/Work/hackathon-playbook/`), and library/tool docs. Repo paths below are relative to each repo root.

Source shorthand:
- BT = [github.com/M4tteoo/bantender](https://github.com/M4tteoo/bantender) (sprintd Zurich, Oct 2026, 1st)
- VP = [github.com/M4tteoo/vampere](https://github.com/M4tteoo/vampere) (sprintd Basel, Nov 2026, 1st)
- PB = local playbook `/Users/saif/Work/hackathon-playbook/` (teardown/ANALYSIS.md, web/sketch.css, web/SketchDefs.tsx, web/motion.css, prompts/03-mascot-and-assets.md)

---

## Q1. How the two winning teams made their logo and mascot assets, and what makes them look intentional

### Takeaway
bantender used Gemini for both the logo and the ink-brush bartender, then constrained, cropped and integrated them (multiply blend, sticker outline, a favicon cut from the logo); its "hand-drawn" feel in the UI is pure CSS/SVG, not images. Vampère did the opposite: a wordmark drawn as SVG paths by Python scripts (five documented options, then a final "meter" concept), a 36-asset low-poly kit built by headless-Blender Python with triangle budgets, and a full rigged character rendered in Cycles in 7 poses at identical framing. Both look intentional because one idea (bartender / energy vampire) is pushed into every asset, the palette is two or three colours, and assets are cut and composited to sit flush in the UI.

### Cited Findings

**bantender: logo**
- The logo source is `Gemini_Generated_Image_blqy5jblqy5jblqy.jpg` (2880x1440). Its bytes contain a Google C2PA manifest (`urn:c2pa:...`, "Google C2PA Media Services 1P ICA G30", "Google LLC"), which confirms it came out of Gemini. — [BT](https://github.com/M4tteoo/bantender), file `Gemini_Generated_Image_blqy5jblqy5jblqy.jpg` (checked locally with `strings`)
- The image (viewed): a heavy, soft-serif bold lowercase wordmark "bantender" in black on off-white, with the "n" in Equans-style green, and the "b" sitting on a stack of paper drawn in engraving-style cross-hatching (the "tender" documents). Only black, one green and paper white. — [BT](https://github.com/M4tteoo/bantender), files `Gemini_Generated_Image_*.jpg`, `bantender_logo_transparent.png`
- Pipeline visible in the files: Gemini JPG (2880x1440) → `bantender_logo_transparent.png` (same 2880x1440, background removed) → `frontend/public/bantender-logo.png` (1200x313, tight crop) → `favicon.png` (64x64) and `apple-touch-icon.png` (180x180), which keep only the "b on the paper stack". The code comment says the app logo is "cropped from bantender_logo_transparent.png". — [BT](https://github.com/M4tteoo/bantender), `frontend/src/components/Sketch.tsx`, `frontend/public/`
- The favicon (viewed at 64px) is still readable as a black "b" on hatched paper; the hatching turns to grey noise at that size. — [BT](https://github.com/M4tteoo/bantender), `frontend/public/favicon.png`

**bantender: mascot "Esteban"**
- `bartender.png` (500x580) is a loose black ink-brush illustration with grey washes: moustached bartender with bow tie pouring through a funnel into a bottle. No generator metadata survives in the PNG; the team's teardown records "Gemini for the bartender illustration". — [BT](https://github.com/M4tteoo/bantender) `frontend/public/bartender.png`; PB `teardown/ANALYSIS.md`
- They did not cut it out: on the landing page it is placed with `mix-blend-multiply`, so its white background vanishes on the white/paper page. — [BT](https://github.com/M4tteoo/bantender), `frontend/src/components/Landing.tsx` (line ~109)
- `esteban-sticker.png` (440x519) is the same drawing with a white die-cut outline and a thin grey outer edge, i.e. a "sticker". It is used at ~44px high as the chat launcher and next to answers. — [BT](https://github.com/M4tteoo/bantender), `frontend/public/esteban-sticker.png`, `frontend/src/components/Assistant.tsx`
- Only one mascot drawing exists; states ("waiting for your tender", "The usual?", "reading…") are carried by speech bubbles, not by different poses. An idle `bob` keyframe (translateY -3px, rotate ±1deg, 3.2s) animates it. — PB `teardown/ANALYSIS.md`, `web/motion.css`; [BT](https://github.com/M4tteoo/bantender) `frontend/src/index.css`
- Intro: mascot centred, "bantender × Equans" below it; then the logo flies to the top-left header (26px high) and Equans fades. — [BT](https://github.com/M4tteoo/bantender) `frontend/src/components/Landing.tsx`; PB `teardown/img/bantender-intro.png` (viewed)

**bantender: sketch effects in CSS/SVG (no images)**
- `--sketch` is an inline SVG data-URI of a rectangle drawn twice with cubic Béziers (stroke 2.2 at 0.8 opacity, then 1.2 at 0.35 opacity, slightly offset), applied as `border-image: var(--sketch) 18 / 9px stretch` with `border: 9px solid transparent` and `background-clip: padding-box`. A green variant marks active cards. — [BT](https://github.com/M4tteoo/bantender) `frontend/src/index.css` lines 34–79; PB `web/sketch.css`
- Hand-drawn buttons via asymmetric elliptical radii: `border-radius: 14px 9px 12px 8px / 8px 12px 9px 14px`; tags additionally `rotate(-2deg)`; slider thumbs `border-radius: 50% 45% 55% 48%`. — [BT](https://github.com/M4tteoo/bantender) `frontend/src/index.css` lines 100, 151, 165–166, 266
- Two global SVG filters: `#pencil` = `feTurbulence fractalNoise baseFrequency=0.04 numOctaves=2 seed=7` → `feDisplacementMap scale=2.4` (graph strokes), with `filterUnits="userSpaceOnUse"` because percentage regions on a 0x0 SVG or objectBoundingBox on straight lines make strokes vanish; `#marker` = anisotropic noise `baseFrequency="0.09 0.35"`, `scale=3.5` (rough highlighter edges). — [BT](https://github.com/M4tteoo/bantender) `frontend/src/components/Sketch.tsx`; PB `web/SketchDefs.tsx`
- Highlighters over the PDF: `mix-blend-mode: multiply`, `skewX(-4deg)`, uneven radius, `filter: url(#marker)`, one colour per evidence level (read / derived / assumed / missing), so the sketch style carries meaning. — [BT](https://github.com/M4tteoo/bantender) `frontend/src/index.css` lines 145–155; PB `teardown/ANALYSIS.md`
- Header rule is a single hand-wobbled SVG path (`M0 3 C 150 1.5, 300 4.5, 500 3 S 850 1.8, 1000 3.2`, stroke 1.4, opacity 0.55). Body text stays Inter; no handwriting font. — [BT](https://github.com/M4tteoo/bantender) `frontend/src/components/Landing.tsx`, `frontend/package.json`

**Vampère: logo**
- `design/logo/make_logos.py` generates `vampere-logo-options.svg`: five wordmark options with "letters drawn as paths (no font dependency)", monoline glyphs on a 100-unit cap height, rounded caps/joins, a hand-kerned V/A pair. Each option has a one-line rationale ("01 Fang: The V is a red canine dipping below the baseline… the vampire is the only thing that bites"; "04 Cape: … Strong at small sizes"). — [VP](https://github.com/M4tteoo/vampere) `design/logo/make_logos.py`, `vampere-logo-options.png` (viewed)
- Final logo `make_meter.py`: VAMPÈRE on the tiles of an energy-meter counter, last tile red and "caught mid-roll"; an animated SVG version; in-app it is an inline React SVG (`VampereLogo.tsx`) whose red wheel rolls once. Palette: ink `#121314`, paper `#FFFFFF`, accent `#D7263D`. — [VP](https://github.com/M4tteoo/vampere) `design/logo/make_meter.py`, `web/src/ui/VampereLogo.tsx`, `vampere-meter.png` (viewed)
- Favicon is a separate 64x64 SVG: just the red tile with a white "E", stroke-width 17 in glyph units, i.e. one bold element, two colours. — [VP](https://github.com/M4tteoo/vampere) `web/public/favicon.svg`

**Vampère: mascot "Wattson" and 3D kit**
- `Vampire.png` (2000x2000) and `Pose_PNG/01–07` (1200x1500 each: waves, hides in cape, thinks, talks, searches, scared, holds sign) contain Blender Cycles render metadata (`cycles.ViewLayer.samples`, `render_time`). README: "The character was modelled and animated in Blender." He is a fully rigged, textured (fabric) cartoon character, not low-poly. — [VP](https://github.com/M4tteoo/vampere) `README.md`, `Pose_PNG/` (viewed 01, metadata via `strings`)
- Poses were cropped to 390x426 with a deliberate 15% margin per side plus bottom bleed; a CSS mask makes him "pop out" of a circle (head above, body clipped by the circle). A `--color-vampire: #beb7ad` token matches the render background so avatar and clip "blend without borders". Pose is chosen from app state (hello on new chat, think while pending, talk on answer, scared on prompt injection, hide when assistant is down). — [VP](https://github.com/M4tteoo/vampere) `web/src/ui/Chat.tsx` lines 55–80, `web/src/index.css` line 23
- A rendered animation (`Animazioni/Caduta_Cartello.mov`, 66 MB) was re-encoded for the landing as `caduta-cartello-02.webm` (290 KB) plus an HEVC `.mov` for Safari, and hands off to the live logo. — [VP](https://github.com/M4tteoo/vampere) `Animazioni/`, `web/public/landing/`, `web/src/intro/Landing.tsx`
- The 3D office kit: `design/blender/build.py` (run `blender -b -P design/blender/build.py`) loops over `kit/*.py`, each declaring `SIZE`, `PARTS` (named, state-changing parts) and `BUDGET` (e.g. chair 3000 triangles); `export_glb` normalises to the size envelope, joins meshes, counts loop triangles and raises if over budget, then `bpy.ops.export_scene.gltf(export_format='GLB')`. 36+ GLBs; ~1,250 lines across `kit/`. — [VP](https://github.com/M4tteoo/vampere) `design/blender/build.py`, `design/blender/kit/common.py`, `kit/chair_task.py`
- Helpers in `common.py`: a 15-colour hex palette converted to linear RGB, Principled roughness 0.85, `box()` = cube + applied bevel modifier (radius ~0.03, 2 segments, harden normals), `loft()` (stack of ellipses), `turned()`, `rod()`, `slab()`, `panel()`. Previews: Cycles, 16 samples + denoise, transparent film, sun light, orthographic 35° camera, contact sheet. — [VP](https://github.com/M4tteoo/vampere) `design/blender/kit/common.py`, `design/blender/previews.py`, `workstation-preview.png` (viewed)
- In the web scene: instancing, `frameloop="demand"`, no live shadows, contact shadows only. — PB `teardown/ANALYSIS.md`, `prompts/03-mascot-and-assets.md`

**Team's prior notes**
- Playbook prompt for an image model: one character, one style ("black ink illustration on white / soft 3D clay toy, pastel"), 6 poses, "Same framing and scale in every image, head in the same spot, plain white background", then remove backgrounds and save `public/mascot/pose-<state>.png`. — PB `prompts/03-mascot-and-assets.md`
- Teardown warning: "Their signature (mascot + sketch / toy style + spinner verbs) is now familiar to sprintd judges." — PB `teardown/ANALYSIS.md`

### Inferences
- bantender's AI images avoid the "AI look" mostly through style choice: flat black ink + one spot colour, no gradients, no glossy 3D, no glow, no busy background. Ink brushwork hides small anatomical oddities that would be obvious in a polished render. Single image only, so no cross-pose consistency problem.
- Integration does a lot of the work: multiply-blend instead of a cutout halo, a die-cut sticker frame, the logo cropped to a mark for the favicon, and the logo animating into place.
- Vampère's character is a big time sink (rigging, cloth, 7 renders, an animation). It most likely took one team member a large share of the weekend, or started from an existing base mesh; the repo does not say which (see Gaps). The office kit is the reproducible part: ~20–40 lines of Python per asset.
- For Briefcase, copying either signature 1:1 (ink bartender style or a 3D toy kit) risks looking derivative to the same judges; borrow the *method*, change the medium details.

### Gaps
- Exact Gemini prompts and how many generations bantender discarded are not in the repo (single squashed commit "Updated readme").
- Whether Wattson was modelled from scratch or from a purchased/base character is not stated beyond "modelled and animated in Blender"; the polygon count and rig are not in the repo (no .blend).
- bartender.png provenance rests on the team teardown note; the PNG has no C2PA (metadata likely stripped by export).

---

## Q2. Hand-drawn web techniques: which read as credible and which as gimmicky

### Takeaway
Credible: real ink scanned or drawn once and vectorised (or multiplied onto the page), low-amplitude SVG displacement (scale ~2–4) on strokes only, double-stroked `border-image` boxes, asymmetric radii, variable-width strokes from perfect-freehand. Gimmicky: animated "boiling" on everything, handwriting fonts for body text, high rough.js roughness on data, sketch effects on numbers. All relevant libraries are MIT; potrace is GPL (fine as a dev tool).

### Cited Findings
- Rough.js: "small (<9kB gzipped) graphics library that lets you draw in a sketchy, hand-drawn-like style", canvas or SVG output, options `roughness`, `bowing`, `fill`, `strokeWidth`; MIT licence, ~21.5k stars. — [roughjs.com](https://roughjs.com/); [GitHub rough-stuff/rough](https://github.com/rough-stuff/rough)
- Author's algorithm write-up: hand-drawn lines "are never straight and often develop a bowing curvature", and "no two shapes will be exactly the same" (each render is randomised; fix a `seed` for stable output). — [shihn.ca, Algorithms behind RoughJS](https://shihn.ca/posts/2020/roughjs-algorithms/)
- perfect-freehand: "Draw perfect pressure-sensitive freehand lines", variable-width strokes as an outline polygon from input points; MIT, ~5.8k stars; it is the stroke engine behind tldraw (author Steve Ruiz). — [GitHub steveruizok/perfect-freehand](https://github.com/steveruizok/perfect-freehand), [perfectfreehand.com](https://perfectfreehand.com)
- Excalidraw is MIT; its old hand-drawn font Virgil is SIL OFL 1.1 and has been replaced by "Excalifont". — [GitHub excalidraw/excalidraw](https://github.com/excalidraw/excalidraw); [GitHub excalidraw/virgil](https://github.com/excalidraw/virgil)
- feTurbulence + feDisplacementMap: "The turbulence field drives distortion; the displacement map applies it"; animating the parameters every few ms yields a "boiling" line effect. — [Camillo Visini](https://camillovisini.com/coding/simulating-hand-drawn-motion-with-svg-filters)
- Developers have reported performance problems with these filter-based hand-drawn animations. — [BigGo summary of discussion](https://finance.biggo.com/news/202507211315_SVG_Filter_Performance_Issues) (secondary source)
- The same filter pair is used for pencil-like map lines in SVG. — [Here Dragons Abound](https://heredragonsabound.blogspot.com/2020/02/creating-pencil-effect-in-svg.html), [bram.us](https://www.bram.us/2020/03/30/creating-a-pencil-effect-in-svg/)
- bantender's working values: pencil `baseFrequency 0.04, numOctaves 2, scale 2.4`; marker `baseFrequency "0.09 0.35", scale 3.5`; static (not animated); applied to graph strokes and highlighters only. — [BT](https://github.com/M4tteoo/bantender) `frontend/src/components/Sketch.tsx`
- Potrace: GPL v2 or later; input PBM/PGM/PPM/BMP; output SVG, PDF, EPS, DXF, GeoJSON and more; "integrated [into Inkscape] since release 0.40" (Inkscape's Trace Bitmap). — [potrace.sourceforge.net](https://potrace.sourceforge.net/)
- VTracer: raster-to-vector converter in Rust, MIT, handles colour images (Potrace is black/white). — [GitHub visioncortex/vtracer](https://github.com/visioncortex/vtracer)

### Inferences
- Credible rule of thumb from bantender: keep the *content* clean (Inter, crisp numbers, real PDF) and put the hand on the *frame* (borders, highlighters, connectors, mascot). Judges read it as a design choice, not as a toy.
- Real pen beats simulated pen. A 20-minute drawing session with a brush pen or a felt tip on paper, photographed in daylight, thresholded and traced with potrace (`potrace -s -t 4 -a 1.0 in.pbm -o out.svg`, after `magick in.jpg -colorspace gray -threshold 55% in.pbm`) gives genuine stroke irregularity that rough.js cannot fake. Using multiply-blend PNGs (bantender) skips tracing entirely when only raster is needed.
- perfect-freehand is the best fit if Claude Code should *author* the drawing: Claude writes point arrays (with pressure) for each stroke of a briefcase character, `getStroke(points, {size, thinning, smoothing, streamline})` turns them into filled outlines, and the result looks like a brush/marker rather than geometric SVG. Rough.js is better for UI furniture (boxes, arrows, underlines, charts) than for a character.
- Gimmicky signals to avoid: Comic-Sans-style or Excalifont body text; `roughness` above ~1.5 on anything carrying data; boiling animation on idle UI (CPU cost, and distracting on a projector); random rotation on every card; sketch filters on text (hurts legibility).

### Gaps
- No controlled study found on how judges or users perceive "sketch" vs "clean" styles; the credibility ranking above is inference from the winning repos and practitioner write-ups.
- Did not verify current perfect-freehand option defaults against the README (only licence and description).

---

## Q3. Low-poly 3D route: Blender Python, toon shading, pose renders, three.js / r3f

### Takeaway
A briefcase is the ideal low-poly mascot: a bevelled box, a handle (torus or bent rod), two clasps and eyes, maybe 1–3k triangles, buildable from Vampère's `common.py` helpers in one Python file. The lid opening is a free "mouth" for talk/think poses. Render poses headless to transparent PNG (cheapest, robust on judges' laptops) or ship one GLB in r3f with `frameloop="demand"` if interaction matters.

### Cited Findings
- Vampère's pattern: `blender -b -P build.py`; one file per asset with `SIZE`, `PARTS`, `BUDGET`; `export_glb` raises when triangles exceed the budget; previews in Cycles at 16 samples with denoising, transparent film, orthographic 35° camera. — [VP](https://github.com/M4tteoo/vampere) `design/blender/build.py`, `kit/common.py`, `previews.py`
- Flat "clay toy" look without toon shading: base colour from a small hex palette, Principled roughness 0.85, bevelled edges with harden normals, sun + soft world light (`workstation-preview.png`). — [VP](https://github.com/M4tteoo/vampere) `design/blender/kit/common.py`, `previews.py`
- Toon shading in EEVEE: Diffuse BSDF → Shader to RGB → Color Ramp (interpolation Constant) → Emission. "Shader to RGB is EEVEE only"; in Cycles use the Toon BSDF instead. — [geturna.com cel shading guide](https://geturna.com/en/guides/cel-shading-blender); [gskinner on Shader to RGB](https://medium.com/gskinner-team/blender-shader-to-rgb-node-c5d19b37b55f)
- Using a constant Color Ramp on image data in Cycles gives "very pixelated borders between the colors". — [Blender StackExchange](https://blender.stackexchange.com/questions/344052/is-there-a-shader-to-rgb-alternative-for-cycles-rendering)
- r3f: "set the canvas `frameloop` prop to `demand`. It will render frames whenever it detects prop changes"; `invalidate()` "merely requests a new frame"; "Each mesh is a draw call … no more than 1000 as the very maximum, and optimally a few hundred or less"; instance repeated objects. — [R3F docs, Scaling performance](https://r3f.docs.pmnd.rs/advanced/scaling-performance)
- react-three-fiber is MIT. — [GitHub pmndrs/react-three-fiber](https://github.com/pmndrs/react-three-fiber)
- Team teardown: "Heavy 3D: crawls without a GPU." — PB `teardown/ANALYSIS.md`

### Inferences (time costs are estimates, not measured)
- Briefcase body from Vampère helpers: `box("body", (0,0,.2), (.5,.16,.36), "Leather", radius=.04, segments=3)`, lid as a second box hinged on an empty at the back edge, handle as `rod()` segments or a half torus, clasps as small bevelled boxes in brass, eyes as two flattened spheres or emissive discs on the front, optional legal "§" tag or a paper sheet sticking out of the lid (the "brief"). Budget 2,000–3,000 triangles, like Vampère's chair.
- Poses without a rig: put lid rotation, eye scale (blink/wide), body tilt and a paper prop in a Python dict per pose; loop, set transforms, `bpy.ops.render.render(write_still=True)` with `film_transparent=True`. Six poses (hello, reading, thinking, talking, found-it, worried) then cost one script run.
- Estimated time: first model + materials + camera via Claude Code ~1.5–2.5 h including iteration on looks; each extra pose ~10–15 min to define and review once the scene exists; render at 16 samples, 800x1000, seconds to a minute per pose on a laptop. A rigged, cloth-simulated character like Wattson is out of scope for 1 day.
- Pick EEVEE + Shader-to-RGB for a cel look with 2–3 flat tones (fewer AI-ish gradients), or Vampère's Cycles clay look; do not mix. Add a Freestyle or inverted-hull outline only if it matches the UI's line weight.
- Live r3f only for one clear payoff (e.g. the briefcase opens and a summary slides out on hover). Otherwise PNG/WebM is faster, lighter and safer on a projector laptop.

### Gaps
- Did not benchmark render time or Blender version-specific API differences (e.g. Principled BSDF input names changed in Blender 4.x; Vampère uses `"Emission Color"`, the 4.x name).
- No source found for typical triangle budgets for web mascots; the 2–3k figure is taken from Vampère's furniture budgets.

---

## Q4. Logo design principles for a small wordmark + mark, and hand-drawn tech logo examples

### Takeaway
Make the mark and the wordmark separately: a single bold mark with strokes ≥2px at 16px, at most two colours, tested on white and dark tabs; a wordmark from a characterful open-licence typeface converted to paths with one deliberate twist tied to the pun. Both winners followed this (bantender's "b on paper stack" favicon, Vampère's red "E" tile).

### Cited Findings
- "Lines under 2 pixels wide effectively disappear at favicon scale." "Two colors maximum for the icon itself works best… More than three almost never succeeds at 16x16." "The most effective favicons use a single, bold element… a fundamentally simple concept from the start." Test on white, dark grey (inactive tabs) and themes; "Chrome's favicon uses a simplified version of their full logo." — [Premium Favicon blog, Favicon Design Principles](https://www.premiumfavicon.com/blog/favicon-design-principles) (vendor blog, Mar 2026)
- "A wordmark or detailed logo that works at 200px wide usually turns into a blur at 16px. Simplify it into a mark or initial instead." — [xiconeditor guide](https://www.xiconeditor.com/HowToCreateFavicon.aspx)
- Designers recommend a separate favicon when the logo has a lot of detail. — [Letteringworks](https://www.letteringworks.com/blog/faviconfix)
- Vampère documented five wordmark concepts, each tied to the name's pun (fang, spark, dawn gradient, cape, power down), before choosing; option 04 is labelled "Strong at small sizes". Favicon is the single red tile with a white E. — [VP](https://github.com/M4tteoo/vampere) `design/logo/vampere-logo-options.png`, `web/public/favicon.svg`
- bantender: black wordmark with one green letter, an illustrated detail only on the first letter, which becomes the favicon. — [BT](https://github.com/M4tteoo/bantender) `frontend/public/`
- Hand-drawn tech identities that are well regarded and open: Excalidraw (MIT app, hand-drawn font Virgil under OFL, now Excalifont), tldraw built on perfect-freehand strokes. — [excalidraw](https://github.com/excalidraw/excalidraw), [virgil](https://github.com/excalidraw/virgil), [perfect-freehand](https://github.com/steveruizok/perfect-freehand)

### Inferences
- Briefcase concepts that encode the pun "brief of a case": (a) a briefcase whose body is a folded page with three summary lines (brief) and a clasp shaped like § (law); (b) the wordmark "brief|case" with "brief" in ink and "case" in the accent, or a short underline/marker swash under "brief" only (the summary is the point); (c) the handle drawn as a text-cursor bracket or a paperclip. Generate 3–5 options as SVG by script (Vampère's method), put each on a contact sheet with one-line rationale, pick with the team in 10 minutes.
- Favicon: the briefcase silhouette only, 2 colours, filled body with a single negative-space line for the lid; hand-tune at 16/32px rather than downscaling.
- Do not use Suva's own logo, red-and-white wordmark styling or anything that reads as an official Suva product; show "Briefcase × Suva" side by side only as bantender did with Equans (separate logos, a "×").
- Palette: ink + one accent + paper. Check the accent against Suva's brand colours so it complements rather than imitates (not researched here).

### Gaps
- Did not find an authoritative design-school source (e.g. a book or a well-known studio) on 16px design; the favicon guidance comes from vendor blogs. Treat specific numbers as rules of thumb.
- Suva's brand guidelines were not researched.

---

## Q5. Directing an image model at dev time so output does not look AI-generated (or why to avoid it)

### Takeaway
It can work (bantender won with Gemini images) if the style is constrained to flat ink or a single spot colour, the output is treated as a sketch to integrate (crop, background removal or multiply blend, sticker frame), and nobody relies on cross-image consistency. The risks: the file carries Google C2PA metadata and an invisible SynthID watermark, multi-pose consistency is weak, and the "soft 3D clay" look is now a recognisable AI default. For Briefcase, the safer path is human or Claude-authored vectors, with an image model at most for mood exploration. Check HackApertus rules: per the team memory, only open-weights helpers are allowed *at runtime*; dev-time assets are a separate question to confirm with organisers.

### Cited Findings
- bantender's Gemini logo JPG contains a C2PA manifest signed by Google ("Google C2PA Media Services 1P ICA G30"). — [BT](https://github.com/M4tteoo/bantender) `Gemini_Generated_Image_blqy5jblqy5jblqy.jpg` (local `strings` check)
- Google says it has integrated SynthID into its generative media models, "watermarking over 100 billion images and videos". — [Google blog](https://blog.google/innovation-and-ai/products/identifying-ai-generated-media-online/); [Google DeepMind SynthID](https://deepmind.google/models/synthid/)
- A secondary explainer states Gemini's visible badge is optional but SynthID and C2PA remain embedded. — [sketchto.com](https://www.sketchto.com/posts/ai-research/ai-image-watermarks-visible-invisible-c2pa) (secondary, not verified against Google docs)
- OpenAI also attaches C2PA provenance metadata to images from its tools. — [OpenAI help center](https://help.openai.com/en/articles/8912793-provenance-signals-in-content-processed-by-openai-tools)
- Team playbook prompt asks for "Same framing and scale in every image, head in the same spot, plain white background" to make poses swappable. — PB `prompts/03-mascot-and-assets.md`
- bantender used only one mascot image and expressed state through text bubbles; Vampère, which had 7 poses, rendered them from one 3D model. — [BT](https://github.com/M4tteoo/bantender), [VP](https://github.com/M4tteoo/vampere) `web/src/ui/Chat.tsx`

### Inferences
- If an image model is used: name a concrete medium ("black brush-pen line drawing on white paper, single green spot colour, no shading gradients, no background, no text"), ask for a *line drawing to trace*, generate many, pick one, then trace (potrace) and redraw problem areas by hand or with Claude-edited SVG. Tracing strips raster metadata, but the honest move is to say in the README how assets were made; judges who know the bantender story will recognise the Gemini-ink look.
- AI tells to avoid (practitioner consensus, not a cited study): glossy plastic/clay sheen, soft rim-light glow, over-detailed textures, symmetric centred compositions, near-miss lettering, extra fingers, inconsistent outfits between poses. A briefcase character conveniently has no hands or face anatomy to get wrong.
- For poses, image models are the weakest route; a vector or Blender model gives perfect consistency for free.

### Gaps
- The Medium article "Why Does All AI Art Look Like That?" could not be scraped (paywall/empty), so specific "AI tells" are not sourced; listed as inference.
- Did not confirm whether HackApertus or sprintd rules restrict dev-time generated assets.

---

## Recommended pipeline for Briefcase (synthesis for the report writer)

Hand-drawn route (recommended default, ~3–4 h total, one person):
1. 20 min: three logo concepts as SVG paths by a Python/Node script (Vampère method), contact sheet with rationale; pick one.
2. 45–60 min: mascot. Either draw 6 poses by hand with a brush pen inside pre-printed boxes (head/handle at the same spot), photograph, `magick … -threshold` → `potrace -s` → clean in Inkscape/Figma; or have Claude Code write perfect-freehand point arrays per pose and render SVG. Two colours: ink + accent.
3. 30 min: favicon hand-tuned at 16/32/180px; `apple-touch-icon.png`.
4. 30–45 min: UI hand touches from PB `web/sketch.css` + `SketchDefs.tsx` (pencil boxes, uneven radii, multiply highlighters, static filters), Inter for text.
5. 15 min: integration polish: sticker frame or multiply blend, idle bob, logo settle animation (PB `web/motion.css`).

Low-poly 3D route (~4–6 h, one person comfortable with Blender):
1. Reuse Vampère's `common.py` approach (MIT status of that repo not checked; write own helpers rather than copy).
2. One `briefcase.py` with body/lid/handle/clasps/eyes, triangle budget ~2.5k, palette of 3–4 flat colours, EEVEE Shader-to-RGB toon or clay Principled.
3. Pose dict → transparent PNG renders (6 poses); optional 2–3 s turntable or "lid opens, page slides out" WebM for the intro.
4. Optional live GLB in r3f with `frameloop="demand"` for a single interaction.

Libraries and licences: rough.js MIT; perfect-freehand MIT; Excalidraw MIT; Virgil font OFL-1.1; react-three-fiber MIT; VTracer MIT; Potrace GPL-2.0+ (CLI tool only, nothing shipped); Blender GPL (tool; renders and exported GLBs are your own).

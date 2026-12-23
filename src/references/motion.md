# Animation

An animation is rendered to its own file, then placed in the reel:
- **over the video:** `.mov` with transparency → `overlay` scene
- **full screen:** `.mp4` → `clip` scene

## Choose one engine

| | HyperFrames (default) | Remotion |
|---|---|---|
| Written in | HTML, CSS, any seekable animation | React |
| License | Apache-2.0, free for everyone | Free for individuals, non-profits and companies of up to 3 employees. Larger companies must buy a license |
| Choose when | Anything, unless there is a reason not to | The user already works in Remotion or React |

Before the first Remotion project, tell the user about the license and ask whether they qualify. Do not decide for them. Use one engine per video.

## Make one

```
reel.py motion new motion --engine hyperframes
reel.py motion render motion --data price.json -o price.mov
```

Make one project per video or series and reuse it: one data file per animation. The first render downloads the engine, and a browser if there is none, so tell the user before starting.

`data.json` holds everything a ready-made template needs:

| `template` | Fields | Use |
|---|---|---|
| `kinetic` | `text`, `highlight` (words from the text) | A hook of three to six words |
| `counter` | `label`, `from`, `value`, `suffix` | A price or a real count |
| `chart` | `label`, `bars`: `[{"label", "value"}]` | Two to five real numbers |

All templates also take `duration`, `fps` (same as the reel), `transparent`, `y` (0 top to 1 bottom) and `colors`. Copy `colors` from the reel's `brand`. The numbers in the sample file are placeholders: replace them with real ones. For darija, check the file with `reel.py darija price.json`.

A `counter` with `from` higher than `value` reads as a price cut. Use it only when the old price was real.

## Design your own

Edit the project, not the skill. In HyperFrames add a function to `templates` in `index.html`; in Remotion add a component to `templates` in `src/Motion.jsx`. The rules are the same for both:

1. The picture depends on the time only. No timers, no `Math.random()`, no CSS transitions, no network requests.
2. Everything local: put images in `assets/` (HyperFrames) or `public/` (Remotion, through `staticFile`).
3. Animate whole Arabic words. Splitting a word into letters breaks the joins.
4. Keep content between 230 and 1230 px from the top, and 90 px from the sides.
5. One movement at a time. Enter in under half a second, then hold still long enough to read.

GSAP, Lottie or Three.js also work in HyperFrames. For larger HyperFrames films, its own skills go deeper: `npx skills add heygen-com/hyperframes`.

## Check

Place the animation in the reel and look at stills at its start, middle and end with `reel.py still`. Check that it does not cover the face, the product or the captions.

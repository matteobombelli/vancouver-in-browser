# Haze, grading, bloom, motion blur

Asked for by Matteo on 25 December 2026: "fog, colour grading, motion blur, and other cheap graphics tricks". All of it is in `viewer/`; no tile knows of it. `?look=off` shows the city without it, `?blur=off` or the key B leaves only the motion blur out.

- **Haze of fair weather** (`core/day.ts`, in every material with fog): lies low, thins to a third every so many metres up, has the colour of the sky behind it and is brighter towards the sun. The sky (`layers-lib/sky/dome.ts`) uses the same glow (`GLOW`), so there is no edge at the horizon. `layers-lib/interiors/material.ts` sets `vFogRay` itself; it must stay in view space.
- **The last pass** (`layers-lib/sky/finish.ts`), one program for: motion blur, sharpening, bloom, sun shafts, grading, vignette, a little noise against bands. Two small pictures feed it (an eighth of the height, and half of that). The table `LOOKS` holds the grading by the height of the sun; `NOTHING` is for a closed sky.
- **Motion blur** is the camera's own movement only (cars and people do not blur), by the clock and not by the frame: shutter open 14 ms, never longer than 3 % of the picture's height. None when one stands or walks, none after a jump, off by default under "reduced motion".
- **Slow computers** lose bloom, shafts and blur first (`core/quality.ts`, `look`); no shader is built for that.
- **Tools:** `tools/moving.mjs` takes pictures in motion, `tools/passes.mjs` measures what each pass costs.
- **Load:** no slower in Firefox or Edge (measured on 26 December, old city against new).
- **Cost** on the RTX 3070 at 2560x1440: .23 to .34 ms a frame standing, .45 to .8 ms in a fast turn.
- All strengths were set by eye. In fast turns hard edges show a faint pattern of dots.

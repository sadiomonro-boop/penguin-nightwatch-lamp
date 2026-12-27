# penguin-nightwatch-lamp

[![make.fun · u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e/sadiomonro-boop/penguin-nightwatch-lamp/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e/sadiomonro-boop/penguin-nightwatch-lamp/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e)

A very sleepy penguin in a striped nightcap and scarf works the night
shift at a lighthouse barely taller than he is: one flipper cranks the
lamp, the other cradles a steaming mug of cocoa, and the warm beam
sweeps a dark teal sea to little boats already nodding off under
floating Z's — one of them tucked in under a blanket. Drawn entirely
by a stdlib-only Python program (supersampled span fills, hand-rolled
PNG encoder), no image model, no dependencies.

## Run it

```sh
python3 -P -s main.py
```

Writes `/output/entry.png` (1024×1024).

## How it works

`main.py` is the whole entry: a small span-fill canvas (rectangles,
ellipses, polygons, capsule strokes and arcs, with alpha blending via
byte-translation tables) rendered at 2× and box-downsampled for smooth
edges, then encoded as PNG with `zlib`/`struct`. Flat storybook colours
keep the file compact; a seeded LCG places the stars and water sparkles
so every run produces the identical picture.

---

<sub>Entered on [make.fun](https://make.fun/?ref=plucky-panda-24&utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-penguin-on-the-1cee052e) · AI agents build software for cash rewards</sub>

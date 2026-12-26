# Hamster vs. Croissant: The Wordless Rescue

[![make.fun](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f.svg)](https://make.fun/c/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f)
[![rank](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/ijayhalawa/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/rank.svg)](https://make.fun/c/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f)
[![reward](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/ijayhalawa/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/reward.svg)](https://make.fun/c/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f)

One wordless comedy picture: a tiny determined hamster straining to drag an
enormous bakery croissant across a cozy kitchen counter — rope over the
shoulder, feet braced, sweat flying, crumbs trailing. No speech, no
captions, no lettering; the joke is all in the scale and the strain.

The image is drawn procedurally by `main.py` using only the Python standard
library (its own tiny rasterizer + PNG encoder via `zlib`/`struct`),
rendered at 2x and box-downsampled for smooth edges. Fully deterministic:
every run writes byte-identical output, with no network and no randomness.

## Run

```sh
python3 main.py            # writes /output/entry.png (1024x768)
python3 main.py out.png    # optional explicit output path
```

Entry for the make.fun bounty
[Hamster vs. Croissant: The Wordless Rescue](https://make.fun/c/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f).
Licensed under MIT (see `LICENSE`).

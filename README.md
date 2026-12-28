# micro-instrument-models

Thirteen playable instruments in 1.8 MB, learned from 1.35 GB of real recordings, and one 18 KB engine that plays them in a browser or a native app. No samples are shipped: each model is a small set of numbers from which every note is synthesised, at any pitch, length and loudness.

| Instrument | Recordings | Model | vs WAV | vs FLAC | Error on unheard notes |
|---|---|---|---|---|---|
| Violin | 95.1 MB | 178 KB | 534x | 314x | 8.9 -> 5.3 dB |
| Viola | 95.7 MB | 175 KB | 546x | 299x | 6.8 -> 4.6 dB |
| Cello | 102.0 MB | 167 KB | 611x | 316x | 6.6 -> 4.3 dB |
| Contrabass (bowed) | 48.0 MB | 169 KB | 284x | 69x | 7.9 -> 6.2 dB |
| Electric bass | 33.3 MB | 183 KB | 182x | 92x | 11.3 -> 7.3 dB |
| Piano (Steinway B) | 770.1 MB | 172 KB | 4,471x | 1,992x | 7.0 -> 5.7 dB |
| Button accordion | 5.7 MB | 82 KB | 69x | 46x | 5.5 -> 3.9 dB |
| Trumpet | 40.5 MB | 115 KB | 352x | 114x | 6.0 -> 4.8 dB |
| Clarinet | 59.3 MB | 183 KB | 325x | 134x | 9.8 -> 6.8 dB |
| Transverse flute | 41.4 MB | 58 KB | 707x | 409x | 7.3 -> 4.9 dB |
| Recorder | 38.7 MB | 81 KB | 478x | 165x | 9.5 -> 6.7 dB |
| 5-string banjo | 19.0 MB | 181 KB | 105x | 41x | 8.6 -> 6.1 dB |
| Ukulele (tenor) | 3.9 MB | 54 KB | 72x | 45x | 9.5 -> 7.5 dB |
| **All 13** | **1,353 MB** | **1.80 MB** | **752x** | **345x** | |

The last column hides some pitches from training, then compares a sampler (repitch the nearest recording) with this method. Lower is better. The shipped violin, viola and cello models use a recording of every semitone. This is not a codec: a model keeps how the instrument sounds and moves, not the exact waveforms.

## Method

1. **Take the notes apart.** Each recording is split into partials (level and pitch over time) and 20 bands of leftover noise: bow, breath, hammer, pick.
2. **Learn the tone.** A Gaussian process, with a kernel shaped like the physics (string or air column + each harmonic's own trend + a body fixed in absolute frequency), fills in every semitone that was not recorded.
3. **Keep the movement.** How real notes evolve (attack, vibrato, decay, reed beating) is compressed with a truncated SVD. The engine picks the real gesture that best fits each note's pitch, loudness and length.
4. **Put the bow back.** Bowed strings have a grain: the timing of the stick-slip cycle jitters, which shifts harmonic k by a phase proportional to k. Compression smooths it away, so it is measured and re-created with one number per instrument.
5. **Synthesise.** The engine adds these together and sums the partials and noise:

       a_k(t) = 10^((S(pitch, k) + sum_r U_r(k) V_r(t)) / 20),    f_k = k f0 sqrt(1 + B k^2)

Legato, release and some of the attack are hand-written rules, not learned. The equations, usage examples and known limits are in [DETAILS.md](DETAILS.md).

## Contents

- `models/` the thirteen `.ltm` files, with their licences
- `engine/` the C synthesiser (one file, no dependencies) and its WASM build
- `web/` JavaScript library, score player and ABC notation parser
- `train/` analysis, training and test scripts

## Recordings and licences

The models are derived from other people's recordings, so their terms carry over. See [models/README.md](models/README.md).

- **Violin, viola, cello:** TinySOL, by Carmine-Emanuele Cella, Daniele Ghisi, Vincent Lostanlen, Fabien Lévy, Joshua Fineberg and Yan Maresz (Ircam), https://doi.org/10.5281/zenodo.3685367, CC BY 4.0. Credit them if you use these models.
- **Banjo:** Kay 5-String Banjo by Gary Campion (Flame Studios), converted by S. Christian Collins, GPL-3.0-or-later. `models/banjo.ltm` is therefore under the GPL too. Leave that file out if the GPL does not suit your project.
- **All others:** CC0. VSCO 2 Community Edition and VCSL (Versilian Studios), Growlybass (Karoryfer Samples), Button Accordion HN and Ukulele (FreePats).

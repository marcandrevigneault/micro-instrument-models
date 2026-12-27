# micro-instrument-models

Eleven playable instruments in 1.5 MB, learned from 1.2 GB of real recordings, and one 17 KB engine that plays them in a browser or a native app. No samples are shipped: each model is a small set of numbers from which every note is synthesised, at any pitch, length and loudness.

| Instrument | Recordings | Model | vs WAV | vs FLAC | Error on unheard notes |
|---|---|---|---|---|---|
| Violin | 74.4 MB | 163 KB | 456x | 204x | 8.8 -> 5.0 dB |
| Viola | 146.1 MB | 162 KB | 900x | 463x | 6.5 -> 3.9 dB |
| Cello | 30.3 MB | 175 KB | 173x | 112x | 9.3 -> 5.0 dB |
| Contrabass (bowed) | 48.0 MB | 169 KB | 284x | 69x | 7.9 -> 6.2 dB |
| Electric bass | 33.3 MB | 183 KB | 182x | 92x | 11.3 -> 7.3 dB |
| Piano (Steinway B) | 770.1 MB | 172 KB | 4,471x | 1,992x | 7.0 -> 5.7 dB |
| Button accordion | 5.7 MB | 82 KB | 69x | 46x | 5.5 -> 3.9 dB |
| Trumpet | 40.5 MB | 115 KB | 352x | 114x | 6.0 -> 4.8 dB |
| Clarinet | 59.3 MB | 183 KB | 325x | 134x | 9.8 -> 6.8 dB |
| Transverse flute | 41.4 MB | 58 KB | 707x | 409x | 7.3 -> 4.9 dB |
| Recorder | 38.7 MB | 81 KB | 478x | 165x | 9.5 -> 6.7 dB |
| **All 11** | **1,213 MB** | **1.54 MB** | **786x** | **353x** | |

The last column hides some pitches from training, then compares the model with what a sampler does (repitch the nearest recording). Lower is better. The violin recordings also shape the viola's bowing, so they count in both rows but once in the total. This is not a codec: a model keeps how the instrument sounds and moves, not the exact waveforms.

## Method

1. **Take the notes apart.** Each recording is split into partials (level and pitch over time) and 20 bands of leftover noise: bow, breath, hammer.
2. **Learn the tone.** A Gaussian process, with a kernel shaped like the physics (string or air column + each harmonic's own trend + a body fixed in absolute frequency), fills in every semitone, including the ones never recorded.
3. **Keep the movement.** How real notes evolve (attack, vibrato, decay, reed beating) is compressed with a truncated SVD.
4. **Synthesise.** The engine adds the two back together and sums the partials and noise:

       a_k(t) = 10^((S(pitch, k) + sum_r U_r(k) V_r(t)) / 20),    f_k = k f0 sqrt(1 + B k^2)

Legato, short-note attacks and release are hand-written rules, not learned. The equations, usage examples and known limits are in [DETAILS.md](DETAILS.md).

## Contents

- `models/` the eleven `.ltm` files
- `engine/` the C synthesiser and its WASM build
- `web/` JavaScript library, score player and ABC notation parser
- `train/` analysis, training and test scripts

## Recordings

All CC0: VSCO 2 Community Edition and VCSL (Versilian Studios), Bigcat Cello and Growlybass (Karoryfer Samples), Button Accordion HN (FreePats).

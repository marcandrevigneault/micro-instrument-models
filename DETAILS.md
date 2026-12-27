# Usage, maths and limits

Eleven instruments for Lutrin: one small engine plus one model file each. No samples, no dependencies.

| Model | Size | Hidden-note error: sampler | this model | Recordings (all CC0) |
|---|---|---|---|---|
| violin | 163 KB | 8.8 dB | 5.0 dB | VSCO 2, solo violin |
| viola | 162 KB | 6.5 | 3.9 | VSCO 2, viola section (tone) + solo violin (bowing) |
| cello | 175 KB | 9.3 | 5.0 | Karoryfer x bigcat, solo cello |
| contrabass | 169 KB | 7.9 | 6.2 | VSCO 2, solo contrabass, bowed |
| bass | 183 KB | 11.3 | 7.3 | Karoryfer Growlybass, electric |
| piano | 172 KB | 7.0 | 5.7 | VCSL, Steinway B |
| accordion | 82 KB | 5.5 | 3.9 | FreePats, Hohner button accordion |
| trumpet | 115 KB | 6.0 | 4.8 | VSCO 2 |
| clarinet | 183 KB | 9.8 | 6.8 | VSCO 2 |
| flute | 58 KB | 7.3 | 4.9 | VSCO 2 |
| recorder | 81 KB | 9.5 | 6.7 | VCSL, baroque alto and soprano |

Engine: 17 KB of WASM, or `engine/lutrin_synth.c` compiled anywhere. The error is the level error of the harmonics at pitches left out of training, weighted by loudness. "Sampler" means repitching the nearest remaining recording.

## Web

```js
const s = await LutrinSynth.load(ctx.sampleRate);
s.addModel('cello', await (await fetch('models/cello.ltm')).arrayBuffer());
s.addModel('piano', await (await fetch('models/piano.ltm')).arrayBuffer());
s.channel(0, {instrument: 'cello', gain: 1.25});
s.channel(1, {instrument: 'piano', gain: 0.5, pan: -0.25});

const p = new LutrinSynth.Player(ctx, s);
p.load(LutrinABC.parse(abcText));
p.octave = LutrinSynth.fitOctave(p.score.notes, s.instruments.cello);
p.accompany = true;          // piano on channel 1, from the chord symbols
p.play();
```

Load only the models a score needs. Without ABC, call `s.render([{t, dur, midi, dyn, slur, ch}])` (seconds, sounding pitch).

## Native

```c
ltr_init(48000);
unsigned char *p = ltr_alloc(size);      /* copy the .ltm file into p */
int cello = ltr_load(p, size);
ltr_channel(0, C_INS, cello);
ltr_add(t0, dur, midi, dyn, flags, 0);   /* time order; flags: 1 slur, 2 staccato, 4 accent */
while (ltr_render()) { /* LTR_BLOCK frames in ltr_left(), ltr_right() */ }
```

One global state, used from one thread. It reserves about 15 MB of RAM; lower `LTR_ARENA` if you load few models. A .ltm file is little-endian.

## The model

Partial k of a note at pitch p, dynamic d, time t:

    level  L_k(t) = S_d(p, k) + sum_{r<=R} U_r(k) V_r(t)      [dB]
    pitch  f_k(t) = k f0 2^(c(t)/1200) sqrt(1 + B(p) k^2)

**1. Tone, S.** A Gaussian process fitted to the recorded notes, evaluated once per semitone and stored as a table. With x = log2 f0, u = log2 k, v = log2 f_k, its covariance is a sum of three independent causes:

    K = a exp(-dx^2/2lx^2 - du^2/2lu^2 - dd^2/2ld^2)        source: smooth in pitch, harmonic number, dynamic
      + h delta_{kk'} exp(-|dx|/lh - dd^2/2ld^2)             each harmonic's own trend (clarinet's odd harmonics)
      + b exp(-dv^2/2lv^2 - dd^2/(2*1.5^2))                  body: fixed in absolute frequency

The prediction at an unseen note is the posterior mean, m* + K*(K + N)^-1 (y - m), which is the minimum mean-square linear estimate given that covariance. This replaces the first violin's neural network and body curve: the same source + body split, but it returns close to the measurement at recorded notes instead of smoothing over it.

**2. Gesture, U V.** How a real note departs from its mean over time: attack, vibrato, decay, reed beating. The matrix D(k,t) is truncated by a weighted SVD. By the Eckart-Young theorem that is the best rank-R approximation in the weighted least-squares sense. R is set per instrument to stay under 190 KB, and leaves 0.4 to 2 dB of error. c(t) is the pitch movement of the same note, so tone and pitch vibrato stay locked.

**3. Stiffness, B.** Piano and bass strings: f_k^2/k^2 = f0^2 (1 + B k^2) is linear in k^2, so B is a robust line fit, smoothed across the keyboard.

**4. Noise.** 20 bands (bow, breath, hammer), carried through the same S and U V tables.

## Written by hand

Legato, release speed, faster attacks on short notes, room, accompaniment pattern, loudness balance, and the cello's vibrato (its recordings have none). In `engine/lutrin_synth.c`:

- `want=` in `start()`: how fast a short note speaks
- `lev-=16*ex(...)` in `voice()`: how much a new stroke separates from the last
- `CFG` in `train/export.py`: release, vibrato and glide per instrument

The beat accents that give a reel its lift are the `on` term in `Player.queue()`, `web/lutrin-synth.src.js`.

## Known limits

- Viola tone comes from a section, so it is an average player.
- Accordion and recorder were recorded at one loudness: dynamics change volume, not tone.
- Loud flute borrows the gestures of soft flute.
- The piano has no pedal or sympathetic resonance, and gets the coarsest gestures (rank 6), since its 126 notes share one file.
- No pizzicato, staccato samples, mutes or slides.

## Rebuild

`gcc -O3 -march=native -ffast-math -shared -fPIC -o libhet.so an.c -lm`, then `an.py`, `prior.py`, `an.py bass piano`, `export.py`, `gains.py`. Put the libraries in `data/` as listed in `INS` in `an.py`, and the engine in `eng/`. The checks are `cvf.py`, `evalr.py`, `nchk.py`, `even.py`, `dip.py`, `stress.py`.

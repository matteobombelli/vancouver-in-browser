# How loud the city is

Matteo found the sounds way too loud and obtrusive (2026-12-25). Since then they are a background, not a measurement of a real street.

- **Loudness:** measured with `node viewer/tools/hear.mjs` (loudness as broadcasters count it, LUFS; slider in the middle). A new visitor starts 3 dB below these numbers.

| Place | before (slider as it stood, .7) | now (middle, .5) |
|---|---|---|
| street, 17 h | -27 | -36 |
| crossing at noon | -26 | -36 |
| houses, 11 h | -32 | -38 |
| houses, 2 h | -33 | -47 |
| beach | -31 | -42 |
| highway | -21 | -34 |
| over the roofs | -27 | -36 |
| flying at 45 m/s | -14 | -36 |
| flying low at 25 m/s | -21 | -35 |
| rain | -27 | -35 |

- **mixer.ts:** a loud place gains .38 dB for each dB there, never more than a fixed lift in a quiet one; what jumps out by over 4 dB is taken back by 80 % of the rest; above 2.6 kHz 6 dB less; the limiter holds at -8 dBFS.
- **scene.ts:** `KNEE` (54 dB at the ear): what passes close by gains only .4 dB for each dB. `may(what, rest)`: horns, dogs, reversing trucks, bells and bird calls come at most every so many seconds. Horns, sirens, brakes, doors, beeps, steps: 8 to 26 dB softer than in reality. Crossing signals are heard within 45 m, the push button's tick within 7 m.
- The wind of one's own flight is almost gone; it was the loudest thing of all.
- **player.ts:** the sound comes up over six seconds after the first click. The slider's place is kept as `loudness`; of the older `sound` only "off" still counts, or a returning visitor would have kept the loud setting.
- Measured and compared by its spectrum, not listened to by whoever wrote this.

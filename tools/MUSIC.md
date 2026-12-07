# BULWARK music

Everything here comes from `tools/gen_music.py` (`python3 tools/gen_music.py`).
All pieces are original. Every song is 4/4, 4 steps a beat, and uses all four
voices: 0 lead (pan -16), 1 harmony / arpeggio / counter-line (pan +20),
2 bass (centre), 3 percussion (pan 0, rhythm only; sound effects borrow it).

| Song | Key | Tempo | Form (bars) | Length | Lead / harmony / bass |
| --- | --- | --- | --- | --- | --- |
| Title | D major, Mixolydian bVII | 116 | intro 2, A 8, B 8, A' 8; loops to A | 53.8 s (loop 49.7 s) | brass call in dotted rhythms / off-beat plucks, held pad in B, arpeggio in A' / triangle bass |
| Start | F major | 120 | 2 bars, no loop | 4.0 s | brass fanfare / thirds-and-sixths pluck / bass |
| Battle1 MEADOW | G major | 132 | A 8, B 8, A 8, C 4; loops to 0 | 50.9 s | soft square "fife" / off-beat plucks, pad, arpeggio / oom-pah bass; snare march |
| Battle2 DESERT | A Phrygian (A major turn at the end of B) | 120 | intro 2, A 8, B 8, A 8; loops to A | 52.0 s (loop 48.0 s) | nasal narrow-pulse reed with turns / 3+3+2 ostinato / drone bass; tom grooves |
| Battle3 TUNDRA | F# minor | 104 | A 8, B 8, A 8; loops to 0 | 55.4 s | triangle flute, long notes / sine bell arpeggios / long bass notes; sparse kit |
| Battle4 RUINS | D minor with bII (Eb) | 120 | intro 2, A 8, B 8, A 8; loops to A | 52.0 s (loop 48.0 s) | quiet saw lead / clanking thin pulse, pad in B / saw bass riff in 3+3+2 |
| Battle5 VOLCANO | C minor with bII (Db) | 150 | intro 2, A 8, B 8, C 8 (half-time), A 8; loops to A | 54.4 s (loop 51.2 s) | square horn / 8th arpeggios, pad in C / pumping octave bass |
| Tally | G major | 140 | 2 bars, no loop | 3.4 s | horn / pluck / bass |
| GameOver | D minor | 80 | 1.5 bars, no loop | 4.5 s | the Title call in minor, falling / pad / bass; timpani-like toms |
| Ending | F major | 112 | A 8 (Title A theme a minor third up), B 8 (new hymn); loops to 0 | 34.3 s | brass / arpeggio, then pad / bass |

Battle leads use softer instruments (horn, reed, flute, grit at volume
92-118, pulse widths away from the thin end) so they sit under gameplay;
bass and drums carry the drive.

Sound effects (voice 3, sustain 15 so each frame's volume is the level):
Fire (0.13 s), Brick (noise crunch), Steel (narrow-pulse two-partial ping,
twice), Boom (0.5 s noise fall), BigBoom (1.3 s blast with low rumbles),
Appear (rising whole-tone shimmer), Pickup, Life (A major arpeggio and
trill), Pause, Select, Tick (0.05 s). All are well under 1 KiB compiled.

`src/gen/music.inc`: `JINGLE_START_FRAMES`, `JINGLE_TALLY_FRAMES`,
`JINGLE_GAMEOVER_FRAMES` (song plus its longest release tail, rounded up to
60 Hz frames) and `SONG_MAX_BYTES`. The script asserts every song fits a
6144-byte slot; its size port matches the SDK's `compileSong` byte for byte.

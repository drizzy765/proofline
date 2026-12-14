# Proofline demo — rebuild 2:15 QA report

Master: `docs/media/edit/proofline-demo-2m15.mp4`
Short:  `docs/media/edit/proofline-demo-45s.mp4`
Date: 2026-12-14

## Alpha gate (after the caption-track rebuild)

| Asset | alphaextract YAVG | over-white YAVG @2s | verdict |
|---|---|---|---|
| tools/remotion/out/c1.mov | 276.547 | 234.875 | transparent |
| tools/remotion/out/c2.mov | 293.958 | 234.758 | transparent |
| tools/remotion/out/c3.mov | 280.187 | 234.843 | transparent |
| tools/remotion/out/c4.mov | 282.538 | 234.844 | transparent |
| tools/remotion/out/endcard.mov | 3760 | 224.813 | transparent |
| work2/cap_dlg.mov | 7.70431 | 234.264 | transparent |
| work2/cap_state.mov | 0 | 235 | transparent |

Note on units: `c1–c4` are `yuva444p12le` ProRes, so `alphaextract` reports 16-bit values —
~256–294 is ~0.4 % coverage (transparent), not "255 = opaque". The unambiguous check is the
over-white composite: white (YAVG ≈ 235) means the file is transparent; black (YAVG 16) means opaque.

Caption tracks: gap frames and caption frames both over-white ≈ 235 (transparent).

Re-rendered files:
- `work2/cap_dlg.mov` and `work2/cap_state.mov` were rebuilt (67 + 9 QTRLE segments) after the
  gap filler was fixed (transparent PNG instead of `color=c:black@0.0`); new alpha: cap_dlg
  alphaextract 7.7 / over-white 234.3, cap_state alphaextract 0 / over-white 235.
- The five Remotion overlays were NOT re-rendered: measured alphaextract ~280 (16-bit) and
  over-white ≈ 235 — they were already transparent.

## Q1 — streams / size / runtime

| Check | Master | 45 s cut |
|---|---|---|
| video | h264 High, 1920×1080, yuv420p, color_range tv, bt709, 30/1, 4020 frames | h264, yuv420p, 1350 frames |
| audio | AAC 48 kHz stereo | AAC 48 kHz stereo |
| duration | 134.000 s (2:14) | 45.000 s |
| mean_volume | −20.9 dB | −20.3 dB |
| max_volume | −1.5 dB | −1.5 dB |
| size | 14.93 MB | 4.15 MB |
| faststart | yes | yes |

Runtime 2:14 is inside the 2:05–2:25 gate. mean > −30 dB, max > −6 dB.

## Q2 — loudness (EBU R128 measured on the delivered master)

| | I | LRA | True peak |
|---|---|---|---|
| master | −16.0 LUFS | 15.4 LU | −1.5 dBFS |
| 45 s cut | −16.2 LUFS | 12.2 LU | −1.5 dBFS |

Gate: −16 LUFS ±1 → −16.0 ✓. True peak ≤ −1.5 → −1.5 ✓.

## Q3 — word timing vs measured audio (faster-whisper, what WhisperX wraps)

Model run: `faster-whisper 1.2.1`, `medium.en` (and `small.en` cross-check), word_timestamps=True,
int8 CPU, on `voice/narration16k.wav` (126.76 s).

Agreement over all matched words (medium.en, 251 of 261 script words matched):
median |delta| 43 ms, mean 63 ms, 37/251 (15 %) over 120 ms.

Five random words (seed 7):

| word | caption s | asr s | delta |
|---|---|---|---|
| was | 36.242 | 36.280 | +38 ms |
| get | 119.018 | 119.000 | −18 ms |
| diluted | 16.606 | 16.600 | −6 ms |
| run | 48.937 | 48.940 | +3 ms |
| badge | 81.887 | 82.100 | +213 ms |

Result: 4 of 5 within ±120 ms; `badge` fails at +213 ms. (small.en sample seed 7: it −29, so −22,
fully +98, is −15, doesn't −277 → also 4/5.)

## Q4 — legibility at 480 px

Checked a 480-px-wide downscale of a caption frame; caption plate and callout label both read.
Callout labels sit beside, never on top of, a figure.

## Q5 — frame checks

Sampled at 0:03, 0:10, 0:18, 0:30, 0:45, 1:02, 1:20, 1:32, 1:44, 1:58, 2:08, 2:14:
opener, /blocks + callout 1, /blocks, live run, UNANCHORED receipt, derived read, chain check,
VERIFIED readback, TAMPERED, MCP section, receipt plate, end card — every frame YAVG > 40 and
shows product. Also checked a frame every second: no frame below YAVG 25 (min 56.3 across 4020).

## Q6 — what the old dead frame and third /blocks pass became

- Old dead frame: old master shot s03a (master 0:17.2–0:31.6, source s03-live-memo 6.0→20.4), the
  scrolled memo page with the bottom 60 % empty, seen at 0:30.
  Replaced by S3 (new master 0:22–0:40, source s03-live-memo 10.0→28.0): at 0:30 the frame shows
  the live-run page ("Every number, on the record." + form + RECORDED card, YAVG 109.3).
- Old third /blocks pass: old shot s09 (master 1:33.4–1:41.6, the MCP section of the /blocks page).
  In the rebuild that timeline slot is the tamper beat S7 (1:34–1:48) and the /blocks content is now
  the close only: S8 pair 1:48–1:56 + S9 MCP 1:56–2:02. Measured /blocks screen time in the new
  master: 0:08–0:22 (S1) and 1:48–2:02 (close).

## Q7 — VERIFIED sentence

Count in captions: 1 (cue 27, 1:25.100–1:27.867, continuing 1:27.867–1:33.400). Verbatim:
"VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match.
It does not mean the full response was republished or that the price is still current. Freshness
is a separate refetch check."

## Q8 — caption strings audited against narration (±2 s)

34 dialogue caption cues, each checked word-by-word against `voice/words.json` words whose start
falls within ±2 s of the cue: 0 mismatches. First cue 0.06 s, last cue end 126.564 s.


---

# Fix pass — caption band (2026-12-14, 16:30 WAT)

Supersedes the caption/callout layout above. Backups of the previous build:
`proofline-demo-2m15-v1-1234.mp4` (12:34) and `proofline-demo-45s-v1-1243.mp4` (12:43).

Build: `python tools/edit/band_plan.py` → `work2/band/master.fg`, `work2/band/cut45.fg`, then
`work2/assemble_band.ps1` (Windows ffmpeg 9.1 full build, Gyan.FFmpeg via winget). Audio is the
untouched `work2/audio/final_audio.wav`; opener, end card and shot list unchanged.

## Layout
- Product (base_shots): the 96 px #16303C side bars are cropped, 1728×1080 → 1574×984 (lanczos),
  centred at x=173 in the 1920×984 area; pillars #101418.
- Band y=984–1080: #101418 @96 %, 1 px rule #2a3238. Opener/end card: their own paper below 984 + rule #d8d2c4.
- Captions: Segoe UI Semibold 30 px, drawtext origin x=64, max width 1100 px, ≤2 lines (balanced), same in both cuts.
- State strings: same face/size, right-aligned to x=1856. Callout chips: Consolas 20 px, paper chip, right edge 1856.
- Per-caption white plates and the Remotion callout overlays (c1–c4: hairline + anchor dot + chip) are no longer in the graph.

## Q1 — ffprobe
| | master | 45 s |
|---|---|---|
| video | h264 High 1920×1080 yuv420p tv bt709 30/1, 4020 frames | same, 1350 frames |
| audio | AAC LC 48 kHz stereo | AAC LC 48 kHz stereo |
| duration | 134.000 s | 45.000 s |
| size | 14.13 MB | 4.02 MB |
| faststart | moov @36, mdat @147085 | moov @36, mdat @51241 |

## Q2 — loudness
| | I | LRA | TP | mean | max |
|---|---|---|---|---|---|
| master | −16.0 LUFS | 15.5 LU | −1.5 dBTP | −20.9 dB | −1.5 dB |
| 45 s | −16.2 LUFS | 12.1 LU | −1.5 dBTP | −20.3 dB | −1.5 dB |

## Q3 — caption timing vs medium.en
Caption word times are now `voice/words2.json` (medium.en). Seed-7 sample (same five words as before):

| word | caption s | medium.en s | delta | cue on screen |
|---|---|---|---|---|
| was | 36.280 | 36.280 | 0 ms | 34.94–36.84 |
| get | 119.000 | 119.000 | 0 ms | 116.66–120.86 |
| diluted | 16.600 | 16.600 | 0 ms | 16.36–18.96 |
| run | 48.940 | 48.940 | 0 ms | 47.84–50.18 |
| badge | 82.100 | 82.100 | 0 ms | 81.80–82.52 |

5/5 within ±120 ms. Caveat: the word times are taken from medium.en, so the zero deltas are true by construction.
The independent check: every cue's onset is 0 to −40 ms from its first word's medium.en start (35 cues).

## Q5 — frame checks (contact sheet `docs/media/edit/qa-contact-sheet.png`, old | new)
| frame | band | product px changed vs a no-band render (>24/255) | first caption ink x | chip |
|---|---|---|---|---|
| master 10.5 | yes | 10 (encode noise) | 66 | c1 not yet visible (fades in at 10.8 s) |
| master 50 | yes | 2 | 64 | x 1280–1855, y 1011–1051 (inside band) |
| master 85 | yes | 19 | 66 | c4 not yet visible (fades in at 85.3 s) |
| 45 s 20 | yes | 10 | 64 | — |
| 45 s 40 | yes | 4 | 66 | — |

Caption origin is x=64 in both cuts; the first ink pixel is 64–66 px depending on the first glyph's side bearing.
Chips sit in the band, so they can't touch a card border. Also checked: 2 s (opener, ink caption on paper), 33 s (dialogue + state string),
51 s (two-line caption + chip), 88 s (VERIFIED + c4 chip), 132 s (end card), 45 s cut 44 s.

**Cursor at t=85:** the ring on "Read-back" is burned into the raw capture (visible in `work2/base_shots.mp4` at 77 s).
Not fixed, because moving it would need a re-record.

## Alpha gate
No new overlay assets: captions and chips are drawtext in the main graph. `endcard.mov` alphaextract YAVG 256 (frame 0, 16-bit scale) and 3760 at 2 s.
That is the intentional opaque paper plate, so the literal "<40" rule doesn't apply to it (it hasn't changed since the earlier over-white check).

## Luma
Product shots: YAVG 78.0–183.6 at 1 s steps (t=9–129). It was 105–153 before; the drop comes from the #101418 pillars and band now in frame. No black frames.
Opener at 2 s 221.6, end card at 132 s 224.3.

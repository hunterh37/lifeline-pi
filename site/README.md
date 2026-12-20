# site/ — EchoStep by Lifeline showcase

A one-page, Steady-branded website to run on a laptop behind the presentation, with the two demo videos.

```bash
make site            # http://localhost:8080   (no install needed, just python3)
make site-videos     # re-render media/*.mp4 from scenes/ (Node + Playwright + ffmpeg)
```

**On stage:** open `http://localhost:8080/?stage` full screen (`F`). Stage mode walks through the sections on
its own (each video section holds for the full video), hides the cursor and the nav. `S` toggles it,
arrows / space step by hand, `Esc` stops.

| Section | What it shows |
|---|---|
| Hero | Sees the trip before the fall, with demo 1 playing behind |
| Why | The 11-seconds statistic (NCOA); pendants after vs EchoStep before |
| Demo 1 · Map the room | `media/echostep-map-the-room.mp4` (34 s) |
| System | Shoe pod → relay → iPhone, and the Research Studio, with live packets |
| Demo 2 · Help, fast | `media/lifeline-help-fast.mp4` (31 s) |
| Research | The Research Studio for investigators: 100 Hz traces, QC, pixelated camera + pose, live labels, session bundle |
| Features, Built | What each part proves; stack, next steps, closing line |

The Research Studio panel on the page is an illustration driven by synthetic motion. The real Studio is
`make studio`.

## The videos

`scenes/map.html` and `scenes/sos.html` draw each video on a canvas as a pure function of time; open one
with `?play` to watch it live, or `?t=21` for a single frame. `scripts/record.mjs` steps them at 30 fps
in headless Chromium and encodes H.264 with ffmpeg. Demo 1 uses the room, lap and laundry basket from
`server/app/sonar/sim.py`; the echoes are ray-cast in the scene, so the map is drawn, not recorded.

Brand rules hold throughout: Night Indigo, Purple Day, steady Amber for attention (never red), Settle
Teal for OK, Gill Sans. Nothing flashes.

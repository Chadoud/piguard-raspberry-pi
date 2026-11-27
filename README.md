# PiGuard

PiGuard is a small Raspberry Pi + camera project that watches a room and pings me on
Telegram when a person has been in frame for a few seconds, with a short video
clip attached. It's a personal prototype, not a finished surveillance product —
no cloud dashboard, no continuous recording, no multi-camera support. Just
detection + a short alert clip (or a text alert if you turn video off).

![PiGuard architecture](assets/architecture.png)

## Why I built it

I wanted to know when someone walked into my home office without setting up a
whole NVR/camera system. A Raspberry Pi, a cheap camera module, and a
pre-trained object detection model turned out to be enough. The original
version was a single 90-line script I hacked together and ran directly on the
Pi. It worked, mostly — except for a timing bug that meant the "already
notified" flag never actually existed, so the notification logic broke
depending on how you read it. This repo is the cleaned-up version: a real
package, tests, config via environment variables instead of hardcoded paths,
and the bug actually fixed.

## How it works

1. `camera.py` grabs a frame from the Pi camera (via `picamera2`).
2. `detection.py` runs the frame through an OpenCV DNN model (SSD MobileNet
   v3, trained on COCO) and returns bounding boxes + class names + confidence.
3. Detections are filtered down to the classes/confidence you care about
   (default: `person` above 0.55 confidence).
4. `DetectionTracker` tracks how long a matching object has been
   *continuously* visible.
5. Once it's been visible for `DETECTION_DURATION_SECONDS`, and the
   notification cooldown has elapsed, `recording.py` records the next
   `VIDEO_DURATION_SECONDS` (default 20) of video, encodes it to an H.264 MP4
   with `ffmpeg`, and `notifications.py` sends it to Telegram with a caption.
   If recording or uploading fails (or `VIDEO_ENABLED=false`), it falls back
   to a plain-text Telegram message.
6. The loop repeats — `main.py` just wires steps 1-5 together frame by frame.
   Detection is paused while a clip is being recorded and sent.

![PiGuard demo](assets/demo.png)

Example alert clip, sped up to fit the README (the real clip is 20 seconds):

![PiGuard alert clip](assets/demo.gif)

## Detection timing

This is the part that was actually broken in the original script. The old
code referenced a variable (`detected_for_3_seconds`) that was never defined
anywhere — it initialized `detected_for_5_seconds` and
`detected_for_5_minutes` instead, so the "have I already sent this
notification" check would blow up the first time a person was detected.

`DetectionTracker` (in `src/piguard/detection.py`) replaces that with an
explicit state machine:

- An object must be visible for `DETECTION_DURATION_SECONDS` **continuously**
  (any gap resets the timer) before it counts.
- Once it fires, it won't fire again for the *same* continuous visibility
  streak — no repeat pings while someone just stands there.
- A separate `NOTIFICATION_COOLDOWN_SECONDS` cooldown also has to elapse
  before the *next* notification, even if the person left and came back.

This is covered by `tests/test_detection_timing.py` using a fake, controllable
clock — no need to actually wait 3 seconds for the test suite to run.

## Hardware tested

Tested on one Raspberry Pi Camera Module setup (Raspberry Pi + first-party
camera module, running Raspberry Pi OS). It should work on any Pi that can run
`picamera2` and OpenCV, but I haven't tried every Pi/camera combination people
might use, so treat other configurations as "probably fine, not verified."

## Installation

On the Raspberry Pi:

```bash
sudo apt-get update
sudo apt-get install -y python3-opencv python3-picamera2 python3-pip ffmpeg

git clone https://github.com/Chadoud/piguard-raspberry-pi.git
cd piguard-raspberry-pi

python3 -m pip install -r requirements.txt
python3 -m pip install -e .

./scripts/download_model.sh
```

`scripts/download_model.sh` fetches the model weights file
(`frozen_inference_graph.pb`, ~13MB) into `./models/`. It's intentionally not
committed to this repo — binary blobs don't belong in git history. The
`coco.names` class list and the model's `.pbtxt` config are small text files
and are committed under `models/`.

`ffmpeg` is needed to encode the alert clips. The Raspberry Pi 5 has no
hardware H.264 encoder, so encoding is done in software (`libx264` with the
`ultrafast` preset, which keeps it quick at 640x480). If `ffmpeg` is missing,
PiGuard logs an error and sends text-only alerts instead.

## Configuration (.env)

Copy `.env.example` to `.env` and fill in your own values:

```bash
cp .env.example .env
```

| Variable | Default | Meaning |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | *(required)* | Token from [@BotFather](https://t.me/BotFather) |
| `TELEGRAM_CHAT_ID` | *(required)* | Chat ID that receives alerts |
| `DETECTION_CLASSES` | `person` | Comma-separated `coco.names` classes to watch for |
| `DETECTION_THRESHOLD` | `0.55` | Minimum detection confidence (0-1) |
| `DETECTION_DURATION_SECONDS` | `3` | Continuous visibility required before notifying |
| `NOTIFICATION_COOLDOWN_SECONDS` | `60` | Minimum time between notifications |
| `VIDEO_ENABLED` | `true` | Send a video clip with the alert (`false` = text only) |
| `VIDEO_DURATION_SECONDS` | `20` | Length of the alert clip, recorded after the detection fires |
| `VIDEO_FPS` | `15` | Maximum frames per second in the clip |
| `MODEL_DIR` | `./models` | Where the model files live |
| `CLASS_NAMES_FILE` | `coco.names` | Filename inside `MODEL_DIR` |
| `MODEL_CONFIG` | `ssd_mobilenet_v3_large_coco_2020_01_14.pbtxt` | Filename inside `MODEL_DIR` |
| `MODEL_WEIGHTS` | `frozen_inference_graph.pb` | Filename inside `MODEL_DIR` |

To get your `TELEGRAM_BOT_TOKEN`: talk to `@BotFather` on Telegram, run
`/newbot`, and copy the token it gives you. To get `TELEGRAM_CHAT_ID`: send
your new bot any message, then visit
`https://api.telegram.org/bot<TOKEN>/getUpdates` and read the `chat.id` field
from the JSON response.

## Running it

```bash
python3 -m piguard.main
```

or, since it's installed as a console script:

```bash
piguard
```

Add `--preview` to also open a live OpenCV window with bounding boxes drawn
(requires a display attached to the Pi; not needed for headless setups).

## Testing

Tests run on a regular machine (Mac/Linux/CI) — no Pi, camera, or model files
required. Camera access is abstracted behind `FrameSource`, and the detection
timing logic is tested independently of OpenCV/TensorFlow.

```bash
python3 -m pip install -r requirements.txt
python3 -m pip install -e .
pytest -v
```

CI (`.github/workflows/ci.yml`) runs the same suite on every push to `main`.

## Privacy

- All detection runs locally on the Pi. Frames are only processed in memory
  and discarded.
- Nothing leaves the device unless a detection fires. When it does, a short
  clip (default 20 seconds) is sent to your Telegram chat via the Telegram Bot
  API, so it passes through Telegram's servers. Set `VIDEO_ENABLED=false` to
  send text only.
- The clip is written to a temporary directory only long enough to upload it
  and is deleted right after, whether or not the upload succeeded. No video is
  kept on the Pi.

## Limitations

- Single camera, single detection class set at a time (though multiple
  classes can be configured).
- No web UI or history — the only output is a Telegram message.
- The clip covers the seconds *after* the alert fires (20 by default), not the
  moments before, and detection is paused while it records and uploads.
- The clip's frames are held in memory until it is encoded: roughly 14 MB per
  second at 640x480 and 15 fps, so about 275 MB for 20 seconds. That is fine on
  a 4 GB Pi, but keep it in mind before setting a much longer
  `VIDEO_DURATION_SECONDS`. Telegram also caps bot uploads at 50 MB.
- SSD MobileNet v3 is fast enough for a Pi but not as accurate as larger
  models; expect occasional missed or false detections.
- No motion-based pre-filtering, so it's always running full inference on
  every frame — fine for a Pi 4/5, may struggle on older boards.
- I've only run this on one physical setup (see "Hardware tested" above), so
  YMMV on other Pi/camera combinations.

## What I learned

- Global mutable state in a "loop" script is exactly how you end up with a
  bug like `detected_for_3_seconds` never being defined — splitting the
  timing logic into its own testable class made the bug obvious and easy to
  fix for good.
- Deferring hardware-specific imports (`picamera2`) instead of importing them
  at module load time is what makes it possible to run and test the same
  codebase on a Pi *and* on a laptop/CI.
- Alerts started out text-only as a deliberate privacy trade-off: easy to
  reason about in terms of what leaves the device. A short clip is far more
  useful for telling a real alert from a false one, so video is now the
  default, with `VIDEO_ENABLED=false` to go back to text only. Recording the
  clip to a temp file that is always deleted keeps "nothing is stored on the
  Pi" true.

## License

MIT — see [LICENSE](LICENSE).

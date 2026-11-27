<div align="center">

# PiGuard

**A Raspberry Pi watchdog that spots what you care about and sends you a video clip on Telegram.**

[![CI](https://github.com/Chadoud/piguard-raspberry-pi/actions/workflows/ci.yml/badge.svg)](https://github.com/Chadoud/piguard-raspberry-pi/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![Tested on](https://img.shields.io/badge/tested%20on-Raspberry%20Pi%205-C51A4A)
![Detection](https://img.shields.io/badge/detection-on--device-2EA44F)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

<img src="assets/demo.gif" alt="A Raspberry Pi 5 with its camera module" width="460">

[Highlights](#highlights) &nbsp;·&nbsp;
[Why I built it](#why-i-built-it) &nbsp;·&nbsp;
[How it works](#how-it-works) &nbsp;·&nbsp;
[Quick start](#quick-start) &nbsp;·&nbsp;
[Choose what to detect](#choose-what-to-detect) &nbsp;·&nbsp;
[Run on boot](#run-on-boot-with-systemd) &nbsp;·&nbsp;
[Troubleshooting](#troubleshooting)

</div>

---

PiGuard watches a room through a Raspberry Pi camera. When something you've picked stays in frame for a few seconds, whether that's a person, a cat, a dog, or a car, it records a short clip and sends it straight to your Telegram chat.

It's a personal prototype, not a finished surveillance product: no cloud dashboard, no continuous recording, no multi-camera support.

## Highlights

| | |
|---|---|
| **Detects what you choose** | 80 everyday object types (people, pets, vehicles, bags and more) from a pre-trained COCO model. Pick any of them with one line in `.env`. |
| **Sends proof, not just a ping** | A 20-second H.264 video clip arrives in Telegram with a caption naming what was seen. Text-only alerts are one setting away. |
| **No alert spam** | An object must stay visible without gaps before it counts. It fires once per visit, then respects a cooldown. |
| **Runs on the device** | Detection happens locally on the Pi. The clip is deleted from the Pi right after it's uploaded. |
| **Self-healing** | Starts at boot, restarts after a crash, and can reboot the Pi if it can't recover. |
| **Tested** | The timing logic, recording, and notification fallbacks are unit-tested and run in CI. |

## Why I built it

I wanted to know when someone walked into my home office without setting up a whole NVR/camera system. A Raspberry Pi, a cheap camera module, and a pre-trained object detection model turned out to be enough. Once it worked, it kept finding new jobs:

| Home office | The neighbor's cat | Dental practice and lab |
|---|---|---|
| Know when someone walks in, without buying a full camera system. This was the original use. | A neighbor's cat kept coming to scratch the door. PiGuard spots the cat as it approaches, so I can step in before it damages the door. | In a dental office with an in-house lab, the noise from the production area made it impossible to hear patients arriving in the waiting room. PiGuard works as a silent watchdog and alerts the staff, so patients aren't left waiting and appointments don't start late. |

> [!TIP]
> Pointing the camera at a waiting room? Set `VIDEO_ENABLED=false` for text-only alerts, so no footage of patients is sent to Telegram.

The original version was a single 90-line script I hacked together and ran directly on the Pi. It worked, mostly, except for a timing bug that meant the "already notified" flag never actually existed, so the notification logic broke depending on how you read it. This repo is the cleaned-up version: a real package, tests, config through environment variables instead of hardcoded paths, and the bug actually fixed.

## How it works

```mermaid
flowchart LR
    Camera["Camera<br/>camera.py"] --> Detector["Detector<br/>detection.py"]
    Detector --> Tracker["Continuous-visibility<br/>tracker"]
    Tracker -- "fires" --> Recorder["Clip recorder<br/>recording.py + ffmpeg"]
    Camera -- "frames" --> Recorder
    Recorder --> Notifier["Notifier<br/>notifications.py"]
    Notifier --> Telegram["Telegram<br/>video, or text fallback"]
```

1. `camera.py` grabs a frame from the Pi camera (via `picamera2`).
2. `detection.py` runs the frame through an OpenCV DNN model (SSD MobileNet v3, trained on COCO) and returns bounding boxes, class names, and confidence.
3. Detections are filtered to the classes and confidence you care about (see [Choose what to detect](#choose-what-to-detect)).
4. `DetectionTracker` tracks how long a matching object has been *continuously* visible.
5. Once it's been visible for `DETECTION_DURATION_SECONDS` and the cooldown has elapsed, `recording.py` records `VIDEO_DURATION_SECONDS` (default 20) of frames after the detection and encodes them to an H.264 MP4 with `ffmpeg`. `notifications.py` then sends the clip to Telegram with a caption such as `PiGuard: cat detected for 3s+`. If recording or uploading fails, or `VIDEO_ENABLED=false`, it sends a plain-text message instead.
6. The loop repeats. Detection pauses while a clip is being recorded and sent.

## Quick start

> [!NOTE]
> Tested on a Raspberry Pi 5 (4 GB) with the original Raspberry Pi Camera Module v1 (OV5647) on the CAM/DISP 1 connector, running Raspberry Pi OS (Debian 13, "trixie"). Other Pi and camera combinations should work, but I haven't verified them.

**1. Install** (on the Pi):

```bash
sudo apt update
sudo apt install -y python3-opencv python3-picamera2 python3-venv ffmpeg git

git clone https://github.com/Chadoud/piguard-raspberry-pi.git
cd piguard-raspberry-pi

python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -e .

./scripts/download_model.sh
cp .env.example .env
```

- Raspberry Pi OS doesn't allow `pip install` into the system Python, so the project uses a virtual environment. `--system-site-packages` lets it use the `picamera2` package installed by apt.
- `scripts/download_model.sh` fetches the model weights (`frozen_inference_graph.pb`, about 13 MB) into `./models/`. The weights aren't committed to git. The `coco.names` class list and the `.pbtxt` config are.
- `ffmpeg` encodes the alert clips in software, because the Pi 5 has no hardware H.264 encoder. Without it, PiGuard logs an error and sends text-only alerts.

**2. Check the camera:**

```bash
rpicam-hello --list-cameras
```

It should list your camera, for example `ov5647`. If it says `no cameras available`, power the Pi off, reseat the ribbon cable, and try again.

**3. Add your Telegram details** to `.env`:

```bash
nano .env
```

Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`:

- **Token:** message [@BotFather](https://t.me/BotFather) on Telegram, send `/newbot`, and copy the token it gives you. Keep it private.
- **Chat ID:** send your new bot any message, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser (replace `<TOKEN>`). The number in `"chat":{"id": ...}` is your chat ID. If `result` is empty, send the bot another message and refresh.

**4. Run it:**

```bash
piguard
```

You should see `PiGuard started. Watching for: person`. Stand in front of the camera for a few seconds and a clip should arrive in Telegram. Press Ctrl+C to stop.

Add `--preview` to also open a live OpenCV window with bounding boxes drawn. It needs a display attached to the Pi, so it isn't useful over SSH.

## Choose what to detect

PiGuard isn't limited to people. The model recognises 80 everyday object types, and `DETECTION_CLASSES` in `.env` takes any of them, separated by commas with no spaces:

| Goal | `DETECTION_CLASSES` |
|---|---|
| Someone walks in | `person` |
| A cat approaches the door | `cat` |
| Pets and people | `cat,dog,person` |
| Vehicles in the driveway | `car,truck,motorcycle` |
| Bags left behind | `backpack,handbag,suitcase` |
| Birds at the feeder | `bird` |

Names are lowercase and must match [`models/coco.names`](models/coco.names) exactly. Restart PiGuard after changing `.env`.

> [!NOTE]
> That file lists 91 names, but 11 of them (`street sign`, `hat`, `shoe`, `eye glasses`, `plate`, `mirror`, `window`, `desk`, `door`, `blender`, `hair brush`) were never part of the COCO training set, so the model can't detect them. Small or partly hidden objects are also detected less reliably than people or pets.

## Configuration

All settings live in `.env` (copied from `.env.example`):

| Variable | Default | Meaning |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | *(required)* | Token from [@BotFather](https://t.me/BotFather) |
| `TELEGRAM_CHAT_ID` | *(required)* | Chat ID that receives alerts |
| `DETECTION_CLASSES` | `person` | Comma-separated classes to watch for, e.g. `cat,person` |
| `DETECTION_THRESHOLD` | `0.55` | Minimum detection confidence (0-1) |
| `DETECTION_DURATION_SECONDS` | `3` | Continuous visibility required before alerting |
| `NOTIFICATION_COOLDOWN_SECONDS` | `60` | Minimum time between alerts |
| `VIDEO_ENABLED` | `true` | Send a video clip with the alert (`false` = text only) |
| `VIDEO_DURATION_SECONDS` | `20` | Length of the alert clip, recorded after the detection fires |
| `VIDEO_FPS` | `15` | Maximum frames per second in the clip |
| `MODEL_DIR` | `./models` | Where the model files live |
| `CLASS_NAMES_FILE` | `coco.names` | Filename inside `MODEL_DIR` |
| `MODEL_CONFIG` | `ssd_mobilenet_v3_large_coco_2020_01_14.pbtxt` | Filename inside `MODEL_DIR` |
| `MODEL_WEIGHTS` | `frozen_inference_graph.pb` | Filename inside `MODEL_DIR` |

## Run on boot with systemd

To start PiGuard automatically at boot and restart it after a crash, create a service:

<details>
<summary><b>Show the service setup</b></summary>

<br>

```bash
sudo nano /etc/systemd/system/piguard.service
```

```ini
[Unit]
Description=PiGuard object detection watchdog
After=network-online.target
Wants=network-online.target
StartLimitIntervalSec=300
StartLimitBurst=3
StartLimitAction=reboot

[Service]
User=chadoude
WorkingDirectory=/home/chadoude/piguard-raspberry-pi
ExecStart=/home/chadoude/piguard-raspberry-pi/.venv/bin/piguard
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Change `chadoude` to your username if it's different. Then enable it:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now piguard
```

Check its status and live log:

```bash
systemctl status piguard
journalctl -u piguard -f
```

What the service does:

- If PiGuard exits, systemd restarts it 10 seconds later.
- If it fails 3 times within 5 minutes, systemd **reboots the Pi**.
- Don't run `piguard` by hand while the service is running. Only one copy can use the camera.

> [!WARNING]
> The failure counter resets on every boot, so a permanent fault such as an unplugged camera causes a reboot loop of roughly one to two minutes. To stop it, SSH in between reboots and run `sudo systemctl disable --now piguard`.

**Just testing?** Run it in `tmux` instead, so it keeps running after you disconnect:

```bash
sudo apt install -y tmux
tmux new -s piguard
cd ~/piguard-raspberry-pi && source .venv/bin/activate && piguard
```

Press Ctrl+B, then D to leave it running. Reattach with `tmux attach -t piguard`.

</details>

## Detection timing

This is the part that was actually broken in the original script. The old code referenced a variable (`detected_for_3_seconds`) that was never defined anywhere. It initialized `detected_for_5_seconds` and `detected_for_5_minutes` instead, so the "have I already sent this notification" check would blow up the first time something was detected.

`DetectionTracker` (in `src/piguard/detection.py`) replaces that with an explicit state machine:

- An object must be visible for `DETECTION_DURATION_SECONDS` **continuously** (any gap resets the timer) before it counts.
- Once it fires, it won't fire again for the *same* continuous visibility streak, so there are no repeat alerts while someone just stands there.
- A separate `NOTIFICATION_COOLDOWN_SECONDS` cooldown also has to elapse before the *next* notification, even if the object left and came back.

This is covered by `tests/test_detection_timing.py`, which uses a fake, controllable clock, so the test suite doesn't have to wait 3 seconds.

## Troubleshooting

<details>
<summary><b><code>No camera number 0 found</code></b></summary>

<br>

The camera isn't detected. Run `rpicam-hello --list-cameras`. If nothing is listed, power the Pi off, reseat the ribbon cable on both ends, and try again.

</details>

<details>
<summary><b>No Telegram messages at all</b></summary>

<br>

Check the token and chat ID. This sends a test message with the values from `.env`:

```bash
cd ~/piguard-raspberry-pi
set -a; source .env; set +a
curl -s "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/sendMessage" -d chat_id=$TELEGRAM_CHAT_ID -d text="PiGuard test"
```

`"ok":true` means the credentials work.

</details>

<details>
<summary><b>Text alerts arrive, but no video</b></summary>

<br>

Check the log for `ffmpeg failed` (an encoding problem, usually a missing `ffmpeg`) or `Failed to send Telegram video` (an upload problem, with the error after it). Telegram caps bot uploads at 50 MB.

</details>

<details>
<summary><b>Nothing happens when something is in view</b></summary>

<br>

The object must stay visible for `DETECTION_DURATION_SECONDS` without a gap. Lighting, distance, and camera angle all affect detection, and the class has to be in `DETECTION_CLASSES`.

</details>

## Testing

Tests run on a regular machine (Mac, Linux, or CI). They don't need a Pi, a camera, or the model files.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -v
```

Tests that need `ffmpeg` are skipped if it isn't installed. Camera access is abstracted behind `FrameSource`, and the detection timing logic is tested independently of OpenCV. CI (`.github/workflows/ci.yml`) runs the same suite on every push to `main`.

## Privacy

- All detection runs locally on the Pi. Frames are processed in memory and discarded.
- Nothing leaves the device unless a detection fires. When it does, a short clip (20 seconds by default) is sent to your Telegram chat through the Telegram Bot API, so it passes through Telegram's servers. Set `VIDEO_ENABLED=false` to send text only.
- The clip is written to a temporary directory only long enough to upload it, and it's deleted right after, whether or not the upload succeeded. No video is kept on the Pi.

## Limitations

- Single camera. Any of the configured classes triggers the same alert.
- No web UI or history. The only output is a Telegram message.
- The clip covers the seconds *after* the alert fires, not the moments before. Detection is paused while it records and uploads.
- The clip's frames are held in memory until they're encoded: roughly 14 MB per second at 640x480 and 15 fps, so about 275 MB for 20 seconds. That's fine on a 4 GB Pi, but keep it in mind before setting a much longer `VIDEO_DURATION_SECONDS`.
- SSD MobileNet v3 is fast enough for a Pi but not as accurate as larger models, so expect occasional missed or false detections. A cat-like cushion or a dark bag can trigger it. Raising `DETECTION_THRESHOLD` helps.
- No motion-based pre-filtering, so full inference runs on every frame. That's fine on a Pi 4 or 5 and may struggle on older boards.
- Only one physical setup has been tested (see the note under [Quick start](#quick-start)).

## What I learned

- Global mutable state in a "loop" script is exactly how you end up with a bug like `detected_for_3_seconds` never being defined. Splitting the timing logic into its own testable class made the bug obvious and easy to fix for good.
- Deferring hardware-specific imports (`picamera2`) until they're needed makes it possible to run and test the same codebase on a Pi *and* on a laptop or in CI.
- Alerts started out text-only as a deliberate privacy trade-off. A short clip is far more useful for telling a real alert from a false one, so video is now the default. Recording to a temp file that's always deleted keeps "nothing is stored on the Pi" true.

## License

MIT, see [LICENSE](LICENSE).

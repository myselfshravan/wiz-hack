# wiz-hack

**i reverse-engineered my ₹500 smart bulbs. now they're a music visualizer, a DIY Ambilight and a live stock ticker.**

[![CI](https://github.com/myselfshravan/wiz-hack/actions/workflows/ci.yml/badge.svg)](https://github.com/myselfshravan/wiz-hack/actions/workflows/ci.yml)
![python 3.13+](https://img.shields.io/badge/python-3.13%2B-blue)
[![license: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[![three ₹500 bulb hacks side by side: lights following a movie, music and the stock market](docs/demo.gif)](https://youtu.be/HyHk9IEwfuY)

philips wiz bulbs take raw JSON over UDP port 38899 from anyone on your wifi. no auth, no cloud, no app. wiz-hack
speaks that protocol in pure python and wires it to your mic, your music, your movies and the stock market.

so basically i got bored and decided to hack my wiz lights instead of using their app like a normal person.
the official app is... fine? but it can't plug into my own tools, and honestly i just wanted to explore this.

## 🎥 see it in action

| [![first attempt of wiz-hack](https://img.youtube.com/vi/CcxFfctZNAY/0.jpg)](https://youtube.com/shorts/CcxFfctZNAY) | [![audio visualizer modes](https://img.youtube.com/vi/8ZchxccZnJY/0.jpg)](https://youtube.com/shorts/8ZchxccZnJY) | [![music visualizer modes](https://img.youtube.com/vi/cZFExx4SUEY/0.jpg)](https://youtube.com/shorts/cZFExx4SUEY) |
| :---: | :---: | :---: |
| **how everything started** | **audio visualizer modes** | **music visualizer modes** |
| [![video visualizer 1 (ambilight)](https://img.youtube.com/vi/HyHk9IEwfuY/0.jpg)](https://youtu.be/HyHk9IEwfuY) | [![video visualizer 2 (ambilight)](https://img.youtube.com/vi/UsdBmwwvNWU/0.jpg)](https://youtu.be/UsdBmwwvNWU) | [![groww stocks visualizer (trading apis)](https://img.youtube.com/vi/VG0hvrKKMCQ/0.jpg)](https://youtu.be/VG0hvrKKMCQ) |
| **DIY Ambilight, demo 1** | **DIY Ambilight, demo 2** | **live stock ticker** |

## how it works (the nerdy part)

wiz lights don't have an official API. they just listen on UDP port 38899 and accept JSON commands. that's it.
that's the whole security model. three packets run this entire repo:

```json
{"id": 1, "method": "getPilot", "params": {}}
{"id": 1, "method": "setState", "params": {"state": true}}
{"id": 1, "method": "setPilot", "params": {"r": 255, "g": 0, "b": 80, "dimming": 70}}
```

`getPilot` asks a bulb what it's doing, `setState` turns it on or off, `setPilot` sets any colour and brightness.
discovery is that same `getPilot` broadcast to 255.255.255.255: every bulb on your wifi yells back with its IP and state.

don't believe me? one line of netcat, nothing to install:

```bash
echo -n '{"id":1,"method":"setPilot","params":{"r":255,"g":0,"b":80,"dimming":70}}' | nc -u -w1 <bulb-ip> 38899
```

everything else is a pipeline on top of those packets:

```
source       →  analyser                  →  mapper              →  UDP :38899  →  bulbs (~20-50 ms)
mic / mp3       FFT: bass, mids, treble      13 audio modes
video           k-means / frame edges        4 video modes
stock price     change vs. today's open      green / red / yellow
```

the core, `wiz_control.py`, is pure python standard library. zero dependencies.

## quickstart

you need python 3.13+ and to be on the same wifi as your lights (crucial, duh).

```bash
git clone https://github.com/myselfshravan/wiz-hack.git
cd wiz-hack
pip install -r requirements.txt       # or: uv sync, then put `uv run` in front of each command

python main.py discover               # every bulb on your wifi answers with its IP
python main.py color <ip> 255 0 80    # hot pink. instantly.
python api_server.py                  # web remote on http://localhost:8000
```

the web remote: hit **Discover**, pick a bulb, set a colour. it remembers your bulb, and it works from your phone
too: open `http://<your-computer's-ip>:8000`.

- **linux:** the mic and music visualizers need PortAudio: `sudo apt install libportaudio2` (macOS and windows wheels ship it).
- **no bulbs found?** same wifi (guest networks usually block device-to-device traffic), and check that local
  communication is allowed in the wiz app's settings.

## what it can do

| | run | modes |
| --- | --- | --- |
| 🎤 mic visualizer | `python audio_visualizer.py` | 13 |
| 🎵 music-file visualizer, perfect sync | `python music_visualizer.py --file song.mp3` | 13, plus `--loop` |
| 🎬 DIY Ambilight for any video | `python video_visualizer.py --file movie.mp4` | 4 |
| 📈 stock ticker on groww data | `python stock_visualizer.py` / `python stock_replay.py` | live + replay |
| ⌨️ CLI | `python main.py discover \| status \| on \| off \| color` | |
| 🌐 REST API + web remote | `python api_server.py` | |

## 🎵 audio & music visualizer (the fun part)

okay this is where it gets insane. your lights react to music in real time. two ways in:

1. **`audio_visualizer.py`** listens to your mic: live music, any audio source in the room.
2. **`music_visualizer.py`** plays a file (MP3/WAV/FLAC) and drives the lights from the exact samples it's playing.
   PERFECT sync, no background noise, same song = same light show every time. add `--loop` to keep going.

```bash
python audio_visualizer.py                                    # play some music. bass→red, mids→green, treble→blue
python music_visualizer.py --file song.mp3 --mode strobe --loop
```

### 13 modes, pick one with `--mode`

**colour modes** (colours change with the frequencies):

| mode | what you see |
| --- | --- |
| `frequency_bands` | the default. bass → red, mids → green, treble → blue |
| `energy` | warm colours when the track is loud, cool when it's quiet |
| `rainbow` | the dominant band picks the colour |
| `multi` | every light shows a different band (sick for demos, needs 2+ lights) |

**brightness modes** (makes the sync super obvious on camera):

| mode | what you see |
| --- | --- |
| `pulse` | static warm colour, brightness pulses with the music. BEST for videos, everyone instantly sees it |
| `strobe` | aggressive flashes on beats. perfect for EDM, looks INSANE |
| `spectrum_pulse` | subtle colour hints (bass = red, treble = blue), but brightness is the star |
| `spectrum_pulse_v3` | auto-gain, noise gate and slew limit: punchy, never flash-blinding |

**dual-light modes** (choreography for two bulbs):

| mode | what you see |
| --- | --- |
| `stereo_split` | light 1 runs warm (bass + mids), light 2 runs cool (mids + treble) |
| `complementary_pulse` | the dominant colour on one light, its complement on the other, at opposite brightness |
| `beat_leader_follower` | the leader flashes white on the beat, the follower trails ~200 ms behind in colour |
| `frequency_dance` | the lights fight for dominance: bass wins → light 1 takes over, treble wins → light 2 |
| `spectrum_gradient` | light 1 is the low end (red/orange), light 2 the high end (blue/purple) |

### the knobs

```bash
--lights all              # default: discover every bulb. or pick: --lights 192.168.1.10,192.168.1.11
--brightness-boost 3.0    # default 1.5. 1.0 = no boost
--sensitivity 2.5         # how hard brightness reacts. default 1.0; 2-3 = dramatic, 0.5 = subtle
--smoothing 0.3           # how much of each new reading gets through. 1 = raw and twitchy, lower = calmer
--list-devices            # mic visualizer: list inputs (also --sample-rate, --buffer-size)
```

party presets:

```bash
python audio_visualizer.py --mode spectrum_pulse --sensitivity 2.5 --smoothing 0.8   # aggressive swings
python audio_visualizer.py --mode strobe --sensitivity 3.0 --smoothing 1             # raw, zero smoothing
python audio_visualizer.py --mode pulse --sensitivity 0.5                            # subtle but noticeable
```

**how it works:** capture audio (mic via `sounddevice`, or the file itself) → FFT splits it into bass
(20-250 Hz), mids (250-4000 Hz) and treble (4000-20000 Hz) → each band auto-gains against its own recent peak
→ the mode turns that into colour + brightness → UDP to every bulb in parallel, ~20-50 ms.

**demo tips for that viral video:**

- use `music_visualizer.py`: perfect sync every time
- use `pulse` or `strobe`: brightness sync is WAY more obvious on camera than colour changes
- electronic music with clear bass drops, filmed in a dark room
- `strobe` on a beat drop = instant viral moment. two bulbs in `beat_leader_follower` look absolutely insane
- overlay the terminal output (progress bar + frequency bars) for that hacker vibe

## 🎬 video visualizer: DIY Ambilight (part 1)

okay so audio was cool, but what if your lights sync to VIDEOS? movie scenes, game footage, anything.

the official way to get this is a Philips Hue Play HDMI Sync Box 8K: **₹55,840 at indian retail, before you buy a
single Hue light.** mine is ₹500 wiz bulbs and a python script.

```bash
python video_visualizer.py --file movie.mp4                                  # dominant colour of the frame (default)
python video_visualizer.py --file movie.mp4 --mode edge_analysis             # TRUE Ambilight: colours from the frame edges
python video_visualizer.py --file movie.mp4 --mode average                   # plain average of every pixel
python video_visualizer.py --file movie.mp4 --mode hybrid --audio-brightness # colour from the picture, brightness from the soundtrack
```

dark scene = dim lights. explosion = bright orange. underwater = blue. it's INSANE.

- `--edge-thickness 0.2`: how much of the frame edge `edge_analysis` reads (0.0-0.5)
- `--color-smoothing 0.7`: higher = calmer transitions, no seizure-inducing flashes
- `--no-display`: lights only, no video window (great with a projector)
- the soundtrack features need `ffmpeg` (`brew install ffmpeg` / `sudo apt install ffmpeg`)

**how it works:** OpenCV reads the video frame by frame at its own framerate → k-means clustering finds the
dominant colour (or the edge strips give you Ambilight) → UDP to the bulbs → optional: ffmpeg pulls the audio
track and drives brightness.

**best for:** movie nights (explosions, sunsets and underwater scenes all sync), gaming, music videos, and horror
movies (dark scenes = dim lights, jump scares = bright flash. terrifying). `edge_analysis` is the one for
movies and TV, `dominant_color` shines on animation.

## 📈 stock market visualizer (part 2: the money maker)

okay so we made lights dance to audio and video. now they react to **THE STOCK MARKET**. your lights turn green when
your stock goes up and red when it goes down. your room becomes a real-time trading floor indicator.

| ![stock market visualization setup](https://cdn.hashnode.com/res/hashnode/image/upload/v1763052683721/4f82b289-1646-4bcd-aa82-8764ec78edff.jpeg) | ![live stock price sync](https://cdn.hashnode.com/res/hashnode/image/upload/v1763052840696/3365bc22-214d-4a88-a901-1f5d1758d91f.jpeg) |
| :---: | :---: |
| **setup in action** | **live price sync** |

```bash
python stock_visualizer.py                          # live, during market hours (9:15 AM - 3:30 PM IST)
python stock_replay.py                              # replays the last few hours, works anytime
python stock_replay.py --stock TCS --hours 6 --speed 60 --light <ip>
```

- 🟢 **GREEN**: above today's opening price
- 🔴 **RED**: below today's opening price
- 🟡 **YELLOW**: flat (within ±₹0.10)
- ✨ brightness scales with the size of the move, with smooth transitions between colours

**setup:** get a Groww Trade API token from https://groww.in/trade-api, then `cp .env.example .env` and set
`GROWW_AUTH_TOKEN` in it. stock tokens live in `data/instrument.csv`. everything else is in `stock_config.py`:

```python
TRADING_SYMBOL = "HDFCBANK"   # any NSE stock
LIGHT_IP = "192.168.1.52"     # from: python main.py discover
GREEN_COLOR = (0, 255, 100)   # price UP
RED_COLOR = (255, 50, 0)      # price DOWN
YELLOW_COLOR = (255, 200, 0)  # price NEUTRAL
SMOOTH_TRANSITIONS = True     # buttery fades between colours
REPLAY_SPEED = 20             # 20x: the default 4 hours replay in 12 minutes
HOURS_TO_FETCH = 4
```

```
[11:30:45] HDFCBANK | Price: ₹989.70 | Change: +₹7.40 (+0.75%) ↑ | Light: 🟢 GREEN (65%)
[11:30:46] HDFCBANK | Price: ₹989.65 | Change: +₹7.35 (+0.74%) ↑ | Light: 🟢 GREEN (65%)
[11:30:47] HDFCBANK | Price: ₹988.20 | Change: -₹1.40 (-0.14%) ↓ | Light: 🔴 RED (35%)
```

**epic use cases:** know if you're winning without checking your screen, "yo my room turns green when i make
money", and running it during salary negotiation calls. **your room literally becomes a stock ticker. this is the
future.**

## ⌨️ the CLI

```bash
python main.py discover                 # find every bulb on the network
python main.py status <ip>              # what is it doing right now
python main.py on <ip>
python main.py off <ip>
python main.py color <ip> <r> <g> <b>   # 0-255 each
```

## 🌐 the API

`python api_server.py` serves the web remote and a REST API on port 8000. interactive docs live at `/docs`.

| method | path | what it does |
| --- | --- | --- |
| GET | `/` | the web remote |
| GET | `/discover` | find all lights |
| GET | `/status` | status of the first light found |
| POST | `/on`, `/off` | turn the first light found on or off |
| POST | `/color` | set the first light found to `{r, g, b, brightness}` |
| GET | `/light/{ip}/status` | status of a specific light |
| POST | `/light/{ip}/on`, `/light/{ip}/off` | turn a specific light on or off |
| POST | `/light/{ip}/color` | set a specific light to `{r, g, b, brightness}` |

```bash
curl -X POST http://localhost:8000/light/<ip>/color \
  -H 'content-type: application/json' -d '{"r": 255, "g": 0, "b": 80, "brightness": 70}'
```

no bulbs on the network? the first-light routes answer `404 {"detail": "No lights found on network"}`.

## dev

```bash
pip install -r requirements-dev.txt
pytest
```

the tests never touch your real lights. the UDP tests talk to a fake bulb on 127.0.0.1, and a guard fails any test
that tries to send a packet anywhere else. they also check that all 13 audio modes only ever emit valid packets. CI
runs everything on python 3.13 and 3.14.

## security note

this runs on your local network with no auth, because the bulbs have none. don't expose it to the internet unless you
want random people changing your light colors (actually that sounds kinda fun).

the API sends no CORS headers, so a random website you visit can't read your bulbs' IPs or set their colours through
your browser. building your own frontend on another origin? allow exactly that origin:

```bash
WIZ_HACK_CORS_ORIGINS="http://localhost:3000" python api_server.py
```

## why i built this

1. i wanted custom automations the app doesn't support
2. reverse engineering IoT devices is fun
3. now i can control my lights from literally anywhere: scripts, cron jobs, webhooks, you name it
4. because i can

more things you can do with this: red light when you're in a meeting, scenes with your own gradients, automations
on literally anything (weather, github commits), RGB parties, and impressing your friends (or concerning them).

shoutout to [sbidy/pywizlight](https://github.com/sbidy/pywizlight) for the unofficial protocol docs.

## contributing

found a bug? want to add features? PRs welcome. this is a weekend hack that accidentally became useful.

## license

MIT, see [LICENSE](LICENSE). do whatever you want with it. third-party material in this repo (the Groww API docs,
the instrument list and the sample audio) belongs to its owners.

---

_built by someone who thinks RGB lights should be programmable_

_follow me on [linkedin](https://linkedin.com/in/shravanrevanna) for more questionable automation projects_

p.s. - yes i know there might be existing libraries for this. building it from scratch was the point >>

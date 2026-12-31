# Video bots

This repository has two separate GitHub Actions workflows that make vertical videos for free with Gemini, Blender and FFmpeg.

| Workflow | What it makes | Main files |
|---|---|---|
| Roblox style video | A blocky 3D "In this town" story, about 15 s | `story.py`, `render.py` |
| AI Horror Stories Bot | A horror "survival rules" story, sent to Buffer | `make_video.py`, `blender_render.py` |

The part on the Roblox workflow comes from its code. The part on the Horror bot comes from its earlier README: its code has not been reviewed.

Both use the secret `GEMINI_API_KEY`. If it is the same key or Google project, they also share the usage limits.

---

# 1. Roblox style video

## Workflow

Started by hand (**Actions > roblox style video > Run workflow**) with one input, `topic`. It runs on `ubuntu-24.04`, for at most 350 minutes.

1. Gets the repository.
2. Installs Blender, numpy, FFmpeg, DejaVu fonts, Python venv and `google-genai`.
3. Runs `python story.py "<topic>"` with `GEMINI_API_KEY`, `GEMINI_MODEL` and `TOPIC`.
4. Mixes `background.mp3` (volume 0.15, looped) into `video.mp4`. This is on top of the music `story.py` already makes.
5. Uploads `video.mp4` and `work/script.json` as the `video` artifact, kept 1 day.

## Data flow

topic -> Gemini -> `work/script.json` -> voices -> `work/N.json` per line -> `render.py` -> frames -> shot videos -> `video.mp4`

Gemini writes choices, not code. `render.py` turns them into the 3D scene.

## Files

| File | Role |
|---|---|
| `story.py` | Directs everything: story, voices, captions, sound, editing |
| `render.py` | Builds and renders one shot: `blender -b -P render.py -- shot.json outdir` |
| `background.mp3` | Music added by the workflow (required) |
| `style.json` | Optional style given to Gemini. Without it the run continues with no error |

## story.py

Settings at the top: `FPS` (30), `RFPS` (`RENDER_FPS`, 15), `TEXT_MODELS`, `TTS` (voice models), `VOICES` (voice per speaker), `FX` (voice effects), `SFX` (generated sounds), and the allowed lists `ACTIONS`, `CAMERAS`, `SETS`, `TIMES`, `PARTICLES`, `SHAPES`, `CHARACTERS`, `OBJECTS`.

| Function | What it does |
|---|---|
| `rgb` | Checks that a value is a color (not used elsewhere) |
| `color` | Cleans a color to three values from 0 to 1 |
| `vec` | Cleans a list of three numbers |
| `repair` | Fixes Gemini's JSON and drops unknown values. Needs at least 3 lines |
| `generate` | Tries each model, waits and retries. Stops the run if all fail |
| `script` | Holds the prompt and asks Gemini for the story |
| `voice` | Makes one voice file with Gemini text-to-speech |
| `narrate` | Reads all narrator lines in one request, then cuts at the pauses |
| `ff` | Runs FFmpeg |
| `length` | Length of a WAV file in seconds |
| `stamp` | Turns seconds into a caption timestamp |
| `captions` | Makes captions, 3 words at a time, key words colored |
| `sound` | Generates a sound from a formula |
| `main` | Runs the whole process and builds `video.mp4` |

`main` also makes the music, sound effects and the 1.5 s "PART 2?" card.

## render.py

| Function | What it does |
|---|---|
| `mat` | Creates or reuses a material (color, glow) |
| `link` | Adds an object to the scene |
| `shape` | Makes a box, sphere, cone or cylinder |
| `box` | Shortcut for a box |
| `empty` | Invisible point used to group parts |
| `key` | Saves an animation keyframe |
| `extras` | Adds details per character type (horns, wings, halo...) |
| `hammer` | Builds a hammer |
| `sword_prop` | Builds a sword object |
| `street_light` | Builds a street light |
| `character` | Builds a full character and applies `LOOKS` |
| `copies` | Places copies sharing one mesh (instancing) |
| `light` | Adds a light |

After the functions, the file builds in this order: set, street details, sky, cast, props, system window, animation, particles, snow, blood, camera, lights, render settings (Cycles, 432x768, 12 samples).

## What Gemini can choose

| Field | Values |
|---|---|
| Sets | `street`, `dungeon`, `cavern`, `canyon`, `void` |
| Time | `night`, `day`, `sunset` |
| Actions | `idle`, `walk`, `run`, `jump`, `point`, `swing`, `draw`, `power`, `fall`, `kneel`, `scared`, `turn` |
| Cameras | `close`, `wide`, `push`, `aerial`, `low`, `ots`, `orbit` |
| Effects (`fx`) | `sparks`, `heal`, `shatter`, `embers`, `blood` |
| Snow | `true` or `false`, outdoors only |
| Roles | `hero`, `other`, `boss`, `extra` |
| Character types | `demon_king`, `angel`, `reaper`, `big_monster`, `small_monster`, `school_kid`, `sorcerer_mentor`, `rookie_fighter`, `mom` |
| Objects | `sword`, `hammer`, `street_light` |

`props` can also be any mix of boxes, spheres, cones and cylinders, with position, size, color, glow and movement.

## Known limits

- Props have no collision check, so they can float or hide a character.
- Held weapons show only during `draw`, `swing`, `power` and `run`, never with a system window.
- The boss appears only in `cavern`, or when acting or speaking.
- Gemini may not follow the line or word limits.

---

# 2. AI Horror Stories Bot

A free, automatic bot. It tells a short horror "survival rules" story in 3D, adds voice, captions and sound, and sends the video to Buffer. It runs until every topic in `topics.csv` is used.

## Original design

- Vertical 9:16, 1080x1920, 30 fps, about 30 s.
- A simple mannequin ("you") in a place, sometimes with a creature behind.
- 7 story segments, 54-58 words, one calm narrator.
- Segments 1-2: late-night setting, first wrong thing, "the last rule saves your life". Segments 3, 5, 6: rules one, two and three. Segment 4: re-hook. Segment 7: "What do you do? Comment below."
- Big moment at segment 5: a riser, then 0.8 s without drone and music.
- Captions: 3 words at a time, white with black outline, key words in red.
- Hook style rotates between videos.
- Voice: edge-tts. Sound: drone, glass, riser, effects and music.

## What it does now

1. `patch_card_face.py` patches the code at each run (faces, phone and paper close-ups, faster render).
2. `make_video.py` uses `fixed_script.json` if it exists ("Last Train", 11 segments). Otherwise Gemini writes a script from `topics.csv`.
3. Gemini TTS reads the whole story in one request, then the audio is cut into segments.
4. `blender_render.py` renders one shot per segment at 432x768, 10 fps.
5. FFmpeg scales to 1080x1920 and adds captions and sound.
6. `queue_to_buffer.py` uploads through Cloudinary and sends to Buffer.

The video stops at 60 seconds. The big moment is now at the start of segment 7.

## Latest changes

| Part | Change |
|---|---|
| Camera | Turns around the target in normal shots, up to 25 degrees each way, limited inside the hallway |
| Opening | Station seen from behind, the man runs after the train |
| Train | Red and white, fairy lights, wreath, snowy roof |
| Santa | Slams down, punches the man, knocks him down |
| Scene 2 | Same angle as the opening, gates slam, the man jumps |
| Hat | The man wears a Christmas hat |
| Voice | Gemini TTS, voice Algenib, expressive horror style |
| Backup voice | `gemini-3.8-flash-tts`, then `gemini-3.8-flash-lite-tts` |
| Music | Background music removed, drone kept |
| Jingle Bells | Plays once when Santa lands |
| Story | New Christmas opening lines |

## Modes (`mode.txt` or "Run workflow")

| Mode | Effect |
|---|---|
| `test` | Makes a video, does not send it |
| `one` | Makes and sends one video. If saved in `mode.txt`, every push does this |
| `schedule` | Sends videos at 07:00, 13:00 and 19:00 UTC |
| `none` | Nothing runs automatically |

While `fixed_script.json` exists, every run makes the same story.

## Secrets

`GEMINI_API_KEY`, `BUFFER_API_KEY`, `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`.

## Not documented yet

The functions inside `patch_card_face.py`, `make_video.py`, `blender_render.py` and `queue_to_buffer.py`, and the workflow YAML file.

---

# Troubleshooting

| Problem | Check |
|---|---|
| `429 Too Many Requests` | Usage limit reached. Daily limits reset at midnight Pacific time |
| `voice: all models failed` or `script: all models failed` | Read the lines above: `429` is a limit, `404` a missing model |
| Blender failed | First Python error above that line |
| `text not found` (Horror bot) | A line that `patch_card_face.py` edits has changed |
| Nothing runs on schedule (Horror bot) | `mode.txt` must say `schedule` |

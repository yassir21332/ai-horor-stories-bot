# AI Horror Stories Bot

A free, automatic bot that turns a horror "survival rules" story into a vertical video: 3D scenes in Blender, narration, captions, sound and music. It runs on GitHub Actions and sends the video to Buffer.

## How one video is made

1. `patch_card_face.py` patches the code at the start of each run (faces, phone and paper close-ups, faster render).
2. `make_video.py` takes the story from `fixed_script.json` if that file exists. Otherwise Gemini writes it from the next unused topic in `topics.csv`.
3. Gemini TTS reads each segment (model `gemini-3.8-flash-tts`, voice `Algenib`, expressive horror style).
4. `blender_render.py` renders one shot per segment.
5. FFmpeg scales to 1080x1920 at 30 fps and adds captions, drone, sound effects and music.
6. `queue_to_buffer.py` uploads through Cloudinary and sends to Buffer.

## Video style

- **Opening (every video):** Ashford Road station seen from behind. The train leaves, the man runs after it, then stops.
- **Camera:** in the other shots it turns slowly around the character, from -25° to +25°.
- **Close-ups:** text written on a phone or a paper is shown large.
- **Captions:** 3 words at a time, key words in red.

## Current settings

| Setting | Value |
|---|---|
| Render | 432x768, 10 fps, then scaled by FFmpeg |
| Maximum length | 60 seconds (longer stories are cut off) |
| Schedule | 07:00, 13:00 and 19:00 UTC |
| Script model | `gemini-3.8-flash` |

## Modes (`mode.txt` or "Run workflow")

| Mode | Effect |
|---|---|
| `test` | Makes a video, does not send it |
| `one` | Makes and sends one video. If saved in `mode.txt`, every push does this |
| `schedule` | The 3 daily runs make and send videos |
| `none` | Nothing runs automatically |

**Important:** while `fixed_script.json` exists, every run makes the same story ("Last Train") and ignores `topics.csv`. Delete or rename it to get new stories.

## Secrets

`GEMINI_API_KEY` (needed for the voice too), `BUFFER_API_KEY`, `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`. The Buffer channel IDs are in `.github/workflows/space.yml`.

## Main files

| File | Role |
|---|---|
| `make_video.py` | Script, voice, captions, sound, final video |
| `blender_render.py` | Places, characters, camera, effects, opening shot |
| `catalog.py` | Names Gemini is allowed to use |
| `sfx.py` | Sound effects |
| `fixed_script.json` | Optional fixed story |
| `topics.csv` | Story ideas and their status |
| `music.mp3` | Background music |
| `first.png` | Cover, shown on the first frame |

## Problems

| Problem | Check |
|---|---|
| `Gemini voice failed` | API key, or the free limit is used up |
| `Blender failed` | First Python error above that line in the log |
| `text not found` in the patch step | A line that `patch_card_face.py` edits has changed |
| Nothing runs on schedule | `mode.txt` must say `schedule` |

# AI Horror Stories Bot

A free, automatic bot. It tells a short horror "survival rules" story in 3D with Blender, adds a voice, captions and sound, and sends the video to Buffer. It runs on GitHub Actions.

## Goals
- Zero cost: GitHub Actions, the free Gemini API, Blender.
- Zero manual work: each run makes one video.
- Keep going until every topic in `topics.csv` is used.

## Original design
- Vertical 9:16, 1080x1920, 30 fps, about 30 seconds.
- A simple mannequin ("you") in a place, sometimes with a creature behind.
- 7 story segments, 54-58 words, one calm narrator.
  - Segments 1-2: late-night setting, first wrong thing, "the last rule saves your life".
  - Segments 3, 5, 6: rules one, two and three. Segment 4: the re-hook.
  - Segment 7: "What do you do? Comment below."
- Big moment at segment 5: a riser, then 0.8 s without drone and music.
- Captions: 3 words at a time, white with black outline, key words in red.
- Hook style rotates between videos.
- Voice: edge-tts. Sound: drone, glass, riser, effects and music.

## What it does now
1. `patch_card_face.py` patches the code at the start of each run (faces, phone and paper close-ups, faster render).
2. `make_video.py` uses `fixed_script.json` if it exists ("Last Train", 11 segments). Otherwise Gemini writes a script from `topics.csv`.
3. Gemini TTS reads the whole story in one request. The audio is then cut into segments.
4. `blender_render.py` renders one shot per segment at 432x768, 10 fps.
5. FFmpeg scales to 1080x1920, adds captions and sound.
6. `queue_to_buffer.py` uploads through Cloudinary and sends to Buffer.

The video stops at 60 seconds. The big moment is at the start of segment 7.

## Latest changes
| Part | Change |
|---|---|
| Camera | Turns around the target during normal shots, up to 25° each way, limited inside the hallway |
| Opening | Station seen from behind, the man runs after the train |
| Train | Red and white, fairy lights, wreath, snowy roof |
| Santa | Slams down, punches the man, knocks him down |
| Scene 2 | Same angle as the opening, gates slam, the man jumps |
| Hat | The man wears a Christmas hat |
| Voice | Gemini TTS, voice `Algenib`, expressive horror style |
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

## Problems
| Problem | Check |
|---|---|
| `429 Too Many Requests` | Free voice limit reached. It resets at midnight Pacific time |
| `Blender failed` | First Python error above that line |
| `text not found` | A line that `patch_card_face.py` edits has changed |
| Nothing runs on schedule | `mode.txt` must say `schedule` |

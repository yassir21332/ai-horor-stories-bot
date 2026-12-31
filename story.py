"""python story.py "topic"  ->  video.mp4"""
import json, os, re, subprocess as sp, sys, time, wave
from google import genai
from google.genai import types

FPS = 30                                   # final video
RFPS = int(os.getenv("RENDER_FPS", "15"))  # Blender frames per second
MODEL = os.environ["GEMINI_MODEL"]
# free-tier models, tried in this order (GEMINI_MODEL goes first)
TEXT_MODELS = [MODEL, "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite",
               "gemini-3.1-flash-lite", "gemini-2.5-flash-lite", "gemini-4-hydrogen"]
TTS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", "gemini-2.5-flash-preview-tts"]
VOICES = {"narrator": "Algieba", "hero": "Puck", "other": "Kore", "system": "Charon", "boss": "Fenrir", "extra": "Aoede"}
FX = {  # ffmpeg voice effect per speaker
    "narrator": "asetrate=48000*1.25,aresample=48000,highpass=f=80,equalizer=f=200:t=q:w=1:g=2,equalizer=f=3500:t=q:w=1:g=2,"
                "acompressor=threshold=-18dB:ratio=3",
    "hero": "acompressor=threshold=-18dB:ratio=3",
    "other": "acompressor=threshold=-18dB:ratio=3",
    "extra": "acompressor=threshold=-18dB:ratio=3",
    "system": "highpass=f=250,lowpass=f=5000,chorus=0.6:0.9:40:0.4:0.25:2,aecho=0.8:0.6:45:0.35",
    "boss": "asetrate=48000*0.78,aresample=48000,atempo=1.18,bass=g=6,aecho=0.8:0.8:110|190:0.4|0.25",
}
SFX = {  # (sound, seconds)
    "boom": ("0.9*sin(2*PI*(60*t-18*t*t))*exp(-3*t)", 1.4),
    "chime": ("0.25*(sin(2*PI*880*t)+sin(2*PI*1320*t)*gt(t,0.12))*exp(-4*t)", 1),
    "alarm": ("0.25*sin(2*PI*960*t)*lt(mod(t,0.3),0.15)", .9),
    "shatter": ("0.5*(random(0)*2-1)*exp(-9*t)+0.2*sin(2*PI*3100*t)*exp(-7*t)", .8),
    "sword": ("0.3*sin(2*PI*(1800*t+1500*t*t))*exp(-5*t)+0.15*(random(0)*2-1)*exp(-12*t)", .8),
    "heal": ("0.2*sin(2*PI*(300*t+250*t*t))*sin(PI*t/1.2)", 1.2),
    "whoosh": ("0.4*(random(0)*2-1)*pow(sin(PI*t/0.6),3)", .6),
    "rumble": ("0.6*sin(2*PI*42*t)*(0.6+0.4*random(0))*sin(PI*t/1.5)", 1.5),
}
ACTIONS = ["idle", "walk", "run", "jump", "point", "swing", "draw", "power", "fall", "kneel", "scared", "turn"]
CAMERAS = ["close", "wide", "push", "aerial", "low", "ots", "orbit"]
SETS = ["street", "dungeon", "cavern", "canyon", "void"]
TIMES = ["night", "day", "sunset"]
PARTICLES = ["", "sparks", "heal", "shatter", "embers"]
SHAPES = ["box", "sphere", "cone", "cylinder"]
CHARACTERS = ["demon_king", "angel", "reaper", "big_monster", "small_monster", "school_kid",
              "sorcerer_mentor", "rookie_fighter", "mom"]
OBJECTS = ["sword", "hammer", "street_light"]
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options={"api_version": "v1beta"})

def rgb(v):
    return isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)

def color(v, default):
    try:
        v = [float(x) for x in v][:3]
        assert len(v) == 3
        if max(v) > 1:
            v = [x / 255 for x in v]
        return [min(1, max(0, x)) for x in v]
    except Exception:
        return default

def vec(v):
    try:
        v = [float(x) for x in v]
        return v if len(v) == 3 else None
    except Exception:
        return None

def repair(d):
    """Fix small mistakes in the script instead of throwing it away."""
    if isinstance(d, list):
        d = {"lines": d}
    cast = d.get("cast") if isinstance(d.get("cast"), dict) else {}
    base = {"hero": ([.1, .3, .8], [.05, .05, .1]), "other": ([.5, .1, .4], [.1, .1, .1]),
            "boss": ([.15, .02, .02], [.05, .02, .02]),
            "extra": ([.6, .2, .3], [.15, .08, .1])}
    out = {}
    for name, (shirt, pants) in base.items():
        if name == "extra" and not isinstance(cast.get(name), dict):
            continue  # fourth person only when the story needs one
        c = cast.get(name) if isinstance(cast.get(name), dict) else {}
        new = {"shirt": color(c.get("shirt"), shirt), "pants": color(c.get("pants"), pants),
               "sword": bool(c.get("sword")), "hammer": bool(c.get("hammer"))}
        if c.get("type") in CHARACTERS:
            new["type"] = c["type"]
        for k in ("hair", "scarf", "cape", "armor"):
            v = color(c.get(k), None)
            if v:
                new[k] = v
        out[name] = new
    lines = []
    for l in d.get("lines") or []:
        if not isinstance(l, dict) or not str(l.get("text") or "").strip():
            continue
        l["text"] = str(l["text"]).strip()
        for k, ok, default in (("speaker", VOICES, "narrator"), ("actor", out, "hero"),
                               ("action", ACTIONS, "idle"), ("camera", CAMERAS, "wide"),
                               ("set", SETS, lines[-1]["set"] if lines else "street"),
                               ("fx", PARTICLES, ""), ("sfx", SFX, ""),
                               ("time", TIMES, lines[-1]["time"] if lines else "night")):
            v = str(l.get(k) or "").strip().lower()
            l[k] = v if v in ok else default
        words = l.get("keywords")
        l["keywords"] = [str(w) for w in words] if isinstance(words, list) else []
        l["hud"], l["shake"] = str(l.get("hud") or ""), bool(l.get("shake"))
        l["snow"] = bool(l.get("snow"))
        props = []
        for p in l.get("props") if isinstance(l.get("props"), list) else []:
            if not isinstance(p, dict) or not vec(p.get("pos")):
                continue
            if p.get("kind") in OBJECTS:
                props.append({"kind": p["kind"], "pos": vec(p["pos"])})
                continue
            if not vec(p.get("size")):
                continue
            try:
                glow = float(p.get("glow") or 0)
            except (TypeError, ValueError):
                glow = 0
            props.append({"shape": str(p.get("shape") or "box"), "size": vec(p["size"]), "pos": vec(p["pos"]),
                          "color": color(p.get("color"), [.5, .5, .5]), "glow": glow,
                          "move": str(p.get("move") or "")})
        l["props"] = props
        lines.append(l)
    if len(lines) < 3:
        raise ValueError(f"only {len(lines)} usable lines")
    return {"cast": out, "lines": lines}

def generate(models, call, what, rounds=4, wait=30):
    """Try every model; wait and go around again if all fail."""
    alive = list(dict.fromkeys(models))
    for n in range(rounds):
        for model in list(alive):
            try:
                result = call(model, n)
                print(f"{what}: OK with {model}", flush=True)
                return result
            except Exception as e:
                print(f"{what}: {model} failed: {type(e).__name__}: {str(e)[:200]}", flush=True)
                if getattr(e, "code", None) in (403, 404):
                    alive.remove(model)  # this model will never work
        if not alive:
            break
        if n < rounds - 1:
            time.sleep(wait)
    sys.exit(f"{what}: all models failed")

def script(topic):
    style = open("style.json").read() if os.path.exists("style.json") else ""
    prompt = f"""Write an original "In this town" story of about 13 s when spoken, for a 3D blocky animated vertical video.
Topic: {topic}
Follow this style: {style}
Line 1 is a shocking hook of 3-7 words. Simple spoken English. Every line must be something we SEE happen.
Build tension, give one real twist, then end on a cliffhanger (a PART 2? card is added automatically).
Return JSON:
{{"cast": {{"hero": {{"type": "...", "hammer": bool, "shirt": [r,g,b], "pants": [r,g,b], "hair": [r,g,b], "scarf": [r,g,b], "cape": [r,g,b], "armor": [r,g,b], "sword": bool}},
  "other": {{...}}, "boss": {{...}}, "extra": {{...}}}},
 "lines": [{{"speaker": "{'|'.join(VOICES)}", "actor": "hero|other|boss|extra", "text": "...",
   "style": "how to say it, e.g. terrified whisper", "pause": 0.1,
   "action": "{'|'.join(ACTIONS)}", "camera": "{'|'.join(CAMERAS)}", "set": "{'|'.join(SETS)}", "time": "{'|'.join(TIMES)}",
   "fx": "{'|'.join(PARTICLES)}", "sfx": "{'|'.join(SFX)} or empty", "hud": "text of a floating system window, or empty",
   "shake": bool, "snow": bool, "keywords": ["..."],
   "props": [{{"shape": "{'|'.join(SHAPES)}", "size": [x,y,z], "pos": [x,y,z], "color": [r,g,b], "glow": 0, "move": "rise|fall|float|spin|grow or empty"}}]}}]}}
Rules:
- Colors are 0-1. cast.boss and cast.extra are optional; scarf, cape, armor are optional.
- Each cast member may have "type", exactly one of: {', '.join(CHARACTERS)}. Pick what fits the topic.
- A prop may instead be {{"kind": "...", "pos": [x,y,z]}} with kind exactly one of: {', '.join(OBJECTS)}. Use z=0.
- Only write what the video can show: the sets, actions, characters and objects listed here. Build any other small object from "props" (firewood: brown cylinders, blood: flat red boxes on the floor).
- cast.extra is one more person (for example a mom). "snow": true on every line that happens in snow, outdoors only.
- Exactly 4 or 5 lines, at most 30 spoken words in total. Narrator at most a third of them, under 10 words each, only setup, twist and ending; characters, system and boss carry the story. Vary camera on every line. Use 1 or 2 different sets.
- "time" is the sky and must match the story; change it only when the story says time passed.
- IMPORTANT: build in "props" every object a line mentions, from 3-25 shapes combined (door, timer, chest, monster, neon sign...).
  Characters stand at y=0 and are 2.7 high. The camera looks toward +y. Put big props at y between 2 and 8.
- "pause" is seconds of silence after the line, 0.05-0.7. Longer before a twist."""
    def call(model, n):
        r = client.models.generate_content(model=model, contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json"))
        text = re.sub(r"^```(?:json)?|```$", "", r.text.strip(), flags=re.M)
        return repair(json.loads(text))
    return generate(TEXT_MODELS, call, "script", wait=20)

def voice(line, path):
    cfg = types.GenerateContentConfig(response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=VOICES[line["speaker"]]))))
    def call(model, n):
        text = line["text"]
        if n == 0 and line.get("style") and "3.8" in model:  # acting style, first round only
            text = [{"role": "user", "parts": [{"text": text, "speech_metadata": {"style": line["style"]}}]}]
        r = client.models.generate_content(model=model, contents=text, config=cfg)
        data = r.candidates[0].content.parts[0].inline_data.data
        if data[:4] == b"RIFF":
            open(path, "wb").write(data)
        else:
            with wave.open(path, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
                w.writeframes(data)
    generate(TTS, call, "voice", rounds=6, wait=45)

NARRATOR_STYLE = ("warm, smooth, slightly mischievous storyteller, smiling, wry and amused, "
                  "conversational, with a clear pause between paragraphs")

def narrate(lines):
    """One TTS call for every narrator line (same tone), then cut at the pauses."""
    idx = [i for i, l in enumerate(lines) if l["speaker"] == "narrator"]
    if not idx:
        return
    texts = [lines[i]["text"] for i in idx]
    whole = "work/narrator.wav"
    voice({"speaker": "narrator", "text": "\n\n".join(texts), "style": NARRATOR_STYLE}, whole)
    total = length(whole)
    log = sp.run(["ffmpeg", "-i", whole, "-af", "silencedetect=noise=-35dB:d=0.25", "-f", "null", "-"],
                 capture_output=True, text=True, check=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", log)]
    pauses = [((a + b) / 2, b - a) for a, b in zip(starts, ends)]
    chars, done, cuts = sum(map(len, texts)), 0, [0.0]
    for text in texts[:-1]:
        done += len(text)
        guess = total * done / chars
        near = [(abs(m - guess) - 3 * d, m) for m, d in pauses
                if m > cuts[-1] + 0.4 and abs(m - guess) < 4]
        if not near:
            print("warning: no pause found, narrator cut is estimated")
        cuts.append(min(near)[1] if near else max(guess, cuts[-1] + 0.4))
    cuts.append(total)
    for i, a, b in zip(idx, cuts, cuts[1:]):
        ff("-i", whole, "-af", f"atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS", f"work/{i}.raw.wav")

def ff(*args):
    sp.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)

def length(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()

def stamp(t):
    c = int(round(t * 100))
    return f"{c//360000}:{c//6000%60:02}:{c//100%60:02}.{c%100:02}"

def captions(line, start, seconds, first):
    words = line["text"].split()
    keys = {re.sub(r"\W", "", k).lower() for p in line.get("keywords", []) for k in p.split()}
    loud = first or line["speaker"] in ("system", "boss")
    name = "Loud" if loud else "Quiet" if line["speaker"] in ("hero", "other", "extra") else "Main"
    total, at, out = sum(len(w) + 1 for w in words), start, []
    for i in range(0, len(words), 3):
        group = words[i:i + 3]
        dur = seconds * sum(len(w) + 1 for w in group) / total
        shown = []
        for w in group:
            clean = re.sub(r"[{}\\]", "", w)
            clean = clean.upper() if loud else clean
            hot = re.sub(r"\W", "", w).lower() in keys
            shown.append(r"{\c&H00D7FF&}" + clean + r"{\r}" if hot else clean)
        pop = r"{\fscx80\fscy80\t(0,100,\fscx100\fscy100)}"
        out.append(f"Dialogue: 0,{stamp(at)},{stamp(at + dur)},{name},,0,0,0,,{pop}{' '.join(shown)}")
        at += dur
    return out

def sound(expr, dur, path):
    ff("-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={dur}", path)

def main():
    topic = sys.argv[1]
    os.makedirs("work", exist_ok=True)
    d = script(topic)
    json.dump(d, open("work/script.json", "w"), indent=1)
    events, clips, voices, hits, t = [], [], [], [], 0.0
    narrate(d["lines"])
    for i, line in enumerate(d["lines"]):
        raw, wav, job, frames, clip = (f"work/{i}.raw.wav", f"work/{i}.wav", f"work/{i}.json",
                                       os.path.abspath(f"work/f{i}"), f"work/{i}.mp4")
        if line["speaker"] != "narrator":
            voice(line, raw)
        trim = "silenceremove=start_periods=1:start_threshold=-45dB"
        ff("-i", raw, "-af", f"aresample=48000,{trim},areverse,{trim},areverse,{FX[line['speaker']]}",
           "-ac", "1", "-ar", "48000", wav)
        seconds = length(wav)
        try:
            pause = min(.7, max(.05, float(line.get("pause", .15))))
        except (TypeError, ValueError):
            pause = .15
        n = int((seconds + pause) * RFPS) + 1
        json.dump({**line, "cast": d["cast"], "fps": RFPS, "frames": n}, open(job, "w"))
        sp.run(["blender", "-b", "--python-exit-code", "1", "-P", "render.py", "--", job, frames], check=True)
        dur = n / RFPS
        ff("-framerate", str(RFPS), "-i", f"{frames}/f_%04d.png",
           "-vf", "hqdn3d=3:3:4:4,scale=1080:1920:flags=lanczos,split[a][b];[b]curves=all='0/0 0.6/0 1/1',gblur=sigma=18[g];"
                  "[a]format=gbrp[a2];[g]format=gbrp[g2];[a2][g2]blend=all_mode=screen,"
                  f"eq=contrast=1.08:saturation=1.2,vignette=PI/5,fps={FPS},format=yuv420p",
           "-t", str(dur), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", clip)
        ff("-i", wav, "-af", "apad", "-t", str(dur), f"work/{i}.v.wav")
        voices.append(f"{i}.v.wav")
        clips.append(clip)
        events += captions(line, t, seconds, i == 0)
        if line.get("sfx") in SFX:
            hits.append((line["sfx"], t))
        if i == 0 or line.get("shake"):
            hits.append(("boom", t))
        elif i and line.get("set") != d["lines"][i - 1].get("set"):
            hits.append(("whoosh", max(0, t - .25)))
        t += dur
    # cliffhanger card
    ff("-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={FPS}:d=1.5", "-pix_fmt", "yuv420p",
       "-c:v", "libx264", "-preset", "veryfast", "work/end.mp4")
    clips.append("work/end.mp4")
    ff("-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "1.5", "work/end.v.wav")
    voices.append("end.v.wav")
    hits.append(("boom", t))
    events.append(f"Dialogue: 0,{stamp(t)},{stamp(t + 1.5)},Loud,,0,0,0,,PART 2?")
    total = t + 1.5
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: Main,DejaVu Serif,82,&H00E8F6FF,&H00000000,&H80000000,-1,0,1,6,3,2,70,70,430
Style: Quiet,DejaVu Serif,78,&H00E8F6FF,&H00000000,&H80000000,-1,-1,1,6,3,2,70,70,430
Style: Loud,DejaVu Serif,108,&H00FFFFFF,&H00000000,&H80000000,-1,0,1,8,4,8,60,60,260

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    open("work/c.ass", "w").write(head + "\n".join(events))
    open("work/list.txt", "w").write("".join(f"file '{os.path.basename(c)}'\n" for c in clips))
    open("work/voices.txt", "w").write("".join(f"file '{v}'\n" for v in voices))
    ff("-f", "concat", "-safe", "0", "-i", "work/voices.txt", "-af", "loudnorm=I=-15:TP=-1.5:LRA=9,aresample=48000", "work/voice.wav")
    # music: dark drone, low pulse, slow minor arpeggio
    music = ("0.16*sin(2*PI*55*t)+0.10*sin(2*PI*82.4*t)*(0.6+0.4*sin(2*PI*0.13*t))"
             "+0.45*sin(2*PI*48*mod(t,0.6667))*exp(-14*mod(t,0.6667))"
             "+0.07*sin(2*PI*if(lt(mod(t,2.6667),0.6667),220,if(lt(mod(t,2.6667),1.3333),261.6,"
             "if(lt(mod(t,2.6667),2),329.6,261.6)))*t)*exp(-4*mod(t,0.6667))")
    sound(music, total, "work/music.wav")
    args, mix = ["-i", "work/voice.wav", "-i", "work/music.wav"], []
    for k, (name, at) in enumerate(hits):
        expr, dur = SFX[name]
        sound(expr, dur, f"work/s{k}.wav")
        args += ["-i", f"work/s{k}.wav"]
        mix.append(f"[{k + 2}]adelay={int(at * 1000)}:all=1,volume=0.6[s{k}]")
    graph = mix + [
        "[0]asplit[v][key]",
        "[1]volume=0.55[m0];[m0][key]sidechaincompress=threshold=0.03:ratio=6:release=350[m]",
        "[v][m]" + "".join(f"[s{k}]" for k in range(len(hits))) +
        f"amix=inputs={len(hits) + 2}:duration=first:normalize=0,alimiter=limit=0.95[out]"]
    ff(*args, "-filter_complex", ";".join(graph), "-map", "[out]", "work/audio.wav")
    ff("-f", "concat", "-safe", "0", "-i", "work/list.txt", "-i", "work/audio.wav",
       "-vf", "ass=work/c.ass", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "video.mp4")

if __name__ == "__main__":
    main()

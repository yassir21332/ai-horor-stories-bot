"""python story.py "topic"  ->  video.mp4"""
import json, os, re, subprocess as sp, sys, time, wave
from google import genai
from google.genai import types

FPS = int(os.getenv("FPS", "30"))
MODEL = os.environ["GEMINI_MODEL"]  # the text model you already use
TTS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]
VOICES = {"narrator": "Algenib", "hero": "Puck", "other": "Kore"}
ACTIONS = ["idle", "walk", "run", "jump", "point", "swing", "power"]
CAMERAS = ["close", "wide", "push", "aerial", "low", "ots"]
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options={"api_version": "v1beta"})

def script(topic):
    style = open("style.json").read() if os.path.exists("style.json") else ""
    prompt = f"""Write an original "In this town" story, 40-60 s, ending on a cliffhanger.
Topic: {topic}
Follow this style: {style}
Return JSON:
{{"cast": {{"hero": {{"shirt": [r,g,b], "pants": [r,g,b], "sword": bool}}, "other": {{...}}}},
 "props": [{{"size": [x,y,z], "pos": [x,y,z], "color": [r,g,b], "glow": 0}}],
 "lines": [{{"speaker": "narrator|hero|other", "actor": "hero|other", "text": "...",
   "action": "{'|'.join(ACTIONS)}", "camera": "{'|'.join(CAMERAS)}",
   "shake": bool, "keywords": ["..."]}}]}}
Colors are 0-1. 10-16 short lines, mostly narrator. Line 1 is a shocking hook.
Props are boxes forming the story's special object, behind the characters (y between 3 and 8)."""
    for _ in range(3):
        try:
            r = client.models.generate_content(model=MODEL, contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"))
            d = json.loads(r.text)
            assert {"hero", "other"} <= set(d["cast"])
            for c in d["cast"].values():
                assert len(c["shirt"]) == 3 and len(c["pants"]) == 3
            for p in d["props"]:
                assert len(p["size"]) == len(p["pos"]) == len(p["color"]) == 3
            for l in d["lines"]:
                assert l["speaker"] in VOICES and l["actor"] in d["cast"] and l["text"]
                assert l["action"] in ACTIONS and l["camera"] in CAMERAS
            return d
        except Exception as e:
            print("script retry:", e)
            time.sleep(10)
    sys.exit("No valid script")

def voice(text, speaker, path):
    cfg = types.GenerateContentConfig(response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=VOICES[speaker]))))
    for attempt in range(6):
        try:
            r = client.models.generate_content(model=TTS[attempt % 2], contents=text, config=cfg)
            data = r.candidates[0].content.parts[0].inline_data.data
            if data[:4] == b"RIFF":
                open(path, "wb").write(data)
            else:
                with wave.open(path, "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
                    w.writeframes(data)
            return
        except Exception as e:
            print("voice retry:", e)
            time.sleep(30)
    sys.exit("Voice failed (free limit?)")

def ff(*args):
    sp.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)

def stamp(t):
    c = int(round(t * 100))
    return f"{c//360000}:{c//6000%60:02}:{c//100%60:02}.{c%100:02}"

def main():
    topic = sys.argv[1]
    os.makedirs("work", exist_ok=True)
    d = script(topic)
    json.dump(d, open("work/script.json", "w"), indent=1)
    events, clips, t = [], [], 0.0
    for i, line in enumerate(d["lines"]):
        wav, job, frames, clip = (f"work/{i}.wav", f"work/{i}.json",
                                  os.path.abspath(f"work/f{i}"), f"work/{i}.mp4")
        voice(line["text"], line["speaker"], wav)
        with wave.open(wav) as w:
            seconds = w.getnframes() / w.getframerate()
        n = int(seconds * FPS) + 2
        json.dump({**line, "cast": d["cast"], "props": d["props"], "fps": FPS, "frames": n}, open(job, "w"))
        sp.run(["blender", "-b", "--python-exit-code", "1", "-P", "render.py", "--", job, frames], check=True)
        boom = ";aevalsrc='0.5*sin(2*PI*55*t)*exp(-4*t)':d=1:s=48000[b];[v][b]amix=inputs=2:duration=first:normalize=0"
        audio = "[1:a]aresample=48000,apad" + ("[v]" + boom if line.get("shake") else "")
        ff("-framerate", str(FPS), "-i", f"{frames}/f_%04d.png", "-i", wav,
           "-filter_complex", audio + "[a]", "-map", "0:v", "-map", "[a]",
           "-vf", "scale=1080:1920", "-t", str(n / FPS), "-c:v", "libx264",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2", clip)
        words = line["text"].split()
        keys = {re.sub(r"\W", "", k).lower() for k in line.get("keywords", [])}
        total, at = sum(len(w) + 2 for w in words), t
        for word in words:
            dur = seconds * (len(word) + 2) / total
            color = r"{\c&H00FFFF&}" if re.sub(r"\W", "", word).lower() in keys else ""
            clean = re.sub(r"[{}\\]", "", word)
            events.append(f"Dialogue: 0,{stamp(at)},{stamp(at + dur)},W,,0,0,0,,{color}{clean}")
            at += dur
        t += n / FPS
        clips.append(clip)
    # cliffhanger card
    ff("-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={FPS}", "-f", "lavfi",
       "-i", "aevalsrc='0.6*sin(2*PI*45*t)*exp(-2*t)':s=48000", "-t", "1.5",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2", "work/end.mp4")
    clips.append("work/end.mp4")
    events.append(f"Dialogue: 0,{stamp(t)},{stamp(t + 1.5)},W,,0,0,0,,PART 2?")
    open("work/c.ass", "w").write("""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, Bold, Outline, Shadow, Alignment, MarginV
Style: W,DejaVu Sans,110,&H00FFFFFF,&H00000000,-1,7,3,2,480

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(events))
    open("work/list.txt", "w").write("".join(f"file '{os.path.basename(c)}'\n" for c in clips))
    ff("-f", "concat", "-safe", "0", "-i", "work/list.txt", "-vf", "ass=work/c.ass",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "copy", "video.mp4")

if __name__ == "__main__":
    main()

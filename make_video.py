import asyncio, json, os, random, subprocess, time
import requests, edge_tts

TOPICS = ["AI ka itihaas", "roz ki zindagi mein AI", "robot",
          "machine learning", "AI aur vigyan", "AI se savdhani"]

def get_script():
    prompt = (f"Topic: {random.choice(TOPICS)}. Write a 30 second YouTube Short "
              "in very simple Hindi (Devanagari). Use only well established facts. "
              "Return JSON: {\"title\": \"...\", \"lines\": [6 short sentences]}")
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           "gemini-3.8-flash:generateContent")
    for attempt in range(3):
        r = requests.post(url, timeout=120,
            headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
            json={"contents": [{"parts": [{"text": prompt}]}],
                  "generationConfig": {"responseMimeType": "application/json"}})
        if r.ok:
            break
        print(r.status_code, r.text)
        time.sleep(30)
    r.raise_for_status()
    return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])

def run(*cmd):
    subprocess.run(cmd, check=True)

def stamp(s):
    c = int(round(s * 100))
    return f"{c//360000}:{c//6000%60:02}:{c//100%60:02}.{c%100:02}"

async def main():
    data = get_script()
    events, files, now = [], [], 0.0
    for i, line in enumerate(data["lines"]):
        await edge_tts.Communicate(line, "hi-IN-SwaraNeural").save(f"{i}.mp3")
        run("ffmpeg", "-y", "-i", f"{i}.mp3", f"{i}.wav")
        length = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", f"{i}.wav"]))
        text = line.replace("{", "").replace("}", "").replace("\n", " ")
        events.append(f"Dialogue: 0,{stamp(now)},{stamp(now+length)},D,,0,0,0,,{text}")
        files.append(f"file '{i}.wav'")
        now += length

    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BorderStyle, Outline, Alignment, MarginL, MarginR, MarginV, Encoding
Style: D,Noto Sans Devanagari,84,&H00FFFFFF,&H00000000,1,4,5,90,90,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    open("sub.ass", "w", encoding="utf-8").write(header + "\n".join(events))
    open("list.txt", "w").write("\n".join(files))
    open("script.txt", "w", encoding="utf-8").write(
        data["title"] + "\n" + "\n".join(data["lines"]))

    run("ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x101830:s=1080x1920:r=30",
        "-f", "concat", "-safe", "0", "-i", "list.txt",
        "-vf", "ass=sub.ass", "-t", str(now),
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "48000", "video.mp4")

asyncio.run(main())

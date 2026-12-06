#!/usr/bin/env python3
"""60 秒演示：体检页截图 + 配音 + 字幕，输出 demo/demo.mp4（1080x1920）。"""
import os
import re
import subprocess
import sys
import time

from PIL import Image, ImageDraw, ImageFont

ROOT = "/home/chengxu/projects/fanqie-rank-scout/demo"
IMG = f"{ROOT}/img"
AUD = f"{ROOT}/audio"
BUILD = f"{ROOT}/build"
PIPER = "/home/chengxu/.hermes/installs/763d02b031d9b452/environments/4fa0ff61fe094934b567a3c2ac4cd334/venv/bin/piper"
MODEL = os.path.expanduser("~/.hermes/cache/piper-voices/zh_CN-huayan-medium.onnx")
URL = "https://xiaomomini.github.io/fanqie-rank-scout/checkup.html"
W, H = 1080, 1920
FONT_B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
GAP = 0.25

SEGS = [
    ("写完十万字，才发现题材凉了。问题不在你写得慢，在你动手之前，没人告诉你。", "1-hero.png"),
    ("打开这个页面，输入书名，或者选一个题材。", "1-hero.png"),
    ("它给你四个数：多少人在榜、中位在读、近七天在涨还是在跌、新书还有没有位置。", "2-verdict.png"),
    ("比如都市高武，三十八本在榜，七天跌了三成六。现在进场，偏晚。", "3-stats.png"),
    ("不用登录，不用下载，也不用填密钥。链接在主页，数据每天更新。", "4-top5.png"),
]


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print("FAIL:", " ".join(cmd)[:140])
        print(r.stderr[-400:])
        sys.exit(1)


def font(path, size):
    try:
        return ImageFont.truetype(path, size, index=2)
    except Exception:
        return ImageFont.truetype(path, size)


def end_card(path):
    im = Image.new("RGB", (W, H), (11, 12, 15))
    d = ImageDraw.Draw(im)
    f1, f2, f3 = font(FONT_B, 96), font(FONT_R, 42), font(FONT_R, 34)
    d.text((90, 300), "题材体检", font=f1, fill=(242, 244, 248))
    d.text((90, 440), "输入书名，10 秒知道这个题材还能不能写", font=f2, fill=(154, 166, 187))
    try:
        import qrcode
        qr = qrcode.QRCode(border=2, box_size=10)
        qr.add_data(URL)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        img = img.resize((520, 520))
        im.paste(img, ((W - 520) // 2, 700))
    except Exception as e:
        print("qr fail:", e)
    d.text((90, 1300), "扫码打开", font=f3, fill=(154, 166, 187))
    d.text((90, 1360), "xiaomomini.github.io/fanqie-rank-scout", font=f3, fill=(124, 108, 255))
    d.text((90, 1420), "/checkup.html", font=f3, fill=(124, 108, 255))
    im.save(path)


def tts():
    os.makedirs(AUD, exist_ok=True)
    meta = []
    for i, (text, img) in enumerate(SEGS, 1):
        out = f"{AUD}/p{i}.wav"
        r = subprocess.run([PIPER, "--model", MODEL, "--output_file", out],
                           input=text, capture_output=True, text=True)
        if r.returncode != 0:
            print("TTS fail:", r.stderr[-300:]); sys.exit(1)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                    "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip())
        meta.append({"i": i, "text": text, "img": img, "file": out, "dur": dur})
        print(f"  p{i}: {dur:.1f}s")
    return meta


def build(meta):
    os.makedirs(BUILD, exist_ok=True)
    for m in meta:
        out = f"{BUILD}/c{m['i']:02d}.mp4"
        dur = m["dur"] + GAP
        frames = int(dur * 25)
        vf = (f"scale=1296:2304,zoompan=z='min(zoom+0.00045,1.08)':"
              f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=25,format=yuv420p")
        run(["ffmpeg", "-y", "-loop", "1", "-i", f"{IMG}/{m['img']}", "-t", f"{dur:.3f}", "-vf", vf,
             "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-an", out])

    endcard = f"{BUILD}/endcard.png"
    end_card(endcard)
    end_dur = 4.0
    run(["ffmpeg", "-y", "-loop", "1", "-i", endcard, "-t", f"{end_dur}", "-vf",
         "scale=1080:1920,format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24",
         "-an", f"{BUILD}/c99.mp4"])

    with open(f"{BUILD}/list.txt", "w") as f:
        for m in meta:
            f.write(f"file '{BUILD}/c{m['i']:02d}.mp4'\n")
        f.write(f"file '{BUILD}/c99.mp4'\n")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"{BUILD}/list.txt", "-c", "copy", f"{BUILD}/video.mp4"])

    with open(f"{BUILD}/alist.txt", "w") as f:
        for m in meta:
            f.write(f"file '{m['file']}'\n")
    # 最后补 4 秒静音，对齐片尾
    run(["ffmpeg", "-y", "-f", "lavfi", "-t", "4", "-i", "anullsrc=r=22050:cl=mono", "-c:a", "pcm_s16le", f"{BUILD}/sil.wav"])
    with open(f"{BUILD}/alist.txt", "a") as f:
        f.write(f"file '{BUILD}/sil.wav'\n")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"{BUILD}/alist.txt", "-c", "copy", f"{BUILD}/audio.wav"])

    def ts(t):
        return f"{int(t//3600)}:{int(t%3600//60):02d}:{t%60:05.2f}"

    def wrap(t, n=12):
        lines = []
        while len(t) > n:
            cut = max((t.rfind(x, 0, n + 1) for x in "，、；：。！？"), default=-1)
            if cut < 6:
                cut = n - 1
            lines.append(t[:cut + 1])
            t = t[cut + 1:]
        if t:
            lines.append(t)
        return lines[:3]

    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans CJK SC,46,&H00FFFFFF,&H000000FF,&H00101010,&H00101010,0,0,0,0,100,100,0,0,1,3,0,2,70,70,230,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    rows, t = [], 0.0
    for m in meta:
        clauses = [p.strip() for p in re.split(r"(?<=[，。！？；：])", m["text"]) if p.strip()]
        chunks = []
        for c in clauses:
            while len(c) > 24:  # 超长从句在标点处切，不从词中间断
                cut = max((c.rfind(x, 0, 24) for x in "，、；："), default=-1)
                if cut < 8:
                    cut = 23
                chunks.append(c[:cut + 1])
                c = c[cut + 1:]
            if c:
                chunks.append(c)
        total = sum(len(c) for c in chunks) or 1
        ct = t
        for c in chunks:
            d = m["dur"] * len(c) / total
            txt = "\\N".join(wrap(c))
            rows.append(f"Dialogue: 0,{ts(ct)},{ts(ct+d)},Default,,0,0,0,,{txt}")
            ct += d
        t += m["dur"] + GAP
    with open(f"{BUILD}/subs.ass", "w") as f:
        f.write(head + "\n".join(rows) + "\n")

    out = f"{ROOT}/demo.mp4"
    run(["ffmpeg", "-y", "-i", f"{BUILD}/video.mp4", "-i", f"{BUILD}/audio.wav",
         "-vf", f"subtitles={BUILD}/subs.ass", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "23", "-c:a", "aac", "-b:a", "128k", "-shortest", out])
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip())
    print(f"  完成 {out} · {dur:.1f}s · {os.path.getsize(out)/1024/1024:.1f}MB")


if __name__ == "__main__":
    t0 = time.time()
    meta = tts()
    build(meta)
    print(f"  用时 {time.time()-t0:.0f}s")

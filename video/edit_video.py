"""Cut dead time (LLM / rate-limit waits) out of the raw demo recording and re-sync narration.

Segment times are from the scene log printed by make_video.py for this take.
Run: python video/edit_video.py
"""
import subprocess
from pathlib import Path

import imageio_ffmpeg

OUT = Path(__file__).parent / "out"
SRC = OUT / "dealmemory_demo.mp4"
FINAL = OUT / "dealmemory_demo_final.mp4"
FF = imageio_ffmpeg.get_ffmpeg_exe()

# (source start, source end, narration clip starting at segment start or None)
SEGMENTS = [
    (0.0, 20.0, "intro"),
    (58.8, 77.7, "app"),
    (77.7, 89.5, "generate"),
    (153.0, 157.5, None),        # left column streaming in, right side recalling
    (157.5, 171.9, "left"),
    (171.9, 197.3, "right"),
    (197.3, 209.0, "receipts"),
    (209.0, 224.5, "log"),
    (453.4, 459.4, "rebrief"),   # click; narration continues over the result below
    (485.2, 491.8, None),
    (491.8, 508.1, "ask"),
    (508.1, 525.0, "outro"),
]


def main() -> None:
    filters, vlabels, audio_inputs, amix = [], [], [], []
    t = 0.0
    for i, (a, b, narr) in enumerate(SEGMENTS):
        filters.append(f"[0:v]trim=start={a}:end={b},setpts=PTS-STARTPTS[v{i}]")
        vlabels.append(f"[v{i}]")
        if narr:
            idx = len(audio_inputs) // 2 + 1
            audio_inputs += ["-i", str(OUT / "audio" / f"{narr}.wav")]
            ms = int(t * 1000)
            filters.append(f"[{idx}:a]adelay={ms}|{ms}[a{idx}]")
            amix.append(f"[a{idx}]")
        t += b - a
    filters.append(f"{''.join(vlabels)}concat=n={len(SEGMENTS)}:v=1:a=0[vout]")
    filters.append(f"{''.join(amix)}amix=inputs={len(amix)}:normalize=0[aout]")
    cmd = [FF, "-y", "-i", str(SRC), *audio_inputs, "-filter_complex", ";".join(filters),
           "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "medium",
           "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "160k",
           "-t", f"{t:.2f}", str(FINAL)]
    subprocess.run(cmd, check=True, capture_output=True)
    print(f"Done: {FINAL} ({t:.0f}s)")


if __name__ == "__main__":
    main()

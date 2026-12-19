"""Generate the DealMemory demo video: drives the live app with Playwright at 1080p,
narrates with Windows text-to-speech, and muxes everything with ffmpeg.

Prereqs: Hindsight running, `streamlit run app.py` on :8501.
Run:     python video/make_video.py
Output:  video/out/dealmemory_demo.mp4
"""
from __future__ import annotations

import subprocess
import sys
import time
import wave
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).parent
OUT = ROOT / "out"
AUDIO = OUT / "audio"
APP = "http://localhost:8501"
W, H = 1920, 1080
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

SCENES = {
    "intro": "This is DealMemory, a sales intelligence agent that remembers every customer "
             "conversation, and learns from the deals you win and lose. It's built on Hindsight "
             "agent memory. Sales reps spend fifteen minutes before every call re-reading CRM notes, "
             "and they still forget what they promised. I wanted an agent that just knows.",
    "app": "Here's the app. We're selling accounts payable automation software, and we have four "
           "accounts in memory: two open deals, one we won, and one we lost. Every call note has "
           "been retained into Hindsight, with one memory bank per customer, plus a shared "
           "playbook bank for lessons from closed deals.",
    "generate": "Let's prep for a decision call with the CFO at Northwind Logistics. I'll turn on "
                "the comparison, so we run the same model twice: once with no memory, and once "
                "recalling from Hindsight.",
    "left": "On the left, the model without memory. It's generic. Identify the stakeholders, "
            "address pricing concerns, maybe offer incentives. For this deal, that last part is "
            "actively bad advice.",
    "right": "On the right, same model, with Hindsight memory. It knows Helen Zhao is the CFO and "
             "has final sign off. It knows she does not want to hear about replacing her team. It "
             "flags the commitments we owe them, with dates, and which ones are overdue. And the "
             "playbook section pulls in lessons from other deals: we lost Kestrel Manufacturing by "
             "discounting early, and we won Corvane Freight with a paid pilot instead.",
    "receipts": "And every claim is backed by a memory you can inspect. These are the exact facts "
                "Hindsight recalled for this brief. Nothing is invented.",
    "log": "Now let's log today's call. The notes say Dana has become our internal champion, "
           "Stampli offered a twenty percent discount, and I promised a customer reference by "
           "December second. One click, and it's retained into Northwind's memory bank.",
    "rebrief": "Generate the brief again, and it already knows. Dana is our champion, Stampli's "
               "discount is on the table, and the reference I owe them is now on the commitments "
               "list. The agent got better from one interaction.",
    "ask": "Finally, the playbook. I'll ask across all deals: how should I handle a competitor "
           "offering a twenty percent discount? The answer comes from what actually happened on "
           "deals we won and lost, not from generic sales advice.",
    "outro": "What surprised me most is that the biggest win wasn't retrieval. It was the write "
             "path. Deciding what to write back to memory, like turning a lost deal into a lesson, "
             "is what makes the agent improve over time. The code is on GitHub. Thanks for watching.",
}

CARD_CSS = """
body{margin:0;width:1920px;height:1080px;display:flex;flex-direction:column;justify-content:center;
align-items:center;background:radial-gradient(circle at 30% 20%,#1e3a5f,#0b1220 70%);color:#fff;
font-family:Segoe UI,Arial,sans-serif;text-align:center}
h1{font-size:110px;margin:0 0 20px}
h2{font-size:46px;font-weight:400;color:#9fc3ff;margin:0 0 60px}
.row{display:flex;gap:40px;font-size:34px}
.pill{background:#ffffff14;border:1px solid #ffffff30;border-radius:18px;padding:22px 34px}
.small{font-size:30px;color:#c9d6ea;margin-top:60px}
"""
INTRO_HTML = f"""<html><head><style>{CARD_CSS}</style></head><body>
<h1>🧠 DealMemory</h1><h2>A sales agent that never forgets a customer conversation</h2>
<div class="row"><div class="pill">Remembers every call</div><div class="pill">Flags forgotten promises</div>
<div class="pill">Learns from won &amp; lost deals</div></div>
<div class="small">Powered by Hindsight agent memory</div></body></html>"""
OUTRO_HTML = f"""<html><head><style>{CARD_CSS}</style></head><body>
<h1 style="font-size:80px">The win is in the write path</h1>
<h2>Retain every call → recall before every call → write lessons back</h2>
<div class="row"><div class="pill">deal-&lt;account&gt; banks</div><div class="pill">sales-playbook bank</div>
<div class="pill">Hindsight retain · recall</div></div>
<div class="small">github.com/Blushpen/ai-agent</div></body></html>"""


# ------------------------------------------------------------------ narration
def tts(name: str, text: str) -> float:
    AUDIO.mkdir(parents=True, exist_ok=True)
    wav = AUDIO / f"{name}.wav"
    txt = AUDIO / f"{name}.txt"
    txt.write_text(text, encoding="utf-8")
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        "$s.SelectVoice('Microsoft David Desktop');$s.Rate=1;"
        f"$s.SetOutputToWaveFile('{wav}');"
        f"$s.Speak([IO.File]::ReadAllText('{txt}'));$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    with wave.open(str(wav)) as w:
        return w.getnframes() / w.getframerate()


# ------------------------------------------------------------------ app helpers
def wait_idle(page: Page, timeout: float = 240) -> None:
    """Wait until Streamlit finishes the current run (no spinner, no 'running' widget)."""
    time.sleep(1.5)
    end = time.time() + timeout
    while time.time() < end:
        busy = page.locator('[data-testid="stSpinner"]').count() + \
            page.locator('[data-testid="stStatusWidget"] >> text=Running').count()
        if not busy:
            time.sleep(1)
            return
        time.sleep(0.5)


def scroll(page: Page, dy: int, steps: int = 8, x: int = 1150) -> None:
    page.mouse.move(x, 600)
    for _ in range(steps):
        page.mouse.wheel(0, dy / steps)
        time.sleep(0.12)


def tab(page: Page, label: str) -> None:
    page.get_by_role("tab", name=label).click()
    time.sleep(1.2)


# ------------------------------------------------------------------ main
def main() -> None:
    OUT.mkdir(exist_ok=True)
    print("Synthesising narration...")
    dur = {k: tts(k, v) for k, v in SCENES.items()}
    marks: list[tuple[str, float]] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": W, "height": H},
                                  record_video_dir=str(OUT / "raw"),
                                  record_video_size={"width": W, "height": H})
        page = ctx.new_page()
        t0 = time.monotonic()

        def scene(name: str):
            start = time.monotonic() - t0
            marks.append((name, start))
            print(f"  scene {name:<9} @ {start:6.1f}s (narration {dur[name]:.1f}s)")
            return start

        def hold(start: float, name: str, pad: float = 0.8) -> None:
            remaining = start + dur[name] + pad - (time.monotonic() - t0)
            if remaining > 0:
                time.sleep(remaining)

        # Intro card
        page.set_content(INTRO_HTML)
        s = scene("intro"); hold(s, "intro")

        # App overview
        page.goto(APP); page.wait_for_selector("text=DealMemory", timeout=60000); time.sleep(3)
        s = scene("app"); hold(s, "app")

        # Brief with comparison
        s = scene("generate")
        page.get_by_label("What's the next call?").fill("Decision call with the CFO next week")
        time.sleep(1)
        page.get_by_role("button", name="Generate brief").click()
        wait_idle(page)
        hold(s, "generate")

        s = scene("left"); scroll(page, 300, x=500); hold(s, "left")
        s = scene("right"); scroll(page, 500, steps=20, x=1400); time.sleep(4)
        scroll(page, 600, steps=25, x=1400); hold(s, "right")

        s = scene("receipts")
        scroll(page, 3000, steps=10)
        page.get_by_text("Deal memory (", exact=False).first.click()
        time.sleep(1.5); scroll(page, 400, steps=10)
        hold(s, "receipts")

        # Log a call (Nov 24 notes are pre-filled for Northwind)
        page.mouse.wheel(0, -20000); time.sleep(1)
        tab(page, "📝 Log a call")
        s = scene("log")
        page.get_by_role("button", name="Retain call").click()
        wait_idle(page)
        hold(s, "log")

        # Re-brief without comparison
        page.mouse.wheel(0, -20000); time.sleep(1)
        tab(page, "📋 Pre-call brief")
        s = scene("rebrief")
        page.get_by_text("Compare with a memory-less agent").click(); time.sleep(1)
        page.get_by_role("button", name="Generate brief").click()
        wait_idle(page)
        scroll(page, 500, steps=20)
        hold(s, "rebrief")

        # Ask playbook
        page.mouse.wheel(0, -20000); time.sleep(1)
        tab(page, "💬 Ask memory")
        s = scene("ask")
        page.get_by_text("All deals (playbook)").click(); time.sleep(0.8)
        q = page.get_by_label("Question")
        q.fill("How should I handle a competitor offering a 20% discount?")
        page.get_by_role("button", name="Ask").click()
        wait_idle(page)
        scroll(page, 300, steps=10)
        hold(s, "ask", pad=2.5)

        # Outro card
        page.set_content(OUTRO_HTML)
        s = scene("outro"); hold(s, "outro", pad=1.5)

        total = time.monotonic() - t0
        video_path = page.video.path()
        ctx.close(); browser.close()

    # ---- build audio track: each narration clip delayed to its scene start
    inputs, filters = [], []
    for i, (name, start) in enumerate(marks):
        inputs += ["-i", str(AUDIO / f"{name}.wav")]
        filters.append(f"[{i + 1}:a]adelay={int(start * 1000)}|{int(start * 1000)}[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(marks)))
    filters.append(f"{mix}amix=inputs={len(marks)}:normalize=0[aout]")
    final = OUT / "dealmemory_demo.mp4"
    cmd = [FFMPEG, "-y", "-i", str(video_path), *inputs,
           "-filter_complex", ";".join(filters),
           "-map", "0:v", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-vf", f"scale={W}:{H}", "-r", "30",
           "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.2f}", str(final)]
    subprocess.run(cmd, check=True, capture_output=True)
    print(f"\nDone: {final}  ({total:.0f}s)")


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Record a GIF from real local Flagship API HTTP responses, not fabricated screenshots.

Requires Python 3 and Pillow. Uses only 127.0.0.1. Runs the real Node server.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import socket
import subprocess
import time
import urllib.error
import urllib.request

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "flagship-api-demo.gif"
PORT = 38881

def request(method, path, data=None, content_type=None):
    headers = {}
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}{path}",
        method=method,
        data=data.encode("utf-8") if data is not None else None,
        headers=headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            status, raw = resp.status, resp.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    return status, json.loads(raw)

def frame(lines, title):
    im = Image.new("RGB", (1100, 450), "#0b1523")
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 20)
    font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 25)
    draw.rounded_rectangle((18, 18, 1080, 432), radius=15, fill="#122338", outline="#476179", width=2)
    draw.text((43, 40), "FLAGSHIP API  /  LIVE LOCAL DEMO", fill="#ffe082", font=font_title)
    draw.text((43, 92), title, fill="#8bd7ff", font=font_title)
    for i, line in enumerate(lines):
        draw.text((43, 155 + i * 36), line[:85], fill="#e8f1fa", font=font)
    draw.text((43, 400), "Recorded from localhost responses by scripts/record-demo.py", fill="#a5b8c9", font=font)
    return im

def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", PORT))
    env = os.environ.copy()
    env["PORT"] = str(PORT)
    server = subprocess.Popen(["node", "src/server.js"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for _ in range(35):
            if server.poll() is not None:
                raise RuntimeError("Node server exited before becoming ready")
            try:
                status, _ = request("GET", "/health")
                if status == 200:
                    break
            except (OSError, ValueError):
                time.sleep(0.15)
        else:
            raise RuntimeError("Local Node server did not become ready")
        scenarios = [
            ("Health endpoint", "GET", "/health", None, None, 200),
            ("Service status", "GET", "/api/v1/status", None, None, 200),
            ("Valid JSON", "POST", "/api/v1/validate", '{"name":"Demo User","role":"tester"}', "application/json", 200),
            ("Input validation", "POST", "/api/v1/validate", '{"name":""}', "application/json", 400),
            ("Unsupported content type", "POST", "/api/v1/validate", '{"name":"Demo"}', "text/plain", 415),
        ]
        frames = []
        for title, method, path, body, ctype, expected in scenarios:
            status, payload = request(method, path, body, ctype)
            if status != expected:
                raise AssertionError(f"{title}: expected {expected}, got {status}: {payload}")
            encoded = json.dumps(payload, indent=2, sort_keys=True).splitlines()
            lines = [f"$ {method} {path}", f"HTTP {status}", *encoded[:5]]
            frames.append(frame(lines, title))
        OUT.parent.mkdir(parents=True, exist_ok=True)
        frames[0].save(OUT, save_all=True, append_images=frames[1:], optimize=True, duration=[1300]*len(frames), loop=0)
        print(f"Recorded {len(frames)} real response frames to {OUT}")
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=5)

if __name__ == "__main__":
    main()

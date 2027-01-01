#!/usr/bin/env python3
"""Render deterministic synthetic showcase screenshots with real Firefox.

Each raw capture is a 390x844 viewport of the actual built card or card editor
running against local synthetic data only.  The final PNG embeds that capture
inside the shared vector blueprint mockup.  No network or Home Assistant
instance is contacted.
"""

from __future__ import annotations

import argparse
import base64
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import showcase_data as data  # noqa: E402

FIREFOX = Path("/Applications/Firefox.app/Contents/MacOS/firefox")
CARD_JS = ROOT / "custom_components" / "power_outages" / "frontend" / "power-outages-card.js"
PROFILES = ROOT / "tests" / "fixtures" / "theme_profiles.json"
MOCKUP = ROOT / "assets" / "mockups" / "iphone-blueprint.svg"
OUT_ROOT = ROOT / "assets" / "screenshots"
RAW_SIZE = (390, 844)
FINAL_SIZE = (800, 1280)
PROFILE_NAME = "halcyon-modern-dark"
TRANSPARENT_GIF = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")


def png_size(path: Path) -> tuple[int, int]:
    header = path.read_bytes()[:24]
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError(f"not a PNG: {path}")
    return struct.unpack(">II", header[16:24])


def profile_css() -> str:
    profile = json.loads(PROFILES.read_text(encoding="utf-8"))["profiles"][PROFILE_NAME]
    declarations = []
    for key, value in profile.items():
        if key == "colorScheme":
            continue
        prop = key if key.startswith("--") else f"--{key}"
        declarations.append(f"{prop}:{value};")
    declarations.append("color-scheme:dark;")
    return ":root{" + "".join(declarations) + "}"


def scene_html(payload: dict) -> str:
    isolation = ""
    if payload["scene"] == "configuration":
        isolation = (
            ".po-editor{padding:0 !important;max-width:none !important}"
            ".po-editor > *:not(.po-layout-section){display:none !important}"
        )
    elif payload["scene"] == "notifications":
        isolation = (
            ".po-editor{padding:0 !important;max-width:none !important;"
            "background:transparent !important}"
            ".po-editor > *:not(.po-notifications-section){display:none !important}"
            ".po-notifications-section > "
            "fieldset:not([data-notify-card='outage']){display:none !important}"
        )
    editor_config = dict(payload["config"], notifications=payload["notifications"])
    config_json = json.dumps(editor_config, ensure_ascii=False).replace("</", "<\\/")
    payload_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="{payload["lang"]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
{profile_css()}
html, body {{ margin:0; padding:0;
  background:var(--lovelace-background, var(--primary-background-color,#0b0e13));
  color:var(--primary-text-color,#eef1f7);
  font-family:var(--ha-font-family-body, var(--halcyon-font, sans-serif)); }}
body {{ min-height:100vh; box-sizing:border-box; padding:50px 14px 20px; overflow:hidden; }}
#stage {{ width:100%; max-width:390px; margin:0 auto; }}
power-outages-card, power-outages-card-editor {{ display:block; width:100%; }}
</style>
</head>
<body>
<div id="stage"></div>
<img src="/hold.gif" alt="" width="1" height="1"
  style="position:fixed;left:-10px;top:-10px;opacity:0" aria-hidden="true">
<script>
const PAYLOAD = {payload_json};
const EDITOR_CONFIG = {config_json};
(function () {{
  const NativeDate = Date;
  const FIXED_NOW = NativeDate.parse(PAYLOAD.now);
  class FixedDate extends NativeDate {{
    constructor(...args) {{ super(...(args.length ? args : [FIXED_NOW])); }}
    static now() {{ return FIXED_NOW; }}
  }}
  window.Date = FixedDate;
}})();
</script>
<script src="/card.js"></script>
<script>
(async function () {{
  const stage = document.getElementById("stage");
  const states = {{}};
  for (const [entityId, value] of Object.entries(PAYLOAD.states)) {{
    states[entityId] = Object.assign({{ entity_id: entityId }}, value);
  }}
  const hass = {{
    states,
    callWS: async function (message) {{
      if (message && message.type === "power_outages/runtime_calculate") {{
        return PAYLOAD.runtime.result;
      }}
      if (message && message.type === "power_outages/settings_save") return {{ ok: true }};
      return {{}};
    }},
  }};
  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  try {{
    if (PAYLOAD.scene === "configuration" || PAYLOAD.scene === "notifications") {{
      await customElements.whenDefined("power-outages-card-editor");
      const editor = document.createElement("power-outages-card-editor");
      stage.appendChild(editor);
      editor.setConfig(EDITOR_CONFIG);
      editor.hass = hass;
      if (editor._clearEditorTimers) editor._clearEditorTimers();
      if (typeof editor._requestPreview === "function") {{
        editor._previewSeq = (editor._previewSeq || 0) + 1;
        editor._requestPreview(editor._previewSeq);
      }}
      if (editor.updateComplete) await editor.updateComplete;
      await wait(160);
      if (editor.updateComplete) await editor.updateComplete;
      const style = document.createElement("style");
      style.textContent = {json.dumps(isolation)};
      editor.shadowRoot.appendChild(style);
      document.title = "ready";
    }} else {{
      await customElements.whenDefined("power-outages-card");
      const card = document.createElement("power-outages-card");
      stage.appendChild(card);
      card.setConfig(PAYLOAD.config);
      card.hass = hass;
      await wait(140);
      const wantsExpanded = ["overview", "outage", "runtime"].includes(PAYLOAD.scene);
      if (wantsExpanded) {{
        for (let attempt = 0; attempt < 20; attempt += 1) {{
          const toggle = card.shadowRoot && card.shadowRoot.querySelector(".po-runtime-toggle");
          if (toggle) {{
            if (toggle.getAttribute("aria-expanded") === "false") toggle.click();
            break;
          }}
          await wait(30);
        }}
      }}
      await wait(220);
      document.title = "ready";
    }}
  }} catch (error) {{
    document.title = "error: " + String(error && error.message || error);
  }}
}})();
</script>
</body>
</html>
"""


class ShowcaseHandler(BaseHTTPRequestHandler):
    directory: Path

    def log_message(self, format, *args):  # noqa: A003
        return

    def do_GET(self):  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/hold.gif":
            time.sleep(0.7)
            body = TRANSPARENT_GIF
            ctype = "image/gif"
        elif path == "/card.js":
            body = (self.directory / "card.js").read_bytes()
            ctype = "text/javascript; charset=utf-8"
        else:
            candidate = (self.directory / path.lstrip("/")).resolve()
            if not candidate.is_file() or self.directory.resolve() not in candidate.parents:
                self.send_error(404)
                return
            body = candidate.read_bytes()
            ctype = "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except BrokenPipeError:
            pass


def capture(url: str, output: Path, size: tuple[int, int], profile_dir: Path) -> None:
    if not FIREFOX.is_file():
        raise RuntimeError(f"Firefox not found: {FIREFOX}")
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        output.unlink()
    profile_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(FIREFOX),
        "--headless",
        "--no-remote",
        "--profile",
        str(profile_dir),
        "--screenshot",
        str(output),
        "--window-size",
        f"{size[0]},{size[1]}",
        url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=90, check=False)
    if not output.is_file():
        raise RuntimeError(f"Firefox screenshot failed for {url}: {result.stderr[-500:]}")
    actual = png_size(output)
    if actual != size:
        raise RuntimeError(f"unexpected capture size for {url}: {actual} != {size}")


def compose(raw_png: Path, final_png: Path, work_dir: Path) -> None:
    template = MOCKUP.read_text(encoding="utf-8")
    marker = '<g id="screen-content" clip-path="url(#screen-clip)"></g>'
    if marker not in template:
        raise RuntimeError("mockup SVG screen placeholder missing")
    encoded = base64.b64encode(raw_png.read_bytes()).decode("ascii")
    image = (
        '<g id="screen-content" clip-path="url(#screen-clip)">'
        f'<image x="140" y="78" width="520" height="1125.333333" preserveAspectRatio="none" '
        f'href="data:image/png;base64,{encoded}"/></g>'
    )
    composite_svg = work_dir / f"{final_png.stem}.svg"
    composite_svg.write_text(template.replace(marker, image), encoding="utf-8")
    profile = work_dir / f"profile-compose-{final_png.stem}"
    if profile.exists():
        shutil.rmtree(profile)
    capture(composite_svg.as_uri(), final_png, FINAL_SIZE, profile)
    shutil.rmtree(profile, ignore_errors=True)
    composite_svg.unlink(missing_ok=True)


def render(raw_dir: Path, out_dir: Path, scenes: list[str], languages: list[str]) -> None:
    data.validate_runtime_math()
    if not CARD_JS.is_file():
        raise RuntimeError(f"built card missing: {CARD_JS}")
    serve_dir = raw_dir / "serve"
    serve_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(CARD_JS, serve_dir / "card.js")
    payloads = {}
    for lang in languages:
        for scene in scenes:
            payload = data.build_scene(lang, scene)
            payloads[(lang, scene)] = payload
            (serve_dir / f"{lang}-{scene}.html").write_text(scene_html(payload), encoding="utf-8")

    handler = type("BoundHandler", (ShowcaseHandler,), {"directory": serve_dir})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    try:
        for lang in languages:
            for scene in scenes:
                raw_png = raw_dir / f"{lang}-{scene}-raw.png"
                profile = raw_dir / f"profile-{lang}-{scene}"
                if profile.exists():
                    shutil.rmtree(profile)
                url = f"http://127.0.0.1:{port}/{lang}-{scene}.html"
                started = time.monotonic()
                capture(url, raw_png, RAW_SIZE, profile)
                shutil.rmtree(profile, ignore_errors=True)
                final_png = out_dir / lang / f"{scene}.png"
                compose(raw_png, final_png, raw_dir)
                print(
                    f"{lang}/{scene}: raw {png_size(raw_png)} -> final {png_size(final_png)} "
                    f"({final_png.stat().st_size} B, {time.monotonic() - started:.1f}s)"
                )
    finally:
        server.shutdown()
        server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    parser.add_argument("--scenes", nargs="*", default=list(data.SCENES))
    parser.add_argument("--languages", nargs="*", default=["en", "pl"])
    parser.add_argument("--keep-raw", action="store_true")
    args = parser.parse_args()
    for scene in args.scenes:
        if scene not in data.SCENES:
            parser.error(f"unknown scene: {scene}")
    for lang in args.languages:
        if lang not in ("en", "pl"):
            parser.error(f"unknown language: {lang}")
    raw_dir = Path(tempfile.mkdtemp(prefix="po-showcase-raw-"))
    try:
        render(raw_dir, args.out, args.scenes, args.languages)
        if args.keep_raw:
            print(f"raw captures kept in {raw_dir}")
        return 0
    finally:
        if not args.keep_raw:
            shutil.rmtree(raw_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())

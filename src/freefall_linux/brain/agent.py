from __future__ import annotations

import argparse
import base64
import io
import os
import re
from typing import List, Optional
from PIL import Image
from freefall_linux.accessibility.atspi_table import UIElement, format_element_table, scan_desktop_elements
from freefall_linux.actions.executor import ActionCommand, ActionExecutor
from freefall_linux.capture.x11_stream import X11ScreenStream
from freefall_linux.safety.gate import SafetyGate

CLICK_HASH_RE = re.compile(r"^(click|double_click|right_click)\s+#(\d+)$", re.IGNORECASE)
CLICK_XY_RE = re.compile(r"^(click|double_click|right_click)\s+(\d+)\s+(\d+)$", re.IGNORECASE)
TYPE_HASH_RE = re.compile(r'^type\s+#(\d+)\s+"(.+)"$', re.IGNORECASE)
TYPE_RAW_RE = re.compile(r'^type\s+"(.+)"$', re.IGNORECASE)
KEY_RE = re.compile(r"^key\s+(\S+)$", re.IGNORECASE)
SCROLL_RE = re.compile(r"^scroll\s+(-?\d+)$", re.IGNORECASE)


def parse_action_line(line: str) -> Optional[ActionCommand]:
    text = line.strip()
    if not text or text.upper() in {"DONE", "WAIT", "NONE"}:
        return None
    if m := CLICK_HASH_RE.match(text):
        return ActionCommand(kind=m.group(1).lower(), target_index=int(m.group(2)))
    if m := CLICK_XY_RE.match(text):
        return ActionCommand(kind=m.group(1).lower(), x=int(m.group(2)), y=int(m.group(3)))
    if m := TYPE_HASH_RE.match(text):
        return ActionCommand(kind="type", target_index=int(m.group(1)), text=m.group(2))
    if m := TYPE_RAW_RE.match(text):
        return ActionCommand(kind="type", text=m.group(1))
    if m := KEY_RE.match(text):
        return ActionCommand(kind="key", key=m.group(1))
    if m := SCROLL_RE.match(text):
        return ActionCommand(kind="scroll", scroll_steps=int(m.group(1)))
    return None


def encode_image_b64(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


class FreefallLinuxAgent:
    def __init__(
        self,
        goal: str,
        model: str = "gpt-4o-mini",
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        window_filter: Optional[str] = None,
        drive_mode: bool = False,
        dry_run: bool = False,
        guide_mode: bool = False,
    ) -> None:
        self.goal = goal
        self.model = model
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "ollama")
        self.window_filter = window_filter
        self.guide_mode = guide_mode
        self.stream = X11ScreenStream()
        self.executor = ActionExecutor(drive_mode=drive_mode, dry_run=(dry_run or guide_mode))
        self.gate = SafetyGate()

    def decide_next_line(self, img: Image.Image, elements: List[UIElement]) -> str:
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        table_text = format_element_table(elements)
        b64 = encode_image_b64(img)
        sys_msg = (
            "Control a Linux X11 desktop. Reply with ONE command only:\n"
            'click #N | double_click #N | right_click #N | type #N "text" | key Return | scroll 3 | DONE'
        )
        resp = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": sys_msg},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": f"Goal: {self.goal}\n\nUI Elements:\n{table_text}"},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                    ],
                },
            ],
            max_tokens=64,
            temperature=0.0,
        )
        return (resp.choices[0].message.content or "").strip()

    def step_once(self) -> str:
        packet = self.stream.grab_if_changed()
        if packet is None:
            return "[SKIP] Screen unchanged"
        elements = scan_desktop_elements(window_filter=self.window_filter)
        raw_line = self.decide_next_line(packet.image, elements)
        cmd = parse_action_line(raw_line)
        if cmd is None:
            return f"[IDLE/DONE] Model returned: {raw_line!r}"
        label = next((el.name for el in elements if el.index == cmd.target_index), "")
        decision = self.gate.evaluate(cmd, target_label=label)
        if not decision.allowed:
            return f"[BLOCKED] {decision.reason}"
        return f"{raw_line} -> {self.executor.execute(cmd, elements)}"


def main() -> None:
    p = argparse.ArgumentParser(description="freefall-linux X11 desktop agent")
    p.add_argument("goal")
    p.add_argument("--model", default="gpt-4o-mini")
    p.add_argument("--base-url", default=None)
    p.add_argument("--window", default=None)
    p.add_argument("--drive", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--guide", action="store_true")
    a = p.parse_args()
    agent = FreefallLinuxAgent(a.goal, a.model, a.base_url, None, a.window, a.drive, a.dry_run, a.guide)
    print(agent.step_once())


if __name__ == "__main__":
    main()

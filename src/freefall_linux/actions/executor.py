from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import List, Optional
from freefall_linux.accessibility.atspi_table import UIElement


@dataclass
class ActionCommand:
    kind: str
    target_index: Optional[int] = None
    x: Optional[int] = None
    y: Optional[int] = None
    text: Optional[str] = None
    key: Optional[str] = None
    scroll_steps: int = 0


class ActionExecutor:
    def __init__(self, drive_mode: bool = False, dry_run: bool = False) -> None:
        self.drive_mode = drive_mode
        self.dry_run = dry_run

    def execute(self, cmd: ActionCommand, elements: List[UIElement]) -> str:
        target = next((el for el in elements if el.index == cmd.target_index), None) if cmd.target_index else None
        if self.dry_run:
            return f"[DRY-RUN] {cmd.kind} target={target.name if target else (cmd.x, cmd.y)}"
        if shutil.which("xdotool") is None:
            return "[WARN] xdotool not installed"
        if cmd.kind in {"click", "double_click", "right_click"}:
            cx, cy = target.center if target else (cmd.x or 0, cmd.y or 0)
            btn = "3" if cmd.kind == "right_click" else "1"
            reps = ["--repeat", "2"] if cmd.kind == "double_click" else []
            subprocess.run(["xdotool", "mousemove", str(cx), str(cy), "click", *reps, btn], check=False)
            return f"[OK] {cmd.kind} ({cx}, {cy})"
        if cmd.kind == "type" and cmd.text:
            subprocess.run(["xdotool", "type", "--delay", "12", cmd.text], check=False)
            return "[OK] typed text"
        if cmd.kind == "key" and cmd.key:
            subprocess.run(["xdotool", "key", cmd.key], check=False)
            return f"[OK] key {cmd.key}"
        return f"[NOOP] {cmd.kind}"

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

INTERACTIVE_ROLES = {
    "push button",
    "toggle button",
    "check box",
    "radio button",
    "text",
    "password text",
    "entry",
    "combo box",
    "menu item",
    "page tab",
    "link",
    "slider",
    "spin button",
}


@dataclass
class UIElement:
    index: int
    role: str
    name: str
    x: int
    y: int
    width: int
    height: int
    is_secret: bool = False

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)

    def format_line(self) -> str:
        label = "[REDACTED]" if self.is_secret else (self.name or "(unlabeled)")
        return f"#{self.index} [{self.role}] {label!r} ({self.x}, {self.y}, {self.width}, {self.height})"


def format_element_table(elements: List[UIElement]) -> str:
    if not elements:
        return "(no interactive AT-SPI2 elements detected)"
    return "\n".join(el.format_line() for el in elements)


def scan_desktop_elements(
    window_filter: Optional[str] = None,
    max_depth: int = 12,
    max_elements: int = 150,
) -> List[UIElement]:
    """Walk visible AT-SPI2 widgets and return indexed #N interactive elements."""
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    desktop = Atspi.get_desktop(0)
    results: List[UIElement] = []

    def walk(node: Atspi.Accessible, depth: int, in_matching_window: bool) -> None:
        if node is None or depth > max_depth or len(results) >= max_elements:
            return

        try:
            role_name = node.get_role_name() or ""
            name = (node.get_name() or "").strip()
        except Exception:
            return

        if depth == 2 and window_filter:
            in_matching_window = window_filter.lower() in name.lower()

        if in_matching_window and role_name in INTERACTIVE_ROLES:
            try:
                states = node.get_state_set()
                visible = states.contains(Atspi.StateType.VISIBLE)
                showing = states.contains(Atspi.StateType.SHOWING)
                comp = node.get_component_iface()
                if visible and showing and comp is not None:
                    rect = comp.get_extents(Atspi.CoordType.SCREEN)
                    if rect.width > 0 and rect.height > 0:
                        is_secret = role_name == "password text"
                        results.append(
                            UIElement(
                                index=len(results) + 1,
                                role=role_name,
                                name=name,
                                x=int(rect.x),
                                y=int(rect.y),
                                width=int(rect.width),
                                height=int(rect.height),
                                is_secret=is_secret,
                            )
                        )
            except Exception:
                pass

        try:
            count = node.get_child_count()
        except Exception:
            count = 0

        for i in range(count):
            if len(results) >= max_elements:
                break
            try:
                child = node.get_child_at_index(i)
                walk(child, depth + 1, in_matching_window)
            except Exception:
                continue

    walk(desktop, depth=0, in_matching_window=(window_filter is None))
    return results

# X11 xdotool fallback when AT-SPI2 exposes fewer than 5 desktop controls
_orig_scan_desktop_elements = scan_desktop_elements

def scan_desktop_elements(*args, **kwargs):
    results = _orig_scan_desktop_elements(*args, **kwargs)
    if len(results) >= 5:
        return results
    import subprocess
    try:
        wids = subprocess.check_output(["xdotool", "search", "--onlyvisible", "--name", ".*"], text=True).splitlines()
        for wid in wids:
            name = subprocess.check_output(["xdotool", "getwindowname", wid], text=True).strip()
            geom = subprocess.check_output(["xdotool", "getwindowgeometry", "--shell", wid], text=True)
            vals = dict(line.split("=", 1) for line in geom.splitlines() if "=" in line)
            w, h = int(vals.get("WIDTH", 0)), int(vals.get("HEIGHT", 0))
            if not name or w < 30 or h < 20:
                continue
            results.append(UIElement(
                index=len(results) + 1,
                role="window",
                name=name,
                x=int(vals.get("X", 0)),
                y=int(vals.get("Y", 0)),
                width=w,
                height=h,
                is_secret=False,
            ))
    except Exception:
        pass
    return results

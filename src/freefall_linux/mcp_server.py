from __future__ import annotations

from typing import Optional
from mcp.server.fastmcp import FastMCP
from freefall_linux.accessibility.atspi_table import format_element_table, scan_desktop_elements
from freefall_linux.actions.executor import ActionCommand, ActionExecutor
from freefall_linux.brain.agent import encode_image_b64
from freefall_linux.capture.x11_stream import X11ScreenStream
from freefall_linux.safety.gate import SafetyGate

mcp = FastMCP("freefall-linux")
_stream = X11ScreenStream()
_executor = ActionExecutor(drive_mode=False, dry_run=False)
_gate = SafetyGate()


@mcp.tool()
def get_ui_elements(window_filter: Optional[str] = None) -> str:
    """Scan visible X11 interactive controls via AT-SPI2 and return the #N element table."""
    elements = scan_desktop_elements(window_filter=window_filter)
    return format_element_table(elements)


@mcp.tool()
def capture_screen_b64() -> str:
    """Capture current primary X11 monitor as base64 PNG (forces fresh frame)."""
    _stream.reset()
    packet = _stream.grab_if_changed()
    if packet is None:
        return ""
    return encode_image_b64(packet.image)


@mcp.tool()
def perform_action(
    kind: str,
    target_index: Optional[int] = None,
    x: Optional[int] = None,
    y: Optional[int] = None,
    text: Optional[str] = None,
    key: Optional[str] = None,
    window_filter: Optional[str] = None,
    dry_run: bool = False,
) -> str:
    """Execute a safety-gated X11 action (click, double_click, right_click, type, key, scroll)."""
    elements = scan_desktop_elements(window_filter=window_filter)
    cmd = ActionCommand(kind=kind, target_index=target_index, x=x, y=y, text=text, key=key)
    label = next((el.name for el in elements if el.index == target_index), "")
    decision = _gate.evaluate(cmd, target_label=label)
    if not decision.allowed:
        return f"[BLOCKED] {decision.reason}"
    _executor.dry_run = dry_run
    return _executor.execute(cmd, elements)


if __name__ == "__main__":
    mcp.run()

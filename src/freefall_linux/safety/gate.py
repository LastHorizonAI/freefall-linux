from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional
from freefall_linux.actions.executor import ActionCommand

DANGEROUS_TEXT_PATTERNS = [
    re.compile(r"\bsudo\b", re.IGNORECASE),
    re.compile(r"\brm\s+-[rf]{1,2}\b", re.IGNORECASE),
    re.compile(r"\bmkfs\b", re.IGNORECASE),
    re.compile(r"\bdd\s+if=", re.IGNORECASE),
    re.compile(r"\bchmod\s+777\b", re.IGNORECASE),
    re.compile(r":\(\)\s*\{\s*:\|\:&\s*\};:"),
]

HIGH_RISK_LABEL_PATTERNS = [
    re.compile(r"\b(delete|remove|erase|format|wipe|pay|purchase|buy|checkout|send|submit|transfer|confirm order)\b", re.IGNORECASE),
]


@dataclass
class SafetyDecision:
    allowed: bool
    reason: str
    requires_confirmation: bool = False


class SafetyGate:
    """Code-enforced action interceptor and double-Esc abort controller."""

    def __init__(
        self,
        confirm_callback: Optional[Callable[[str], bool]] = None,
        double_esc_window_sec: float = 0.75,
    ) -> None:
        self.confirm_callback = confirm_callback
        self.double_esc_window_sec = double_esc_window_sec
        self._aborted = threading.Event()
        self._last_esc_ts: float = 0.0

    @property
    def is_aborted(self) -> bool:
        return self._aborted.is_set()

    def register_esc_press(self, now: Optional[float] = None) -> bool:
        """Record an Esc press; returns True if double-Esc abort triggered."""
        ts = time.monotonic() if now is None else now
        if self._last_esc_ts > 0.0 and (ts - self._last_esc_ts) <= self.double_esc_window_sec:
            self._aborted.set()
            return True
        self._last_esc_ts = ts
        return False

    def reset_abort(self) -> None:
        self._aborted.clear()
        self._last_esc_ts = 0.0

    def evaluate(self, cmd: ActionCommand, target_label: str = "") -> SafetyDecision:
        if self.is_aborted:
            return SafetyDecision(allowed=False, reason="Execution aborted by double-Esc kill switch")

        if cmd.kind == "type" and cmd.text:
            for pat in DANGEROUS_TEXT_PATTERNS:
                if pat.search(cmd.text):
                    return SafetyDecision(
                        allowed=False,
                        reason=f"Blocked high-risk payload matching {pat.pattern!r}",
                        requires_confirmation=True,
                    )

        if target_label:
            for pat in HIGH_RISK_LABEL_PATTERNS:
                if pat.search(target_label):
                    if self.confirm_callback is not None and self.confirm_callback(target_label):
                        return SafetyDecision(allowed=True, reason=f"User confirmed action on {target_label!r}")
                    return SafetyDecision(
                        allowed=False,
                        reason=f"Confirmation required before clicking high-risk control {target_label!r}",
                        requires_confirmation=True,
                    )

        return SafetyDecision(allowed=True, reason="OK")

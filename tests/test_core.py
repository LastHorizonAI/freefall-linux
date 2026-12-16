from freefall_linux.accessibility.atspi_table import UIElement, format_element_table
from freefall_linux.actions.executor import ActionCommand
from freefall_linux.brain.agent import parse_action_line
from freefall_linux.safety.gate import SafetyGate


def test_parse_action_line():
    cmd1 = parse_action_line("click #3")
    assert cmd1 is not None and cmd1.kind == "click" and cmd1.target_index == 3

    cmd2 = parse_action_line('type #4 "hola mundo"')
    assert cmd2 is not None and cmd2.kind == "type" and cmd2.text == "hola mundo"

    assert parse_action_line("DONE") is None


def test_password_redaction():
    el = UIElement(index=1, role="password text", name="mi_clave_123", x=10, y=20, width=100, height=30, is_secret=True)
    line = format_element_table([el])
    assert "[REDACTED]" in line
    assert "mi_clave_123" not in line


def test_safety_gate_blocks_dangerous_and_esc():
    gate = SafetyGate()
    bad_cmd = ActionCommand(kind="type", text="sudo rm -rf /")
    assert not gate.evaluate(bad_cmd).allowed

    risky_click = ActionCommand(kind="click", target_index=1)
    assert not gate.evaluate(risky_click, target_label="Delete All").allowed

    assert not gate.register_esc_press(now=10.0)
    assert gate.register_esc_press(now=10.3)
    assert not gate.evaluate(ActionCommand(kind="click", target_index=2), target_label="OK").allowed

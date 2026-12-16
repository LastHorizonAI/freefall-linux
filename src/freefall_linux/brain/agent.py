from __future__ import annotations
import os, re, sys
from openai import OpenAI
from freefall_linux.accessibility.atspi_table import scan_desktop_elements, format_element_table
from freefall_linux.actions.executor import ActionCommand, ActionExecutor
from freefall_linux.safety.gate import SafetyGate

def parse_action_line(line: str):
    line = line.strip()
    if not line or line.upper() == "DONE":
        return None
    m = re.search(r"click\s+#?(\d+)", line, re.I)
    if m:
        return ActionCommand(kind="click", target_index=int(m.group(1)))
    m = re.search(r'type\s+#?(\d+)\s+"([^"]*)"', line, re.I)
    if m:
        return ActionCommand(kind="type", target_index=int(m.group(1)), text=m.group(2))
    return None

def decide_next_action(goal: str, screenshot_b64: str, element_table: str, model: str = "llama3.2:3b"):
    client = OpenAI(
        base_url=os.getenv("OPENAI_BASE_URL", "http://localhost:11434/v1"),
        api_key=os.getenv("OPENAI_API_KEY", "ollama"),
    )
    r = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": f"Goal: {goal}\nUI Elements:\n{element_table}\nReply ONLY with one action like: click #1 or DONE"}],
        max_tokens=40,
    )
    return parse_action_line(r.choices[0].message.content or "")

def main():
    goal = sys.argv[1] if len(sys.argv) > 1 else "Inspect screen"
    dry_run = "--dry-run" in sys.argv
    model = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "llama3.2:3b"
    elements = scan_desktop_elements()
    table = format_element_table(elements)
    print(f"[SCAN] {len(elements)} UI elements detected")
    cmd = decide_next_action(goal, "", table, model=model)
    if not cmd:
        print("[AGENT] DONE (no action needed)")
        return
    gate = SafetyGate()
    target = next((e for e in elements if e.index == cmd.target_index), None)
    decision = gate.evaluate(cmd, target_label=target.name if target else "")
    if not decision.allowed:
        print(f"[BLOCKED] {decision.reason}")
        return
    print(ActionExecutor(dry_run=dry_run).execute(cmd, elements))

if __name__ == "__main__":
    main()

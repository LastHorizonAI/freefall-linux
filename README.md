# freefall-linux

Lightweight, safety-gated X11 desktop automation agent for Linux, inspired by [walidboulanouar/freefall](https://github.com/walidboulanouar/freefall).

## Features
- **Hybrid X11 UI Discovery**: Combines AT-SPI2 accessibility tree inspection with an automatic `xdotool` X11 window fallback (`#1`, `#2`, `#3`...) so desktop controls and windows are detected out of the box on Cinnamon, XFCE, MATE, i3, and GNOME.
- **Local-First LLM Support**: Runs out of the box against local Ollama models (`llama3.2:3b` via `http://localhost:11434/v1`) in text-only AT-SPI2/X11 table mode, as well as any OpenAI-compatible vision or text endpoint.
- **Built-in Safety Gate**: Evaluates every action (`click`, `type`) against destructive patterns and secret/password fields before execution, plus `--dry-run` simulation.
- **MCP Server Included**: Exposes `scan_ui`, `click_element`, and `type_element` via FastMCP (`freefall_linux.mcp_server`).

## System Requirements
    sudo apt update && sudo apt install -y python3-venv python3-gi gir1.2-atspi-2.0 xdotool scrot

## Quickstart
    python3 -m venv .venv
    .venv/bin/pip install -e .
    .venv/bin/freefall-linux "Click on the Google Chrome window" --model llama3.2:3b --dry-run
    .venv/bin/freefall-linux "Click on the Google Chrome window" --model llama3.2:3b

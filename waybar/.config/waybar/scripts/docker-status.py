#!/usr/bin/env python3
import html
import json
import subprocess
import sys


def emit(text, tooltip, state):
    print(json.dumps({"text": text, "tooltip": tooltip, "class": state}))


def error(message):
    print(f"waybar-docker: {message}", file=sys.stderr)
    emit(" !", f"<b>Docker error</b>\n{html.escape(message)}", "error")


try:
    result = subprocess.run(
        ["docker", "ps", "--all", "--format", "{{json .}}"],
        capture_output=True, text=True, timeout=4,
    )
except FileNotFoundError:
    error("Docker CLI not found. Install the docker package.")
    sys.exit(0)
except subprocess.TimeoutExpired:
    error("Docker did not respond within 4 seconds.")
    sys.exit(0)

if result.returncode:
    message = result.stderr.strip() or f"Docker exited with status {result.returncode}"
    lower_message = message.lower()
    if "cannot connect to the docker daemon" in lower_message or (
        "failed to connect to the docker api" in lower_message
        and "connect: no such file or directory" in lower_message
    ):
        emit("", "Docker daemon is unavailable", "inactive")
    else:
        error(message)
    sys.exit(0)

try:
    containers = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    for container in containers:
        if not isinstance(container, dict) or any(
            not isinstance(container.get(field), str)
            for field in ("Names", "State", "Status")
        ):
            raise ValueError("Expected container names, state and status from Docker")
except (json.JSONDecodeError, ValueError) as exc:
    error(f"Invalid Docker response: {exc}")
    sys.exit(0)

running = sum(container["State"] == "running" for container in containers)
paused = sum(container["State"] == "paused" for container in containers)
stopped = sum(container["State"] in ("created", "exited", "dead") for container in containers)
lines = [
    "<b>Docker</b>",
    f"Running: {running} | Stopped: {stopped} | Paused: {paused}",
]
for container in sorted(containers, key=lambda item: item["Names"]):
    lines.append(f'{html.escape(container["Names"])}: {html.escape(container["Status"])}')
emit(f" {running}", "\n".join(lines), "active")

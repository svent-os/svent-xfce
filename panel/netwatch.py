#!/usr/bin/env python3
import fcntl
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from network import classify, read_ip

INTERVAL = 3
STALL_LIMIT = 3
COOLDOWN = 30
PHYSICAL = {"ethernet", "wifi"}
DOWN_STATES = {"DOWN", "LOWERLAYERDOWN", "NOTPRESENT"}


def read_devices():
    addresses = read_ip("addr", "show")
    links = {item.get("ifname"): item for item in read_ip("-d", "link", "show")}
    return [dict(links.get(item.get("ifname"), {}), **item) for item in addresses]


def has_global_address(device):
    for item in device.get("addr_info", []):
        if item.get("scope") != "global" or item.get("family") not in {"inet", "inet6"}:
            continue
        if any(flag in {"tentative", "dadfailed", "deprecated"} for flag in item.get("flags", [])):
            continue
        return True
    return False


def stalled(devices):
    names = []
    for device in devices:
        flags = device.get("flags", [])
        if classify(device) not in PHYSICAL or device.get("operstate") in DOWN_STATES:
            continue
        if "UP" not in flags or "LOWER_UP" not in flags:
            continue
        if not has_global_address(device):
            names.append(device["ifname"])
    return names


def parse_states(output):
    states = {}
    for line in output.splitlines():
        device, _, state = line.partition(":")
        if device:
            states[device] = state.strip().lower()
    return states


def nm_states():
    try:
        result = subprocess.run(["nmcli", "-t", "-f", "DEVICE,STATE", "device"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return parse_states(result.stdout) if result.returncode == 0 else {}


def recover(name):
    try:
        subprocess.run(["nmcli", "device", "set", name, "managed", "yes"], capture_output=True, timeout=10)
        return subprocess.run(["nmcli", "device", "connect", name], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def should_recover(state):
    return not state.startswith("connecting") and "config" not in state


def lock_file():
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", str(Path.home() / ".cache"))) / "svent-xfce"
    runtime.mkdir(parents=True, exist_ok=True)
    session = re.sub(r"[^a-zA-Z0-9_-]", "_", os.environ.get("DISPLAY", "session"))
    handle = (runtime / ("netwatch-" + session + ".lock")).open("a")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return None
    return handle


def main():
    if not shutil.which("nmcli"):
        return 0
    handle = lock_file()
    if handle is None:
        return 0
    counters = {}
    attempts = {}
    while True:
        current = set(stalled(read_devices()))
        for name in list(counters):
            if name not in current:
                del counters[name]
        for name in current:
            counters[name] = counters.get(name, 0) + 1
            if counters[name] < STALL_LIMIT or time.monotonic() - attempts.get(name, -COOLDOWN) < COOLDOWN:
                continue
            counters[name] = 0
            if should_recover(nm_states().get(name, "")):
                attempts[name] = time.monotonic()
                recover(name)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    raise SystemExit(main())

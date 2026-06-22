import time
import psutil
import pygetwindow as gw
from datetime import datetime


PROCESS_HINTS = [
    "teams",
    "ms-teams",
    "modulehost",
    "meeting",
    "calling"
]


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def print_processes():
    print("\n=== Teams-ish processes ===")

    found = False

    for proc in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
        try:
            name = (proc.info.get("name") or "").lower()
            exe = (proc.info.get("exe") or "").lower()
            cmdline_list = proc.info.get("cmdline") or []
            cmdline = " ".join(cmdline_list).lower()

            combined = f"{name} {exe} {cmdline}"

            if any(hint in combined for hint in PROCESS_HINTS):
                found = True
                print(f"PID: {proc.info.get('pid')}")
                print(f"NAME: {proc.info.get('name')}")
                print(f"EXE: {proc.info.get('exe')}")
                print(f"CMD: {' '.join(cmdline_list)}")
                print("-" * 80)

        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if not found:
        print("No Teams-ish processes found.")


def print_windows():
    print("\n=== Window titles ===")

    titles = [t for t in gw.getAllTitles() if t and t.strip()]

    if not titles:
        print("No window titles found.")
        return

    for title in titles:
        marker = ""
        lower = title.lower()

        if any(hint in lower for hint in PROCESS_HINTS):
            marker = "  <-- interesting"

        print(f"{title}{marker}")


def main():
    print("Teams detection debugger")
    print("Run this while Teams is open, then again while you are actually inside a meeting/call.")
    print("Press Ctrl+C to stop.")

    while True:
        print("\n" + "=" * 100)
        print(now())
        print_processes()
        print_windows()
        time.sleep(5)


if __name__ == "__main__":
    main()
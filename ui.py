import os
import sys
import time
from rich.console import Console

console = Console()

TEXT_SPEEDS = {
    "slow": 0.06,
    "normal": 0.03,
    "fast": 0.012,
    "fastest": 0.0,
}


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def typewriter(text, speed="fast", style="white"):
    delay = TEXT_SPEEDS.get(speed, 0.012)
    if delay <= 0:
        console.print(text, style=style, highlight=False)
        return

    for char in text:
        console.print(char, end="", style=style, highlight=False)
        sys.stdout.flush()
        time.sleep(delay)
    print()


def pause(prompt="Press Enter to continue..."):
    console.input(f"\n[dim]{prompt}[/]")

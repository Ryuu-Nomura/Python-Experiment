#!/usr/bin/env python3
"""Launch the offline countdown timer in the default browser."""
from pathlib import Path
import webbrowser


def main():
    page = Path(__file__).resolve().with_suffix(".html")
    if not page.is_file():
        raise SystemExit("Extract the whole ZIP, keeping Countdown-Timer-Clock.html beside this script.")
    try:
        if webbrowser.open_new_tab(page.as_uri()):
            return
    except (OSError, webbrowser.Error):
        pass
    raise SystemExit(f"Open this file in your browser: {page}")


if __name__ == "__main__":
    main()

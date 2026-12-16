"""Entry point for the Automated ATM Transaction Simulator (GUI or CLI)."""

import argparse
import sys

from cli import run_cli
from gui import run_gui


def main() -> None:
    parser = argparse.ArgumentParser(description="Automated ATM Transaction Simulator")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--gui", action="store_true", help="Launch Tkinter GUI mode")
    mode_group.add_argument("--cli", action="store_true", help="Launch Terminal CLI mode")
    args = parser.parse_args()

    if args.gui:
        run_gui()
        return
    if args.cli:
        run_cli()
        return

    print("==============================================")
    print("  Automated ATM Transaction Simulator")
    print("==============================================")
    print("1. Launch Graphical ATM Simulator (Tkinter GUI)")
    print("2. Launch Terminal ATM Simulator (CLI)")
    choice = input("\nSelect mode (1 or 2, default 1): ").strip() or "1"

    if choice == "2":
        run_cli()
    elif choice == "1":
        run_gui()
    else:
        print("Invalid choice. Exiting.")
        sys.exit(1)


if __name__ == "__main__":
    main()

from __future__ import annotations

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="ai-voice")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("version", help="Show package version")
    args = parser.parse_args()

    if args.command == "version":
        print("ai-voice 0.1.0")
        return

    parser.print_help()

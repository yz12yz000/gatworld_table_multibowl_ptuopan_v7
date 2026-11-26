#!/usr/bin/env python3
"""Deprecated legacy deployment entry point.

This file deliberately does not import Paramiko, contain credentials, or run a
remote command. New work must use the per-agent fixed scp + ssh -tt workflow;
for table cleaning see .opencode/skills/gat-table-deployment/SKILL.md.
"""
import sys


def main() -> int:
    print(
        "deploy_and_run.py is deprecated and disabled; use the fixed deployment "
        "commands in the selected Agent skill.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

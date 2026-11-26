#!/usr/bin/env python3
"""Arm-specific bowl placement plan helper.

This helper is generated for traceability and static validation only.
It does not start any ROS2 nodes locally. It prints the frozen plan,
the exact remote command, and exits cleanly with explicit signal and
exception handling.
"""

from __future__ import annotations

import json
import signal
import sys
from pathlib import Path


STOP_REQUESTED = False


def request_safe_stop(reason: str) -> None:
    """Record a safe-stop request for the operator.

    The actual robot-side stop interface is not defined in the frozen arm
    contract, so this helper must not invent one.
    """
    print(f"[SAFE-STOP] {reason}")
    print(
        "[SAFE-STOP] No explicit robot feedback/stop interface is frozen; "
        "do not assume the arm has precisely reached the commanded target.",
        file=sys.stderr,
    )


def handle_signal(signum: int, _frame) -> None:
    global STOP_REQUESTED
    STOP_REQUESTED = True
    request_safe_stop(f"received signal {signum}")
    raise SystemExit(130)


def load_plan() -> dict:
    plan_path = Path(__file__).with_name("task_plan.json")
    with plan_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def main() -> int:
    signal.signal(signal.SIGINT, handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, handle_signal)

    try:
        plan = load_plan()
        print("[INFO] Generated arm placement plan loaded.")
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        print("[INFO] Remote command:")
        print(plan["remote_execution"]["ssh_command"])
        print(
            "[INFO] This helper does not execute the command automatically. "
            "Use explicit operator confirmation before any live run."
        )
        return 0 if not STOP_REQUESTED else 130
    except KeyboardInterrupt:
        request_safe_stop("keyboard interrupt")
        return 130
    except Exception as exc:  # pragma: no cover - defensive safety path
        request_safe_stop(f"exception: {exc}")
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

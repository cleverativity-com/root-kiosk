#!/usr/bin/env python3
"""tbw may passwordlessly run only the calibration remount from accleverate-v26 PR 875."""

from __future__ import annotations

import ctypes
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUDOERS = ROOT / "kiosk_skeleton" / "etc" / "sudoers.d" / "091-tbw-calibration"
SERVICE = ROOT / "kiosk_skeleton" / "etc" / "systemd" / "system" / "tbw-root-api.service"

# The -c program services/tbw-root-api passes to `sudo -n python3`.
CALIBRATION_SCRIPT = """
import os, sys, subprocess
boot, dest = sys.argv[1], sys.argv[2]
payload = sys.stdin.read()

def remount(mode):
    completed = subprocess.run(
        ["mount", "-o", f"remount,{mode}", boot],
        check=False,  # pragma: allowlist secret
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        sys.stderr.write(completed.stderr or completed.stdout or "mount failed")
        raise SystemExit(completed.returncode or 1)

remount("rw")
try:
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    temporary = dest + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, dest)
    os.sync()
finally:
    remount("ro")
"""

BOOT = "/boot/firmware"
DEST = "/boot/firmware/kiosk-state/config_dosatore.json"
# sudoers ends a command at a raw newline, and `#` starts a comment unless escaped.
# `[^\#]` is one byte other than `#`, which is what a newline in this script is.
NEWLINE = r"[^\#]"
_SPECIAL = set(".^$*+?()[]{}|\\#")


def _escape(text: str) -> str:
    return "".join("\\" + ch if ch in _SPECIAL else ch for ch in text)


def calibration_args() -> str:
    return " ".join(["-c", CALIBRATION_SCRIPT, BOOT, DEST])


def calibration_pattern() -> str:
    """POSIX extended regex for the arguments of the PR 875 sudo command."""

    parts = ["^"]
    for index, line in enumerate(calibration_args().split("\n")):
        if index:
            indent = len(line) - len(line.lstrip(" "))
            parts.append(NEWLINE)
            if indent == 8:
                parts.append(" {8}")
                line = line[8:]
            elif indent:
                parts.append(" " * indent)
                line = line[indent:]
        parts.append(_escape(line))
    parts.append("$")
    return "".join(parts)


def sudoers_rule() -> str:
    rules = [line for line in SUDOERS.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
    if len(rules) != 1:
        raise AssertionError(f"expected one sudoers rule, found {len(rules)}")
    return rules[0]


class TbwCalibrationSudoTests(unittest.TestCase):
    def test_service_stays_unprivileged(self) -> None:
        service = SERVICE.read_text(encoding="utf-8")
        self.assertIn("\nUser=tbw\n", service)
        self.assertIn("\nGroup=tbw\n", service)
        self.assertNotIn("User=root", service)

    def test_rule_is_only_that_python_command(self) -> None:
        rule = sudoers_rule()
        self.assertTrue(rule.startswith("tbw ALL=(root) NOPASSWD: /usr/bin/python3 ^"))
        self.assertNotIn("NOPASSWD: ALL", rule)
        self.assertNotIn("*", rule)
        prefix = "tbw ALL=(root) NOPASSWD: /usr/bin/python3 "
        self.assertTrue(rule.startswith(prefix))
        pattern = rule[len(prefix):]
        self.assertLessEqual(len(pattern), 1024)
        self.assertEqual(pattern, calibration_pattern())
        self.assertIn(DEST.replace(".", r"\."), pattern)
        self.assertIn(r"remount,\{mode\}", pattern)
        self.assertIn(r'remount\("rw"\)', pattern)
        self.assertIn(r'remount\("ro"\)', pattern)

    def test_pattern_matches_the_pr875_command_only(self) -> None:
        pattern = calibration_pattern().encode()
        libc = ctypes.CDLL(None)
        compiled = ctypes.create_string_buffer(1024)
        flags = 1 | 8  # REG_EXTENDED | REG_NOSUB
        rc = libc.regcomp(compiled, pattern, flags)
        self.assertEqual(rc, 0)
        try:
            def matches(args: str) -> bool:
                return libc.regexec(compiled, args.encode(), 0, None, 0) == 0

            exact = calibration_args()
            self.assertTrue(matches(exact))
            self.assertFalse(matches(exact.replace("\n", "#", 1)))
            self.assertFalse(
                matches(
                    exact.replace(
                        "import os, sys, subprocess",
                        'import os, sys, subprocess\nos.system("id")',
                        1,
                    )
                )
            )
            self.assertFalse(matches(exact.replace(DEST, "/etc/shadow")))
            self.assertFalse(matches(exact.replace(BOOT, "/", 1)))
            self.assertFalse(matches("-c print(1)"))
            self.assertFalse(matches(exact + " extra"))
        finally:
            libc.regfree(compiled)

    def test_visudo_accepts_the_file(self) -> None:
        visudo = shutil.which("visudo")
        if visudo is None:
            self.skipTest("visudo is not installed")
        completed = subprocess.run(
            [visudo, "-cf", str(SUDOERS)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr or completed.stdout)


if __name__ == "__main__":
    unittest.main()

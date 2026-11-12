import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


COMMAND = Path(__file__).resolve().parents[1] / "systemd/.local/bin/keep-awake"


class KeepAwakeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        directory = Path(self.temp.name)
        self.state = directory / "state"
        self.state.write_text("inactive")
        self.env = dict(os.environ, PATH=f"{directory}:{os.environ['PATH']}",
                        TEST_STATE=str(self.state))
        systemctl = directory / "systemctl"
        systemctl.write_text("""#!/bin/bash
set -eu
[[ "$1" == "--user" ]] || exit 90
shift
case "$1" in
    show)
        [[ "$*" == "show --property=ActiveState --value keep-awake.service" ]] || exit 91
        [[ "${TEST_FAIL:-}" != show ]] || { echo "Bus unavailable" >&2; exit 1; }
        cat "$TEST_STATE"
        ;;
    start|stop)
        [[ "$#" == 2 && "$2" == keep-awake.service ]] || exit 92
        [[ "${TEST_FAIL:-}" != "$1" ]] || { echo "Operation failed" >&2; exit 1; }
        if [[ "$1" == start ]]; then
            echo active > "$TEST_STATE"
        else
            echo inactive > "$TEST_STATE"
        fi
        ;;
    *) exit 93 ;;
esac
""")
        systemctl.chmod(0o755)
        self.signals = directory / "signals"
        self.env["TEST_SIGNALS"] = str(self.signals)
        pkill = directory / "pkill"
        pkill.write_text("""#!/bin/bash
echo "$*" >> "$TEST_SIGNALS"
exit "${TEST_PKILL_STATUS:-0}"
""")
        pkill.chmod(0o755)

    def run_command(self, *args):
        return subprocess.run(["bash", str(COMMAND), *args], env=self.env,
                              text=True, capture_output=True)

    def test_command_is_available(self):
        self.assertTrue(COMMAND.is_file(), "keep-awake command is missing")

    def test_changes_refresh_waybar_immediately(self):
        for action in ("on", "off", "toggle"):
            with self.subTest(action=action):
                self.signals.unlink(missing_ok=True)
                result = self.run_command(action)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.signals.read_text(),
                                 "-RTMIN+4 -x waybar\n")

    def test_status_checks_do_not_signal_waybar(self):
        for action in ("status", "--waybar"):
            with self.subTest(action=action):
                self.run_command(action)
                self.assertFalse(self.signals.exists())

    def test_missing_waybar_does_not_fail_state_change(self):
        self.env["TEST_PKILL_STATUS"] = "1"
        result = self.run_command("on")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "on")

    def test_status_tracks_service_without_changing_it(self):
        for state, expected in (("inactive", "off"), ("active", "on")):
            with self.subTest(state=state):
                self.state.write_text(state)
                result = self.run_command("status")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)
                self.assertEqual(self.state.read_text(), state)

    def test_on_and_off_are_idempotent(self):
        for action, expected in (("on", "active"), ("on", "active"),
                                 ("off", "inactive"), ("off", "inactive")):
            with self.subTest(action=action):
                result = self.run_command(action)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.state.read_text().strip(), expected)
                self.assertEqual(result.stdout.strip(), action)

    def test_toggle_works_both_directions(self):
        for expected in ("on", "off"):
            result = self.run_command("toggle")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), expected)
            self.assertEqual(self.run_command("status").stdout.strip(), expected)

    def test_waybar_json_tracks_the_same_state(self):
        for action, expected in (("on", "on"), ("off", "off")):
            self.run_command(action)
            result = self.run_command("--waybar")
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["class"], expected)
            self.assertTrue(data["text"])
            self.assertEqual(data["tooltip"], f"Keep awake {expected.upper()}")

    def test_invalid_arguments_do_not_change_state(self):
        for args in (("invalid",), ("on", "extra"), ()):
            with self.subTest(args=args):
                result = self.run_command(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Usage:", result.stderr)
                self.assertEqual(self.state.read_text(), "inactive")

    def test_service_errors_are_not_reported_as_success(self):
        for operation, action in (("show", "status"), ("start", "on"),
                                  ("stop", "off")):
            with self.subTest(operation=operation):
                self.env["TEST_FAIL"] = operation
                result = self.run_command(action)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(result.stderr)
                self.assertNotIn(result.stdout.strip(), ("on", "off"))

    def test_failed_service_is_visible_as_an_error_in_waybar(self):
        self.state.write_text("failed")
        result = self.run_command("--waybar")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(result.stderr)
        self.assertEqual(json.loads(result.stdout)["class"], "error")


if __name__ == "__main__":
    unittest.main()

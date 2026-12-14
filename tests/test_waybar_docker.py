import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "waybar/.config/waybar/scripts"


class DockerStatusTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        directory = Path(self.temp.name)
        self.rows = directory / "containers"
        self.rows.write_text("")
        self.env = dict(os.environ, PATH=f"{directory}:{os.environ['PATH']}",
                        TEST_CONTAINERS=str(self.rows))
        docker = directory / "docker"
        docker.write_text("""#!/bin/bash
[[ "$*" == 'ps --all --format {{json .}}' ]] || exit 90
if [[ -n "${TEST_ERROR:-}" ]]; then
    echo "$TEST_ERROR" >&2
    exit 1
fi
cat "$TEST_CONTAINERS"
""")
        docker.chmod(0o755)

    def status(self):
        script = SCRIPTS / "docker-status.py"
        self.assertTrue(script.is_file(), "Docker status script is missing")
        result = subprocess.run([sys.executable, str(script)], env=self.env,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout), result.stderr

    def test_running_count_and_container_details(self):
        self.rows.write_text("\n".join(json.dumps(row) for row in [
            {"Names": "web", "State": "running", "Status": "Up 2 hours (healthy)"},
            {"Names": "db", "State": "running", "Status": "Up 1 hour"},
            {"Names": "old", "State": "exited", "Status": "Exited (0) 1 day ago"},
            {"Names": "paused", "State": "paused", "Status": "Up 1 hour (Paused)"},
        ]))
        data, stderr = self.status()
        self.assertEqual(data["text"], " 2")
        self.assertEqual(data["class"], "active")
        self.assertIn("Stopped: 1", data["tooltip"])
        self.assertIn("Paused: 1", data["tooltip"])
        self.assertIn("web", data["tooltip"])
        self.assertIn("Up 2 hours (healthy)", data["tooltip"])
        self.assertNotIn("Click to", data["tooltip"])
        self.assertFalse(data["tooltip"].endswith("\n"))
        self.assertEqual(stderr, "")

    def test_reachable_daemon_with_zero_containers_stays_visible(self):
        data, _ = self.status()
        self.assertEqual(data["text"], " 0")
        self.assertIn("Running: 0", data["tooltip"])

    def test_offline_daemon_hides_island(self):
        self.env["TEST_ERROR"] = (
            "Cannot connect to the Docker daemon at unix:///var/run/docker.sock. "
            "Is the docker daemon running?"
        )
        data, _ = self.status()
        self.assertEqual(data["text"], "")
        self.assertEqual(data["class"], "inactive")

    def test_new_cli_offline_error_hides_icon(self):
        self.env["TEST_ERROR"] = (
            "failed to connect to the docker API at unix:///var/run/docker.sock; "
            "check if the path is correct and if the daemon is running: "
            "dial unix /var/run/docker.sock: connect: no such file or directory"
        )
        data, _ = self.status()
        self.assertEqual(data["text"], "")
        self.assertEqual(data["class"], "inactive")

    def test_permission_errors_are_visible_and_logged(self):
        self.env["TEST_ERROR"] = "permission denied while connecting to Docker"
        data, stderr = self.status()
        self.assertEqual(data["class"], "error")
        self.assertTrue(data["text"])
        self.assertIn("permission denied", data["tooltip"])
        self.assertIn("permission denied", stderr)

    def test_tooltip_escapes_markup_and_json(self):
        self.rows.write_text(json.dumps({
            "Names": 'web<&>"', "State": "running", "Status": "Up 1 hour",
        }))
        data, _ = self.status()
        self.assertIn("web&lt;&amp;&gt;&quot;", data["tooltip"])

    def test_malformed_response_is_not_a_zero_count(self):
        self.rows.write_text("not json\n")
        data, stderr = self.status()
        self.assertEqual(data["class"], "error")
        self.assertTrue(stderr)

    def test_missing_container_fields_are_reported(self):
        self.rows.write_text('{"Names": "web"}\n')
        data, stderr = self.status()
        self.assertEqual(data["class"], "error")
        self.assertTrue(stderr)

    def test_missing_cli_is_visible_and_logged(self):
        (Path(self.temp.name) / "docker").unlink()
        self.env["PATH"] = self.temp.name
        data, stderr = self.status()
        self.assertEqual(data["class"], "error")
        self.assertIn("not found", data["tooltip"])
        self.assertIn("not found", stderr)

    def test_unresponsive_daemon_is_visible_and_logged(self):
        (Path(self.temp.name) / "docker").write_text("#!/bin/bash\nsleep 6\n")
        data, stderr = self.status()
        self.assertEqual(data["class"], "error")
        self.assertIn("4 seconds", data["tooltip"])
        self.assertIn("4 seconds", stderr)


class DockerPopupTest(unittest.TestCase):
    def test_opening_another_popup_closes_lazydocker(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            log = directory / "dispatches"
            hyprctl = directory / "hyprctl"
            hyprctl.write_text("""#!/bin/bash
if [[ "$1" == clients ]]; then
    echo '[{"class":"lazydocker-float"}]'
else
    echo "$*" >> "$TEST_DISPATCHES"
fi
""")
            hyprctl.chmod(0o755)
            env = dict(os.environ, PATH=f"{directory}:{os.environ['PATH']}",
                       TEST_DISPATCHES=str(log))
            result = subprocess.run(
                ["bash", str(SCRIPTS / "toggle-float.sh"), "btop-float", "true"],
                env=env, text=True, capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('window="class:^(lazydocker-float)$"', log.read_text())


if __name__ == "__main__":
    unittest.main()

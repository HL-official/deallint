"""Check the start command with small stand-in programs, not the real ones."""
import io
import socket
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from subprocess import DEVNULL
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import start  # noqa: E402

SERVER = """
import http.server, sys
class Reply(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"DealLint")
    def log_message(self, *_): pass
http.server.HTTPServer(("127.0.0.1", int(sys.argv[1])), Reply).serve_forever()
"""


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def program(port, code=SERVER, expects="DealLint"):
    return start.Program("test program", port, f"http://127.0.0.1:{port}/", expects, [sys.executable, "-c", code, str(port)])


class StartTest(unittest.TestCase):
    def run_quietly(self, action, *arguments):
        with redirect_stdout(io.StringIO()) as printed:
            action(*arguments)
        return printed.getvalue()

    def test_starts_and_stops_a_program(self):
        started = program(free_port())
        self.addCleanup(started.stop)
        self.assertIn("started", self.run_quietly(started.start, DEVNULL))
        self.assertTrue(started.answers())
        started.stop()
        self.assertFalse(started.answers())

    def test_leaves_a_program_running_that_it_did_not_start(self):
        port = free_port()
        first, second = program(port), program(port)
        self.addCleanup(first.stop)
        self.run_quietly(first.start, DEVNULL)
        self.assertIn("already running", self.run_quietly(second.start, DEVNULL))
        second.stop()
        self.assertTrue(first.answers())

    def test_reports_a_port_that_another_program_uses(self):
        port = free_port()
        other = program(port)
        self.addCleanup(other.stop)
        self.run_quietly(other.start, DEVNULL)
        with self.assertRaisesRegex(start.Problem, f"port {port}"):
            program(port, expects="something else").start(DEVNULL)

    def test_reports_a_program_that_does_not_start(self):
        with self.assertRaisesRegex(start.Problem, "did not start"):
            program(free_port(), code="raise SystemExit(1)").start(DEVNULL)

    def test_says_what_is_missing(self):
        with patch.object(start.shutil, "which", return_value=None), self.assertRaisesRegex(start.Problem, "ollama.com"):
            start.check_setup()


if __name__ == "__main__":
    unittest.main()

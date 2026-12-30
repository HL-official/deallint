"""Start everything DealLint needs, open Word, and stop it all again with Ctrl+C.

Programs that are already running are used as they are, and are left running at the end.
"""
import os
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from deallint.model import MODEL  # noqa: E402

LOG = ROOT / "output" / "start.log"
CERTIFICATE = Path.home() / ".office-addin-dev-certs" / "localhost.crt"


class Problem(Exception):
    """Something is missing. The message tells the user what to do."""


class Program:
    """One of the programs that DealLint needs."""

    def __init__(self, name, port, url, expects, command, folder=ROOT):
        self.name, self.port, self.url, self.expects = name, port, url, expects
        self.command, self.folder = command, folder
        self.process = None  # stays None if it was already running

    def answers(self):
        """True if this program, and not some other one, answers on its port."""
        try:
            # The sidebar's certificate is made on this computer, and nothing secret is sent.
            unverified = ssl._create_unverified_context() if self.url.startswith("https") else None
            with urllib.request.urlopen(self.url, timeout=3, context=unverified) as reply:
                return self.expects in reply.read().decode("utf-8", "replace")
        except (OSError, ValueError):
            return False

    def start(self, log, wait=60):
        if self.answers():
            print(f"  {self.name}: already running")
            return
        if _in_use(self.port):
            raise Problem(f"Another program is using port {self.port}, which the {self.name} needs. Close it and try again.")
        # In a group of its own, so that stopping it also stops the programs it starts.
        self.process = subprocess.Popen(self.command, cwd=self.folder, stdout=log, stderr=log, start_new_session=True)
        end = time.monotonic() + wait
        while not self.answers():
            if self.process.poll() is not None or time.monotonic() > end:
                raise Problem(f"The {self.name} did not start. The reason should be at the end of {LOG}")
            time.sleep(0.3)
        print(f"  {self.name}: started")

    def stop(self):
        if self.process is None:
            return
        for request in (signal.SIGTERM, signal.SIGKILL):  # ask first, then insist
            try:
                os.killpg(self.process.pid, request)
                self.process.wait(timeout=5)
                return
            except ProcessLookupError:
                return
            except subprocess.TimeoutExpired:
                continue


def _in_use(port):
    for host in ("127.0.0.1", "::1"):
        try:
            socket.create_connection((host, port), timeout=1).close()
            return True
        except OSError:
            continue
    return False


def programs():
    return [
        Program("Ollama", 11434, "http://127.0.0.1:11434/api/tags", '"models"', ["ollama", "serve"]),
        Program("checking service", 8000, "http://127.0.0.1:8000/openapi.json", '"DealLint"',
                [sys.executable, "-m", "deallint.service"]),
        Program("sidebar", 3000, "https://localhost:3000/", "DealLint", ["npm", "run", "dev"], ROOT / "addin"),
    ]


def check_setup():
    """Raise a Problem if a step of the setup was skipped."""
    if not shutil.which("ollama"):
        raise Problem("Ollama isn't installed. Get it from https://ollama.com")
    if not shutil.which("npm"):
        raise Problem("Node.js isn't installed. Get it from https://nodejs.org")
    if not (ROOT / "addin" / "node_modules").is_dir():
        raise Problem("The sidebar isn't set up. Run: cd addin && npm install")
    if not CERTIFICATE.exists():
        raise Problem("The sidebar has no certificate. Run: cd addin && npm run certificate")


def check_model(ollama):
    with urllib.request.urlopen(ollama.url, timeout=5) as reply:
        if f'"{MODEL}"' not in reply.read().decode():
            raise Problem(f"The model isn't downloaded. With Ollama running, run: ollama pull {MODEL}")


def open_word():
    if subprocess.run(["open", "-a", "Microsoft Word"], capture_output=True).returncode:
        print("\nWord could not be opened. Please open it yourself.")


def _stop_requested(*_):
    raise KeyboardInterrupt


def main():
    # Closing the terminal window also stops DealLint.
    signal.signal(signal.SIGHUP, _stop_requested)
    signal.signal(signal.SIGTERM, _stop_requested)
    needed = programs()
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("w") as log:
        try:
            print("Starting DealLint ...", flush=True)
            check_setup()
            for program in needed:
                program.start(log)
                if program.name == "Ollama":
                    check_model(program)
            open_word()
            print("\nDealLint is ready. In Word, open an agreement and choose Home > Add-ins > DealLint.")
            print("Keep this window open. Press Ctrl+C to stop.", flush=True)
            while True:
                time.sleep(1)
                for program in needed:
                    if program.process and program.process.poll() is not None:
                        raise Problem(f"The {program.name} stopped. The reason should be at the end of {LOG}")
        except Problem as problem:
            print(f"\n{problem}")
            return 1
        except KeyboardInterrupt:
            print("\nStopping DealLint.")
            return 0
        finally:
            for name in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):  # finish stopping, even if asked twice
                signal.signal(name, signal.SIG_IGN)
            for program in reversed(needed):
                program.stop()


if __name__ == "__main__":
    sys.exit(main())

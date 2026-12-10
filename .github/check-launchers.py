import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
from pathlib import Path


repo = Path(__file__).resolve().parent
if len(sys.argv) > 1:
    repo = Path(sys.argv[1]).resolve()

windows = os.name == "nt"
command = [os.environ["COMSPEC"], "/d", "/c", str(repo / "run.bat")] if windows else [str(repo / "run.command")]


def check_launch(folder, port_taken, browser_probe=None):
    test_env = {**os.environ, "PYTHONUTF8": "1", "SAVINGS_DATABASE": str(folder / "check.sqlite3")}
    if browser_probe is not None:
        browser_file = folder / "browser-url.txt"
        browser_file.unlink(missing_ok=True)
        test_env.update(BROWSER=str(browser_probe), SAVINGS_BROWSER_PROBE=str(browser_file))
    output_path = folder / "check.log"
    with output_path.open("w", encoding="utf-8") as output:
        process = subprocess.Popen(
            command, cwd=folder, env=test_env,
            stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            start_new_session=not windows,
        )
        try:
            url = None
            deadline = time.monotonic() + 100
            while time.monotonic() < deadline and process.poll() is None:
                output.flush()
                log = output_path.read_text(encoding="utf-8", errors="replace")
                found = re.search(r"http://127\.0\.0\.1:(\d+)/", log)
                if found:
                    url = found.group(0)
                    assert (int(found.group(1)) != 5000) == port_taken, log
                    break
                time.sleep(0.1)
            assert url is not None, output_path.read_text(encoding="utf-8", errors="replace")
            with urllib.request.urlopen(url, timeout=5) as response:
                html = response.read().decode("utf-8")
                assert response.status == 200 and html.count('class="card goal-card"') == 3
                assert "Финансовая подушка" in html and "savings-chart" in html
            if browser_probe is not None:
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline and not browser_file.exists():
                    time.sleep(0.05)
                assert browser_file.read_text().strip() == url
            print(f"::notice::{Path(command[-1]).name}: port 5000 {'occupied' if port_taken else 'free'}, HTTP 200 on {url}", flush=True)
        finally:
            if windows:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], check=False, capture_output=True)
            else:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            process.wait(timeout=10)


sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
try:
    with tempfile.TemporaryDirectory() as root:
        folder = Path(root)
        browser_probe = Path("/workspace/work/savings-browser-probe") if sys.platform.startswith("linux") else None
        with socket.socket() as blocker:
            try:
                blocker.bind(("0.0.0.0", 5000))
            except OSError:
                check_launch(folder, port_taken=True, browser_probe=browser_probe)
            else:
                blocker.listen()
                check_launch(folder, port_taken=True, browser_probe=browser_probe)
        check_launch(folder, port_taken=False, browser_probe=browser_probe)
except BaseException:
    message = traceback.format_exc().replace("%", "%25").replace("\n", "%0A").replace("\r", "%0D")
    print("::error::" + message, flush=True)
    raise

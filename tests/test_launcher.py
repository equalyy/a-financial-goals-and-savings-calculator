import contextlib
import io
import socket
import unittest
from unittest.mock import patch

import run


class LauncherTests(unittest.TestCase):
    def test_available_preferred_port_is_used(self):
        app = object()
        with run.start_server(app, 0) as temporary:
            port = temporary.port
        with run.start_server(app, port) as server:
            self.assertEqual(server.server_address, (run.LOCAL_HOST, port))

    def test_occupied_port_is_replaced_and_browser_opens_actual_address(self):
        with socket.socket() as occupied:
            occupied.bind(("0.0.0.0", 0))
            occupied.listen()
            preferred = occupied.getsockname()[1]
            output = io.StringIO()
            with (
                contextlib.redirect_stdout(output),
                patch.object(run.sys, "argv", ["run.py", "--port", str(preferred), "--open-browser"]),
                patch.object(run, "create_app"),
                patch.object(run.LocalServer, "serve_forever"),
                patch.object(run.threading, "Thread") as browser_thread,
            ):
                run.main()

            args = browser_thread.call_args.kwargs
            self.assertIs(args["target"], run.webbrowser.open)
            url, = args["args"]
            self.assertRegex(url, r"^http://127\.0\.0\.1:[1-9][0-9]*/$")
            self.assertNotEqual(url, f"http://127.0.0.1:{preferred}/")
            self.assertIn(url, output.getvalue())
            browser_thread.return_value.start.assert_called_once_with()

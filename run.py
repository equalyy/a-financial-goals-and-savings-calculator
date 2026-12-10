"""Start the local server from either launcher or a terminal."""

import argparse
import errno
import socket
import sys
import threading
import webbrowser

from werkzeug.serving import ThreadedWSGIServer

from savings import create_app


LOCAL_HOST = "127.0.0.1"
PORT_UNAVAILABLE = {errno.EADDRINUSE}
if sys.platform == "win32":
    # Windows can also report access denied for an exclusive or reserved port.
    PORT_UNAVAILABLE.update({errno.EACCES, errno.WSAEACCES, errno.WSAEADDRINUSE})


class PortUnavailable(Exception):
    """The preferred port could not be bound."""


class LocalServer(ThreadedWSGIServer):
    # Windows and macOS can allow overlapping wildcard and loopback binds.
    allow_reuse_address = sys.platform not in {"win32", "darwin"}

    def server_bind(self):
        try:
            if sys.platform == "win32":
                # Windows can allow loopback to overlap a nonexclusive wildcard bind.
                if self.port:
                    with socket.socket() as probe:
                        probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                        probe.bind(("0.0.0.0", self.port))
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            super().server_bind()
        except OSError as error:
            codes = (error.errno, getattr(error, "winerror", None))
            if PORT_UNAVAILABLE.intersection(codes):
                raise PortUnavailable(str(error)) from error
            raise


def start_server(app, port):
    try:
        return LocalServer(LOCAL_HOST, port, app)
    except PortUnavailable:
        if port == 0:
            raise
        print(f"Порт {port} занят или недоступен. Выбираю свободный порт.", flush=True)
        return LocalServer(LOCAL_HOST, 0, app)


def main():
    parser = argparse.ArgumentParser(description="Калькулятор финансовых целей и накоплений")
    parser.add_argument("--port", type=int, default=5000, help="Предпочтительный локальный порт (по умолчанию 5000)")
    parser.add_argument("--open-browser", action="store_true", help="Открыть калькулятор в браузере")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("--port должен быть числом от 0 до 65535")
    with start_server(create_app(), args.port) as server:
        url = f"http://{LOCAL_HOST}:{server.port}/"
        print(f"Калькулятор доступен по адресу {url}", flush=True)
        if args.open_browser:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

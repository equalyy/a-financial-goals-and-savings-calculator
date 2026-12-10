"""Run locally on Windows or from a terminal."""

import argparse
import threading
import webbrowser

from werkzeug.serving import make_server

from savings import create_app


def main():
    parser = argparse.ArgumentParser(description="Калькулятор финансовых целей и накоплений")
    parser.add_argument("--port", type=int, default=5000, help="Локальный порт (по умолчанию 5000)")
    parser.add_argument("--open-browser", action="store_true", help="Открыть калькулятор в браузере")
    args = parser.parse_args()
    host = "127.0.0.1"
    with make_server(host, args.port, create_app(), threaded=True) as server:
        url = f"http://{host}:{server.port}/"
        print(f"Калькулятор доступен по адресу {url}", flush=True)
        if args.open_browser:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

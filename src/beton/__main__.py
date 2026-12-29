"""Start the app and open it in the browser."""

import socket
import webbrowser
from importlib.metadata import version
from threading import Timer

import uvicorn

from beton.app import app
from beton.preferences import data_dir

# Only reachable from this computer, because the app has no login.
HOST = "127.0.0.1"
PORT = 4747


def main() -> None:
    url = f"http://{HOST}:{PORT}"
    if is_running():
        print(f"Beton is already running at {url}, so this only opens it.")
        print("Did you just update? Stop the running one with Ctrl+C first, then start again.")
        webbrowser.open(url)
        return
    print(f"Beton {version('beton')} is running at {url} (press Ctrl+C to stop)")
    print(f"Your journal is in {data_dir()}")
    Timer(1, webbrowser.open, [url]).start()
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")


def is_running() -> bool:
    with socket.socket() as connection:
        connection.settimeout(0.5)
        return connection.connect_ex((HOST, PORT)) == 0


if __name__ == "__main__":
    main()

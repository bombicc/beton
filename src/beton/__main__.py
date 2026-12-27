"""Start the app and open it in the browser."""

import webbrowser
from threading import Timer

import uvicorn

from beton.app import app

# Only reachable from this computer, because the app has no login.
HOST = "127.0.0.1"
PORT = 4747


def main() -> None:
    url = f"http://{HOST}:{PORT}"
    print(f"Beton is running at {url} (press Ctrl+C to stop)")
    Timer(1, webbrowser.open, [url]).start()
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")


if __name__ == "__main__":
    main()

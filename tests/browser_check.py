"""Run after npm run build with Chrome installed."""
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import uvicorn

with tempfile.TemporaryDirectory() as folder:
    os.environ["SURVEY_DB"] = str(Path(folder)/"demo.sqlite3")
    server = uvicorn.Server(uvicorn.Config("src.api:app",host="127.0.0.1",port=8764))
    thread = threading.Thread(target=server.run,daemon=True)
    thread.start()
    while not server.started and thread.is_alive():
        time.sleep(.1)
    assert server.started
    try:
        subprocess.run(["node","web/check.mjs"],check=True)
    finally:
        server.should_exit = True
        thread.join()

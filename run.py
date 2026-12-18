"""Локальный запуск. Службы доступны только на этом компьютере."""
import json
import os
import signal
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler

import localdb

ROOT, STATE = localdb.ROOT, localdb.STATE
PORT = "8512"
URL = f"http://127.0.0.1:{PORT}/"
PID = STATE / "uvicorn.pid"
SERVER = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", PORT]


def ready():
    try:
        opener = build_opener(ProxyHandler({}))
        with opener.open(URL + "health", timeout=1) as response:
            return json.load(response).get("service") == "lapki"
    except (OSError, ValueError, AttributeError):
        return False


def start():
    localdb.start()
    if not ready():
        if not (STATE / "seeded").exists():
            subprocess.run([sys.executable, "seed.py"], cwd=ROOT, check=True)
            (STATE / "seeded").touch()
        with (STATE / "server.log").open("a") as log:
            process = subprocess.Popen(SERVER, cwd=ROOT, stdout=log, stderr=log,
                                       stdin=subprocess.DEVNULL, start_new_session=True)
        for _ in range(120):
            if process.poll() is not None:
                break
            if ready():
                PID.write_text(str(process.pid))
                break
            time.sleep(.15)
        else:
            process.terminate()
        if not ready():
            raise SystemExit("Ошибка запуска. Проверьте .local/server.log и порт 8512.")
    print("Лапки запущены.", URL)
    if "--no-browser" not in sys.argv:
        subprocess.run(["open", URL], check=True)


def stop():
    if PID.exists():
        pid = int(PID.read_text())
        info = subprocess.run(["ps", "-ww", "-p", str(pid), "-o", "command="],
                              capture_output=True, text=True).stdout.strip()
        if info and info == " ".join(SERVER):
            os.kill(pid, signal.SIGTERM)
            for _ in range(60):
                if subprocess.run(["ps", "-p", str(pid)], stdout=subprocess.DEVNULL).returncode:
                    break
                time.sleep(.1)
            else:
                raise SystemExit("Сервер ещё завершает работу. Повторите остановку.")
        elif info and ready():
            raise SystemExit("Не удалось подтвердить, что процесс принадлежит проекту.")
        PID.unlink()
    if ready():
        raise SystemExit("Остановите вручную запущенный Uvicorn перед выключением базы.")
    localdb.stop()
    print("Сервер и локальная база остановлены.")


if __name__ == "__main__":
    os.chdir(ROOT)
    os.environ.pop("DATABASE_URL", None)
    if "stop" in sys.argv:
        stop()
    elif "test" in sys.argv:
        was_running = localdb.running()
        localdb.start()
        try:
            subprocess.run([sys.executable, "-m", "pytest", "-q"], check=True)
        finally:
            if not was_running:
                localdb.stop()
    else:
        start()

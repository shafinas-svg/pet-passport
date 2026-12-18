"""Управление отдельным экземпляром PostgreSQL для локального запуска на Mac."""
import os
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE = ROOT / ".local"
PG = STATE / "pgdata"
BIN = Path(os.environ.get("PG_BIN", "/Library/PostgreSQL/18/bin"))
PORT = "55482"
KEY = STATE / "db_password"


def command(tool, *args, **kwargs):
    return subprocess.run([BIN / tool, *args], cwd=ROOT, **kwargs)


def running():
    return PG.is_dir() and command("pg_ctl", "-D", PG, "status", stdout=subprocess.DEVNULL).returncode == 0


def start():
    STATE.mkdir(mode=0o700, exist_ok=True)
    if not (PG / "PG_VERSION").exists():
        KEY.write_text(secrets.token_hex(24))
        KEY.chmod(0o600)
        command("initdb", "-D", PG, "-U", "passport", "-A", "scram-sha-256",
                "--pwfile", KEY, "--locale=C", "-E", "UTF8", check=True)
        with (PG / "postgresql.conf").open("a") as f:
            f.write(f"\nlisten_addresses = '127.0.0.1'\nport = {PORT}\nunix_socket_directories = ''\n")
    if not running():
        command("pg_ctl", "-D", PG, "-l", STATE / "database.log", "-w", "start", check=True)
    env = dict(os.environ, PGPASSWORD=KEY.read_text(), PGUSER="passport", PGPORT=PORT, PGHOST="127.0.0.1")
    found = command("psql", "-d", "postgres", "-Atc", "SELECT 1 FROM pg_database WHERE datname='pets'",
                    env=env, capture_output=True, check=True, text=True)
    if not found.stdout.strip():
        command("createdb", "pets", env=env, check=True)


def stop():
    if running():
        command("pg_ctl", "-D", PG, "-m", "fast", "-w", "stop", check=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["stop"]:
        stop()
    else:
        start()

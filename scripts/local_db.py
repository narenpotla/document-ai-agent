"""Manage a private Windows development cluster using installed PostgreSQL 16 tools."""

import argparse
import os
from pathlib import Path
import secrets
import subprocess

import psycopg
from dotenv import dotenv_values
from psycopg import sql


ROOT = Path.home() / ".document-ai" / "postgres16"
DATA = ROOT / "data"
ENV = Path(__file__).resolve().parents[1] / ".env"
BIN = Path(os.environ["ProgramFiles"]) / "PostgreSQL" / "16" / "bin"
PORT = 5433


def control(action):
    args = [BIN / "pg_ctl.exe", "-D", DATA, action]
    if action == "start":
        args.extend(["-l", ROOT / "server.log"])
    subprocess.run(args, check=True)


def setup():
    if any(key.startswith("DB_") or key == "DATABASE_URL" for key in dotenv_values(ENV)):
        raise SystemExit("Database settings already exist in .env. Nothing changed.")
    ROOT.mkdir(parents=True, exist_ok=False)
    admin = secrets.token_urlsafe(32)
    admin_file = ROOT / "admin-password.txt"
    admin_file.write_text(admin + "\n", encoding="ascii")
    subprocess.run([
        BIN / "initdb.exe", "-D", DATA, "-U", "postgres",
        "--auth=scram-sha-256", "--pwfile", admin_file, "--encoding=UTF8",
    ], check=True)
    with (DATA / "postgresql.conf").open("a", encoding="utf-8") as config:
        config.write(f"\nlisten_addresses = '127.0.0.1'\nport = {PORT}\n")
    control("start")

    password = secrets.token_urlsafe(32)
    with psycopg.connect(host="127.0.0.1", port=PORT, user="postgres",
                         password=admin, dbname="postgres", autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE ROLE hospital_app LOGIN PASSWORD {}").format(
            sql.Literal(password)
        ))
        conn.execute("CREATE DATABASE hospital_db OWNER hospital_app")
    with ENV.open("a", encoding="utf-8") as env:
        env.write(f"\nDB_HOST=127.0.0.1\nDB_PORT={PORT}\nDB_NAME=hospital_db\n"
                  f"DB_USER=hospital_app\nDB_PASSWORD={password}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["setup", "start", "status", "stop"])
    action = parser.parse_args().action
    if action == "setup":
        setup()
    else:
        control(action)

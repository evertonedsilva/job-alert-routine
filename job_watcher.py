#!/usr/bin/env python3
"""Job Watcher: busca vagas por palavras-chave e avisa por e-mail quando surgir alguma nova.

Uso:
    python job_watcher.py

Variáveis de ambiente:
    EMAIL_USER, EMAIL_PASSWORD   -> conta que envia o e-mail (no Gmail, use uma "senha de app")
    EMAIL_TO                     -> (opcional) destinatário; por padrão, o próprio EMAIL_USER
    EMAIL_SMTP_HOST, EMAIL_SMTP_PORT -> (opcionais) padrão: smtp.gmail.com e 587
    ADZUNA_APP_ID, ADZUNA_APP_KEY -> (opcionais) habilitam a fonte Adzuna (vagas no Brasil)
"""
import json
import logging
import os
import smtplib
import sqlite3
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path

import requests

BASE_DIR = Path(__file__).parent
CONFIG_FILE = BASE_DIR / "config.json"
DB_FILE = BASE_DIR / "jobs.db"
TIMEOUT = 15

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("job_watcher")


@dataclass(frozen=True)
class Job:
    uid: str
    title: str
    company: str
    location: str
    url: str
    source: str


# ----------------------------------------------------------------- Fontes ---
def fetch_remotive(keyword: str, cfg: dict) -> list[Job]:
    """Vagas remotas (API pública, sem chave)."""
    r = requests.get("https://remotive.com/api/remote-jobs",
                     params={"search": keyword}, timeout=TIMEOUT)
    r.raise_for_status()
    return [
        Job(f"remotive:{j['id']}", j["title"], j["company_name"],
            j.get("candidate_required_location", "Remoto"), j["url"], "Remotive")
        for j in r.json().get("jobs", [])
    ]


def fetch_adzuna(keyword: str, cfg: dict) -> list[Job]:
    """Vagas no Brasil (API gratuita, exige chave em developer.adzuna.com)."""
    app_id, app_key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        log.warning("Adzuna ignorada: defina ADZUNA_APP_ID e ADZUNA_APP_KEY.")
        return []
    r = requests.get(
        "https://api.adzuna.com/v1/api/jobs/br/search/1",
        params={"app_id": app_id, "app_key": app_key, "what": keyword,
                "where": cfg.get("location", ""), "sort_by": "date",
                "results_per_page": 30},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    return [
        Job(f"adzuna:{j['id']}", j["title"], j.get("company", {}).get("display_name", "—"),
            j.get("location", {}).get("display_name", "—"), j["redirect_url"], "Adzuna")
        for j in r.json().get("results", [])
    ]


SOURCES = {"remotive": fetch_remotive, "adzuna": fetch_adzuna}


# ---------------------------------------------------------- Persistência ---
def open_db() -> sqlite3.Connection:
    db = sqlite3.connect(DB_FILE)
    db.execute("CREATE TABLE IF NOT EXISTS seen (uid TEXT PRIMARY KEY, "
               "first_seen TEXT DEFAULT CURRENT_TIMESTAMP)")
    return db


# ------------------------------------------------------------ Notificação ---
def notify(jobs: list[Job]) -> None:
    """Envia um único e-mail com todas as vagas novas."""
    body = "\n".join(
        f"• {j.title}\n  {j.company} — {j.location}\n  {j.url}  ({j.source})\n" for j in jobs
    )
    user, password = os.getenv("EMAIL_USER"), os.getenv("EMAIL_PASSWORD")
    if not (user and password):
        log.info("E-mail não configurado. Vagas novas:\n%s", body)  # fallback: apenas log
        return

    msg = EmailMessage()
    msg["Subject"] = f"Job Watcher: {len(jobs)} vaga(s) nova(s)"
    msg["From"] = user
    msg["To"] = os.getenv("EMAIL_TO", user)
    msg.set_content(body)

    host = os.getenv("EMAIL_SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("EMAIL_SMTP_PORT", "587"))
    with smtplib.SMTP(host, port, timeout=TIMEOUT) as smtp:
        smtp.starttls()
        smtp.login(user, password)
        smtp.send_message(msg)


# ------------------------------------------------------------------- Main ---
def main() -> None:
    cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    db = open_db()
    first_run = db.execute("SELECT COUNT(*) FROM seen").fetchone()[0] == 0

    found: dict[str, Job] = {}
    for keyword in cfg["keywords"]:
        for name, fetch in SOURCES.items():
            try:
                for job in fetch(keyword, cfg):
                    found.setdefault(job.uid, job)
            except Exception as exc:  # uma fonte fora do ar não derruba o resto
                log.error("Falha em %s (%s): %s", name, keyword, exc)

    seen = {row[0] for row in db.execute("SELECT uid FROM seen")}
    new_jobs = [j for uid, j in found.items() if uid not in seen]
    log.info("%d vagas encontradas, %d novas.", len(found), len(new_jobs))

    if first_run and not cfg.get("notify_on_first_run", False):
        log.info("Primeira execução: histórico salvo sem notificar.")
    elif new_jobs:
        try:
            notify(new_jobs)
        except Exception as exc:
            # Não marca como vistas: tenta de novo na próxima execução.
            log.error("Falha ao enviar e-mail: %s", exc)
            db.close()
            return

    db.executemany("INSERT OR IGNORE INTO seen (uid) VALUES (?)", [(j.uid,) for j in new_jobs])
    db.commit()
    db.close()


if __name__ == "__main__":
    main()

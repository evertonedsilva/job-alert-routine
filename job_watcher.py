#!/usr/bin/env python3
"""Job Watcher: busca vagas por palavras-chave e avisa quando surgir alguma nova.

Uso:
    python job_watcher.py

Variáveis de ambiente (opcionais):
    TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN,
    TWILIO_WHATSAPP_FROM, WHATSAPP_TO      -> notificações via WhatsApp (Twilio)
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID   -> notificações via Telegram
    ADZUNA_APP_ID, ADZUNA_APP_KEY          -> habilita a fonte Adzuna (vagas no Brasil)
"""
import json
import logging
import os
import sqlite3
from dataclasses import dataclass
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
def send_whatsapp(text: str) -> bool:
    """Envia via Twilio. Retorna False se as variáveis não estiverem definidas."""
    sid, token = os.getenv("TWILIO_ACCOUNT_SID"), os.getenv("TWILIO_AUTH_TOKEN")
    sender, to = os.getenv("TWILIO_WHATSAPP_FROM"), os.getenv("WHATSAPP_TO")
    if not (sid and token and sender and to):
        return False
    r = requests.post(
        f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
        auth=(sid, token),
        data={"From": f"whatsapp:{sender}", "To": f"whatsapp:{to}", "Body": text},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    return True


def send_telegram(text: str) -> bool:
    token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat_id):
        return False
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                      json={"chat_id": chat_id, "text": text}, timeout=TIMEOUT)
    r.raise_for_status()
    return True


def notify(job: Job) -> None:
    text = f"🆕 {job.title}\n🏢 {job.company}\n📍 {job.location}\n🔗 {job.url}\n({job.source})"
    # Usa o primeiro canal configurado; sem nenhum, apenas mostra no terminal.
    if send_whatsapp(text) or send_telegram(text):
        return
    log.info("Nova vaga:\n%s", text)


# ------------------------------------------------------------------- Main ---
def main() -> None:
    cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    db = open_db()
    first_run = db.execute("SELECT COUNT(*) FROM seen").fetchone()[0] == 0
    max_per_run = cfg.get("max_notifications_per_run", 10)

    found: dict[str, Job] = {}
    for keyword in cfg["keywords"]:
        for name in cfg.get("sources", list(SOURCES)):
            try:
                for job in SOURCES[name](keyword, cfg):
                    found.setdefault(job.uid, job)
            except Exception as exc:  # uma fonte fora do ar não derruba o resto
                log.error("Falha em %s (%s): %s", name, keyword, exc)

    seen = {row[0] for row in db.execute("SELECT uid FROM seen")}
    new_jobs = [j for uid, j in found.items() if uid not in seen]
    log.info("%d vagas encontradas, %d novas.", len(found), len(new_jobs))

    silent = first_run and not cfg.get("notify_on_first_run", False)
    if silent:
        log.info("Primeira execução: histórico salvo sem notificar.")

    for i, job in enumerate(new_jobs):
        if not silent and i < max_per_run:
            try:
                notify(job)
            except Exception as exc:
                log.error("Falha ao notificar %s: %s", job.uid, exc)
                continue  # não marca como vista; tenta de novo na próxima rodada
        db.execute("INSERT OR IGNORE INTO seen (uid) VALUES (?)", (job.uid,))
    db.commit()
    db.close()


if __name__ == "__main__":
    main()

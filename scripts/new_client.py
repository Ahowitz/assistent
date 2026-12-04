"""Create a new client folder from the example client.

  python -m scripts.new_client bager-hansen "Bager Hansen" https://www.bagerhansen.dk
"""
from __future__ import annotations

import re
import shutil
import sys

import yaml

from app.config import CLIENT_ID_RE, CLIENTS_DIR

TEMPLATE = CLIENTS_DIR / "lindegaarden"


def main(client_id: str, name: str, domain: str) -> None:
    if not CLIENT_ID_RE.match(client_id):
        sys.exit("Client id: små bogstaver, tal og bindestreg, fx 'bager-hansen'")
    dest = CLIENTS_DIR / client_id
    if dest.exists():
        sys.exit(f"{dest} findes allerede")
    dest.mkdir(parents=True)

    cfg = yaml.safe_load((TEMPLATE / "config.yaml").read_text(encoding="utf-8"))
    cfg.update({
        "name": name,
        "assistant_name": f"{name}s assistent",
        "allowed_origins": ["http://localhost:8000", domain.rstrip("/")],
        "handover_email": "",
        "booking_url": "",
        "greeting": f"Hej! Jeg er {name}s digitale assistent. Hvad kan jeg hjælpe med?\n\nJeg kan altid stille dig videre til en medarbejder.",
        "starters": [],
        # Keep only the generic rules; add industry-specific ones by hand.
        "rules": [r for r in cfg.get("rules", []) if r["name"] in ("cpr",)],
    })
    (dest / "config.yaml").write_text(
        "# Udfyld handover_email, booking_url, starters og evt. flere regler.\n"
        + yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (dest / "knowledge.yaml").write_text(
        "# Tilføj virksomhedens viden her. Kør evt. scripts.import_website først for et udkast.\n"
        "- id: kontakt\n  title: Kontakt\n  keywords: kontakt telefon mail\n  text: UDFYLD\n", encoding="utf-8")
    (dest / "test_questions.csv").write_text("question,expect\nHvordan kontakter jeg jer?,kontakt\nHar I en hund?,handover\n", encoding="utf-8")
    print(f"Oprettet: {dest}\nNæste skridt: udfyld config.yaml og knowledge.yaml, og kør scripts.run_tests {client_id}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit('Brug: python -m scripts.new_client <id> "<Navn>" <https://domæne>')
    main(*sys.argv[1:])

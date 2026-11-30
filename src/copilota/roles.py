"""Ruoli e accesso: chi sta usando l'app e cosa può decidere.

I ruoli e i livelli che ognuno può decidere sono in config/regole.yaml → ruoli (fonte unica).
Gli utenti stanno in data/utenti.yaml (fuori da git), per esempio:

    - {nome: Mario Rossi, ruolo: specialist}

Senza quel file chi entra scrive il proprio nome e sceglie il ruolo: va bene in locale, non in
hosting. In hosting l'identità arriva da Google Workspace SSO e il ruolo solo da utenti.yaml.
"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, unquote

import yaml

from copilota.config import CONFIG_DIR

COOKIE = "copilota_utente"
# Nel registro chi decide è scritto per nome del ruolo (Specialist, Senior). Vuoto = livello
# «puoi farlo»: nessuna approvazione, lo specialist la fa e basta. «Advertiser» è il valore
# delle voci scritte prima del 30/11/2026 (l'advertiser era un ruolo a parte): vale come vuoto.
LEVEL_OF_DECIDER = {"specialist": "decide_specialist", "senior": "serve_senior",
                    "": "puoi_farlo", "advertiser": "puoi_farlo"}


def needs_approval(decides: str) -> bool:
    """La voce del registro aspetta l'ok di qualcuno prima di essere applicata?"""
    return LEVEL_OF_DECIDER.get((decides or "").strip().lower()) != "puoi_farlo"


@lru_cache(maxsize=1)
def roles() -> dict:
    regole = yaml.safe_load((CONFIG_DIR / "regole.yaml").read_text(encoding="utf-8"))
    return regole["ruoli"]


@dataclass
class User:
    name: str
    role: str

    @property
    def role_label(self) -> str:
        return roles()[self.role]["nome"]

    def can_decide(self, level_or_decider: str) -> bool:
        """`level_or_decider`: un livello di regole.yaml o il nome di chi decide nel registro."""
        key = (level_or_decider or "").strip()
        level = LEVEL_OF_DECIDER.get(key.lower(), key)
        return level in roles()[self.role]["decide"]


def users(data_root: Path) -> list[User] | None:
    """Utenti ammessi da data/utenti.yaml, o None se il file non c'è (accesso libero, locale)."""
    f = data_root / "utenti.yaml"
    if not f.exists():
        return None
    rows = yaml.safe_load(f.read_text(encoding="utf-8")) or []
    return [User(str(r["nome"]).strip(), str(r["ruolo"]).strip()) for r in rows
            if str(r.get("ruolo", "")).strip() in roles()]


def encode(user: User) -> str:
    return quote(f"{user.name}|{user.role}")


def decode(value: str | None, data_root: Path) -> User | None:
    """Utente dal cookie; con utenti.yaml vale solo se nome e ruolo sono nel file."""
    if not value or "|" not in unquote(value):
        return None
    name, role = unquote(value).rsplit("|", 1)
    if role not in roles() or not name.strip():
        return None
    allowed = users(data_root)
    if allowed is not None and not any(u.name == name and u.role == role for u in allowed):
        return None
    return User(name, role)

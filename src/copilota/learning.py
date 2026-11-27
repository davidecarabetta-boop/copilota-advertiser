"""Apprendimento bloccato: quando proteggere un oggetto in apprendimento non serve più.

Un oggetto in apprendimento resta tra i «Non toccare» (regole.yaml → guardrail). Ma se ci resta
troppo, proteggerlo lo lascia fermo:

- Meta: un ad set che non arriva a circa 50 risultati nella settimana dopo l'ultima modifica
  significativa va in «Apprendimento limitato» e non ne esce da solo. Diventa un'attività per lo
  specialist, con le soluzioni indicate da Meta.
- Google: lo stato «Apprendimento» dura al massimo 7 giorni. Se il dato dice di più, il dato non
  torna: ticket al team analytics.

Soglie in soglie.yaml → apprendimento; regola apprendimento_bloccato in regole.yaml.
"""

from datetime import date

from copilota.data import Row
from copilota.rules import proposals
from copilota.tasks import Task, Waiting, _rule


def days_in_learning(s: Row, today: date) -> int | None:
    since = s.get("learning_since")
    return (today - since).days if since else None


def is_stuck(s: Row, platform: str, th: dict, today: date) -> bool:
    """In apprendimento da troppo, o in apprendimento limitato (solo Meta)."""
    if not s["learning"]:
        return False
    cfg = th.get("apprendimento") or {}
    if platform == "meta" and (s.get("learning_status") or "") == "limitato":
        return True
    days = days_in_learning(s, today)
    limit = cfg.get("meta_max_giorni", 14) if platform == "meta" else cfg.get(
        "google_max_giorni", 7)
    return days is not None and days > limit


def tasks(account: Row, stuck: list[Row], th: dict, today: date,
          waiting: list[Waiting]) -> list[Task]:
    rule = proposals()["apprendimento_bloccato"]
    weekly = (th.get("apprendimento") or {}).get("meta_risultati_settimana", 50)
    out: list[Task] = []
    for s in stuck:
        days = days_in_learning(s, today)
        since = f"dal {s['learning_since']:%d/%m} ({days} giorni)" if days is not None else ""
        limited = (s.get("learning_status") or "") == "limitato"
        name = s["object_name"]
        values = {"in_apprendimento": True, "bloccato": True, "in_test": bool(s["in_test"])}
        if account["platform"] == "google":
            ticket = (f"Oggetto: [Copilota] Stato di apprendimento da verificare - Google · "
                      f"{account['name']} ({account['account_id']})\n\n"
                      f"La campagna «{name}» risulta in apprendimento {since}. Per Google lo "
                      "stato «Apprendimento» dura al massimo 7 giorni: il dato che leggiamo "
                      "non torna. Potete verificare lo stato della strategia di offerta e come "
                      "viene estratto? Grazie!")
            task = Task(
                title=f"«{name}» risulta in apprendimento {since}: fai verificare il dato",
                module="Segnali", level="puoi_farlo", priority=2,
                cosa=f"Il dato dice che «{name}» è in apprendimento {since}. Su Google "
                     "l'apprendimento dura al massimo 7 giorni.",
                perche="Finché il dato dice «in apprendimento», il Copilota non propone niente "
                       "su questa campagna: se il dato è sbagliato, la campagna resta senza "
                       "guida.",
                come=["Copia il testo del ticket e mandalo al team analytics",
                      "Intanto controlla in Google Ads la colonna Stato della strategia"],
                non_fare="Non cambiare strategia o struttura per «farla uscire»: prima va "
                         "capito il dato.",
                button="Copia il ticket", ticket=ticket)
        else:
            what = ("è in «Apprendimento limitato»" if limited else f"è in apprendimento {since}")
            task = Task(
                title=f"«{name}» {what}: decidi come sbloccarlo",
                module="Vincoli", level=rule.get("livello", "decide_specialist"), priority=2,
                cosa=f"L'ad set «{name}» {what}. {s.get('note') or ''} Per uscire servono circa "
                     f"{weekly} risultati nella settimana dopo l'ultima modifica significativa.",
                perche=rule["perche"], come=rule["procedura"],
                non_fare="Non fare piccole modifiche una dopo l'altra: ogni modifica "
                         "significativa fa ripartire l'apprendimento da zero.",
                button="Mostralo allo specialist")
        out += _rule("apprendimento_bloccato", values, task, waiting)
    return out

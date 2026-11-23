"""Hook PreToolUse della modalità lettura: blocca gli strumenti di scrittura degli MCP pubblicitari.

Resta attivo sempre, anche dopo la fase 08: lettura e scrittura non stanno mai nella stessa
sessione. Le scritture passano solo dalla modalità applicazione (`/applica <entry_id>`, con
impostazioni e hook propri: guardrail.py e log.py).

Le liste vengono da `config/regole.yaml` → `strumenti_mcp` (fonte unica, nessuna lista qui):
- strumento riconosciuto di una piattaforma (Meta, Google): passa solo se è in `lettura`;
  uno strumento nuovo è bloccato finché non viene classificato (fail closed);
- MCP non riconosciuto (gli id dei connettori sono opachi): si blocca ogni verbo di scrittura;
- server in `server_esclusi` (strumenti interni dell'app Claude): non toccati.
Se `regole.yaml` non si legge (PyYAML mancante, file rotto) si blocca ogni strumento MCP tranne
quelli dell'app: meglio fermare le letture che lasciar passare una scrittura.

Uscita 2 = strumento bloccato (stderr va a Claude come motivo).
"""

import fnmatch
import json
import re
import sys
from pathlib import Path

REGOLE = Path(__file__).resolve().parent.parent / "config" / "regole.yaml"
APP_SERVERS = ["ccd_*"]  # usato solo se regole.yaml non si legge


class Classifier:
    def __init__(self, cfg: dict):
        self.excluded = cfg.get("server_esclusi") or []
        verbs = "|".join(map(re.escape, cfg.get("verbi_scrittura") or []))
        self.write_verb = re.compile(rf"(^|_)({verbs})(_|$)") if verbs else None
        self.platforms = []
        for name, p in cfg.items():
            if isinstance(p, dict) and "lettura" in p:
                self.platforms.append((name, _rx(p.get("riconosci") or []),
                                       _rx(p.get("lettura") or [])))

    def blocked(self, tool_name: str) -> str | None:
        """Motivo del blocco, o None se lo strumento è ammesso in modalità lettura."""
        if not tool_name.startswith("mcp__"):
            return None
        server, _, tool = tool_name[len("mcp__"):].partition("__")
        if any(fnmatch.fnmatch(server, s) for s in self.excluded):
            return None
        for name, recognise, read in self.platforms:
            if recognise.fullmatch(tool):
                if read.fullmatch(tool):
                    return None
                return (f"'{tool}' ({name}) non è classificato come lettura in "
                        "config/regole.yaml → strumenti_mcp")
        if self.write_verb and self.write_verb.search(tool):
            return f"'{tool}' ha un verbo di scrittura"
        return None


def _rx(patterns: list[str]) -> re.Pattern:
    return re.compile("|".join(f"(?:{p})" for p in patterns) or r"(?!)")


def load(path: Path = REGOLE) -> Classifier:
    import yaml  # importato qui: se manca, main() blocca invece di andare in errore

    return Classifier(yaml.safe_load(path.read_text(encoding="utf-8"))["strumenti_mcp"])


def is_blocked(tool_name: str, classifier: Classifier | None = None) -> bool:
    return (classifier or load()).blocked(tool_name) is not None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    name = payload.get("tool_name", "")
    if not name.startswith("mcp__"):
        return 0
    try:
        reason = load().blocked(name)
    except Exception as e:  # noqa: BLE001 - qualsiasi errore di lettura: fail closed
        server = name[len("mcp__"):].partition("__")[0]
        if any(fnmatch.fnmatch(server, s) for s in APP_SERVERS):
            return 0
        print(f"Bloccato: '{name}'. Non riesco a leggere config/regole.yaml ({e}), quindi "
              "nessuno strumento MCP pubblicitario è ammesso. Serve PyYAML per il Python "
              "dell'hook: python -m pip install pyyaml", file=sys.stderr)
        return 2
    if reason:
        print(f"Bloccato: {reason}. Questa è la modalità lettura: le modifiche alle piattaforme "
              "si fanno solo dalla modalità applicazione, su una voce approvata del registro.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

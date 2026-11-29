"""Hook PreToolUse: Claude non conferma mai un'esecuzione su Google Ads.

La conferma di una modifica (copilota.executor.confirm, pagine /esegui/ dell'app) spetta solo a
una persona. Questo hook blocca ogni strumento di Claude il cui input tocca quelle pagine, quel
codice o le credenziali di scrittura: shell, lettura e scrittura di file, web, browser.
Le parole vietate sono in config/regole.yaml → esecuzione.vietato_a_claude; se il file non si
legge si usa l'elenco qui sotto (fail closed, mai più largo).

Preparare l'anteprima (prova a vuoto) resta permesso: non cambia niente sull'account.
"""

import json
import sys
from pathlib import Path

REGOLE = Path(__file__).resolve().parent.parent / "config" / "regole.yaml"
DEFAULT = ["/esegui/", "executor.confirm", "confirm(", "GOOGLE_ADS_WRITE_"]
# file del progetto che Claude può leggere e modificare: il codice dell'esecutore e i suoi test
# contengono per forza queste parole. Una modifica lì passa dalla revisione umana della PR.
EXEMPT_PATHS = ("src/copilota/executor.py", "tests/test_executor.py", "hooks/blocca_conferme.py",
                "config/regole.yaml", "src/copilota/web/", "docs/", "fasi/")


def patterns() -> list[str]:
    try:
        import yaml

        cfg = yaml.safe_load(REGOLE.read_text(encoding="utf-8"))
        found = (cfg.get("esecuzione") or {}).get("vietato_a_claude") or []
        return sorted(set(found) | set(DEFAULT))  # il file può aggiungere, non togliere
    except Exception:  # noqa: BLE001 - fail closed sull'elenco di base
        return DEFAULT


def _paths(tool_input: dict) -> list[str]:
    return [str(tool_input.get(k, "")).replace("\\", "/") for k in ("file_path", "path")
            if tool_input.get(k)]


def blocked(tool_name: str, tool_input: dict) -> str | None:
    # modifiche e letture dei file del progetto che implementano l'esecutore: ammesse
    if tool_name in ("Read", "Edit", "Write", "Grep", "Glob", "NotebookEdit") and any(
            p.endswith(EXEMPT_PATHS) or any(e in p for e in EXEMPT_PATHS if e.endswith("/"))
            for p in _paths(tool_input)):
        return None
    text = json.dumps(tool_input, ensure_ascii=False)
    for p in patterns():
        if p in text:
            return p
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    hit = blocked(payload.get("tool_name", ""), payload.get("tool_input") or {})
    if hit:
        print(f"Bloccato: «{hit}» riguarda la conferma di una modifica su Google Ads. La "
              "conferma la dà solo una persona dal pulsante dell'app: Claude può preparare "
              "l'anteprima, non confermarla.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

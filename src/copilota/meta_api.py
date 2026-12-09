"""Lettura di Meta Ads con la Marketing API (solo lettura, permesso ads_read).

Serve all'estrazione (lo storico su cui girano segnali e analisi). Le modifiche su Meta restano
all'MCP ufficiale con gli hook di guardrail: qui non c'è nessuna chiamata di scrittura, il
lettore fa solo GET.

Produce le stesse tabelle degli export dell'MCP (`data.SCHEMAS`): annunci per giorno,
campagne, cronologia delle modifiche, ad set in apprendimento, creatività.

Versione: Graph/Marketing API v27.0 (la più recente al 2026-12-09).
Fonte: https://developers.facebook.com/docs/graph-api/changelog
Il token (utente di sistema) va nell'intestazione Authorization, mai nell'indirizzo, così non
finisce nei log. I campi segnati «da verificare» vanno controllati al primo giro vero.
"""

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Protocol

API_VERSION = "v27.0"
GRAPH = f"https://graph.facebook.com/{API_VERSION}"

# action_type che contano come lead nelle insights: da verificare sul primo account vero
# ("lead" dovrebbe essere il totale di modulo istantaneo e pixel)
LEAD_ACTIONS = ("lead",)


class Reader(Protocol):
    def get(self, path: str, params: dict) -> list[dict]:
        """Tutte le righe di un edge (segue la paginazione)."""


@dataclass
class Window:
    start: date
    end: date
    changes_start: date

    @classmethod
    def build(cls, today: date, days: int | None = None) -> "Window":
        end = today - timedelta(days=1)
        return cls(start=end - timedelta(days=(days or 56) - 1), end=end,
                   changes_start=today - timedelta(days=29))


def _num(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _actions(row: dict, types: tuple[str, ...]) -> float:
    return sum(_num(a.get("value")) for a in row.get("actions") or []
               if a.get("action_type") in types)


def act(account_id: str) -> str:
    return account_id if account_id.startswith("act_") else f"act_{account_id}"


# ---------- conversione nelle tabelle del Copilota ----------

def ad_daily(rows: list[dict], acc: str) -> list[dict]:
    return [{
        "date": r["date_start"], "account_id": acc,
        "campaign_id": r.get("campaign_id", ""), "adset_id": r.get("adset_id", ""),
        "ad_id": r["ad_id"], "ad_name": r.get("ad_name", ""), "concept": "",
        "spend": round(_num(r.get("spend")), 2), "impressions": int(_num(r.get("impressions"))),
        "reach": int(_num(r.get("reach"))), "frequency": round(_num(r.get("frequency")), 6),
        "clicks": int(_num(r.get("inline_link_clicks"))),
        "leads": round(_actions(r, LEAD_ACTIONS), 2),
    } for r in rows if _num(r.get("spend")) > 0 or _num(r.get("impressions")) > 0]


def campaigns(rows: list[dict], acc: str) -> list[dict]:
    return [{"account_id": acc, "campaign_id": r["id"], "campaign_name": r.get("name", ""),
             "objective": r.get("objective", ""), "status": r.get("effective_status", "")}
            for r in rows]


def _value(v) -> str:
    """Valore leggibile da extra_data: stato o budget (Meta lo dà in centesimi)."""
    if isinstance(v, dict):
        amount = v.get("old_value", v.get("new_value"))
        if v.get("type") == "payment_amount" and amount is not None:
            return f"{_num(amount) / 100:.0f}"
        return ""
    return "" if v is None else str(v)


def changes(rows: list[dict], acc: str, w: Window) -> list[dict]:
    out = []
    for r in rows:
        day = datetime.fromisoformat(r["event_time"].replace("+0000", "+00:00")).date()
        if day < w.changes_start:
            continue
        ev = r.get("translated_event_type") or r.get("event_type", "")
        low = ev.lower()
        kind = "adset" if "ad set" in low or "adset" in low else (
            "campaign" if "campaign" in low else "ad")
        change = ("budget" if "budget" in low else "status" if "status" in low
                  else "created" if "creat" in low else low)
        try:
            extra = json.loads(r.get("extra_data") or "{}")
        except (TypeError, json.JSONDecodeError):
            extra = {}
        keep = change in ("status", "budget")
        out.append({
            "date": day.isoformat(), "account_id": acc, "object_type": kind,
            "object_id": r.get("object_id", ""), "object_name": r.get("object_name", ""),
            "change": change,
            "old_value": _value(extra.get("old_value")) if keep else "",
            "new_value": _value(extra.get("new_value")) if keep else "",
            "app": r.get("application_name", "")})
    return out


# learning_stage_info.status di un ad set (da verificare): LEARNING | SUCCESS | FAIL
LEARNING_STATUS = {"LEARNING": "apprendimento", "FAIL": "limitato"}


def learning(rows: list[dict], acc: str) -> list[dict]:
    out = []
    for r in rows:
        info = r.get("learning_stage_info") or {}
        status = LEARNING_STATUS.get(info.get("status", ""))
        if not status:
            continue
        ts = info.get("last_sig_edit_ts")
        since = datetime.fromtimestamp(int(ts)).date() if ts else None
        out.append({
            "account_id": acc, "object_type": "adset", "object_id": r["id"],
            "object_name": r.get("name", ""), "campaign_id": r.get("campaign_id", ""),
            "learning": True, "in_test": False, "until": None,
            "note": "apprendimento limitato" if status == "limitato" else "in apprendimento",
            "learning_since": since, "learning_status": status})
    return out


# ---------- le letture ----------

def extract(reader: Reader, account_id: str, today: date, days: int | None = None,
            tables: list[str] | None = None) -> dict[str, list[dict]]:
    """Le tabelle del Copilota per un account Meta. `meta_ad_creatives_export` è l'export
    grezzo delle creatività, da passare a scripts/import_meta_creatives.convert (scarica le
    immagini)."""
    w = Window.build(today, days)
    a = act(account_id)

    def want(t: str) -> bool:
        return not tables or t in tables

    out: dict[str, list] = {}
    if want("meta_ad_daily"):
        rows = reader.get(f"{a}/insights", {
            "level": "ad", "time_increment": 1,
            "time_range": json.dumps({"since": str(w.start), "until": str(w.end)}),
            "fields": "campaign_id,adset_id,ad_id,ad_name,spend,impressions,reach,frequency,"
                      "inline_link_clicks,actions",
            "filtering": json.dumps([{"field": "ad.impressions", "operator": "GREATER_THAN",
                                      "value": 0}]),
            "limit": 500})
        out["meta_ad_daily"] = ad_daily(rows, a)
    if want("meta_campaigns"):
        out["meta_campaigns"] = campaigns(reader.get(f"{a}/campaigns", {
            "fields": "id,name,objective,effective_status", "limit": 500}), a)
    if want("change_events"):
        rows = reader.get(f"{a}/activities", {
            "fields": "event_type,translated_event_type,event_time,object_id,object_name,"
                      "extra_data,application_name",
            "since": str(w.changes_start), "until": str(today), "limit": 500})
        out["change_events"] = changes(rows, a, w)
    if want("object_status"):
        out["object_status"] = learning(reader.get(f"{a}/adsets", {
            "fields": "id,name,campaign_id,effective_status,learning_stage_info",
            "effective_status": json.dumps(["ACTIVE"]), "limit": 500}), a)
    if want("meta_ad_creatives"):
        ads = reader.get(f"{a}/ads", {
            "fields": "id,creative{id,object_type,title,body,link_url,call_to_action_type,"
                      "image_hash,video_id,product_set_id,asset_feed_spec,object_story_spec}",
            "effective_status": json.dumps(["ACTIVE", "PAUSED"]), "limit": 200})
        creatives = {c["id"]: c for c in (x.get("creative") for x in ads) if c}
        from_ads = [{"id": x["id"], "creative_id": x["creative"]["id"]}
                    for x in ads if x.get("creative")]
        hashes = sorted({h for c in creatives.values() for h in _hashes(c)})
        images = reader.get(f"{a}/adimages", {"hashes": json.dumps(hashes),
                                              "fields": "hash,url,width,height"}) if hashes else []
        out["meta_ad_creatives_export"] = [{"ads": from_ads,
                                            "creatives": list(creatives.values()),
                                            "images": images}]
    return out


def _hashes(c: dict) -> list[str]:
    feed, story = c.get("asset_feed_spec") or {}, c.get("object_story_spec") or {}
    found = [i.get("hash") for i in feed.get("images") or []]
    found += [c.get("image_hash"), (story.get("video_data") or {}).get("image_hash"),
              (story.get("link_data") or {}).get("image_hash")]
    return [h for h in found if h]


# ---------- client vero ----------

class GraphReader:  # pragma: no cover - richiede credenziali e rete
    """Solo GET sulla Graph API. Il token sta nell'intestazione; appsecret_proof lega le
    chiamate all'app. Se Meta segnala limiti di frequenza, si ferma e lo dice."""

    def __init__(self, token: str, app_secret: str | None = None):
        self._token = token
        self._proof = (hmac.new(app_secret.encode(), token.encode(), hashlib.sha256).hexdigest()
                       if app_secret else None)

    def _call(self, url: str) -> dict:
        import urllib.error
        import urllib.request

        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self._token}"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            err = (json.loads(e.read() or b"{}").get("error") or {})
            raise RuntimeError(f"Meta {e.code}: {err.get('code')} {err.get('message', '')}") \
                from None

    def get(self, path: str, params: dict) -> list[dict]:
        from urllib.parse import urlencode, urlparse

        q = dict(params)
        if self._proof:
            q["appsecret_proof"] = self._proof
        url, out = f"{GRAPH}/{path}?{urlencode(q)}", []
        while url:
            data = self._call(url)
            out += data.get("data", [])
            url = (data.get("paging") or {}).get("next")
            # il link "next" di Meta può contenere access_token: lo togliamo, basta l'intestazione
            if url and "access_token=" in url:
                p = urlparse(url)
                kept = "&".join(x for x in p.query.split("&") if not x.startswith("access_token="))
                url = p._replace(query=kept).geturl()
        return out


def reader_from_env() -> GraphReader | None:  # pragma: no cover - richiede credenziali
    """Lettore con il token di lettura (utente di sistema, ads_read) dal .env, o None."""
    from copilota.settings import get_settings

    s = get_settings()
    if not s.meta_access_token:
        return None
    return GraphReader(s.meta_access_token.get_secret_value(),
                       s.meta_app_secret.get_secret_value() if s.meta_app_secret else None)

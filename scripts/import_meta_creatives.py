"""Creatività vere degli annunci Meta → meta_ad_creatives.csv + immagini in creativita/.

Ponte finché non c'è l'estrazione notturna (fase 01). L'export JSON si compone con tre letture
dell'MCP Meta (sola lettura):
  ads        ads_get_ad_entities level=ad, fields [id, creative_id] (object_ids = annunci)
  creatives  ads_get_creatives con creative_ids e fields [id, object_type, title, body,
             link_url, call_to_action_type, image_hash, video_id, product_set_id,
             asset_feed_spec, object_story_spec]
  images     ads_get_ad_images con hashes (la prima immagine o la copertina di ogni
             creatività) e fields [hash, width, height, url]

  {"ads": [...], "creatives": [...], "images": [...]}

Gli indirizzi delle immagini Meta scadono dopo pochi giorni: le immagini si scaricano subito
in <cartella_out>/creativita/<hash>.jpg (solo da *.fbcdn.net) e la tabella tiene il nome
del file. Nessun dato personale: solo testi e immagini degli annunci.

Uso:
  python scripts/import_meta_creatives.py <export.json> <account_id> <cartella_out>
"""

import csv
import json
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

COLUMNS = ["account_id", "ad_id", "creative_id", "format", "title", "body", "link_url", "cta",
           "n_images", "image_file"]
ALLOWED_HOST = ".fbcdn.net"


def _first_text(items) -> str:
    return next((i.get("text", "") for i in items or [] if (i.get("text") or "").strip()), "")


def creative_format(c: dict) -> str:
    feed = c.get("asset_feed_spec") or {}
    story = c.get("object_story_spec") or {}
    if c.get("product_set_id"):
        return "catalogo"
    if c.get("object_type") == "VIDEO" or story.get("video_data") or feed.get("videos"):
        return "video"
    if "CAROUSEL" in (feed.get("ad_formats") or []) or (story.get("link_data") or {}).get(
            "child_attachments"):
        return "carosello"
    if c.get("object_type") == "STATUS":
        return "post"
    return "statico"


def image_hashes(c: dict) -> list[str]:
    """Le immagini della creatività; per i video, la copertina."""
    feed = c.get("asset_feed_spec") or {}
    story = c.get("object_story_spec") or {}
    hashes = [i["hash"] for i in feed.get("images") or [] if i.get("hash")]
    for h in (c.get("image_hash"), (story.get("video_data") or {}).get("image_hash"),
              (story.get("link_data") or {}).get("image_hash")):
        if h and h not in hashes:
            hashes.append(h)
    return hashes


def creative_row(ad_id: str, c: dict, acc: str, files: dict[str, str]) -> dict:
    feed = c.get("asset_feed_spec") or {}
    story = c.get("object_story_spec") or {}
    tmpl = story.get("template_data") or story.get("video_data") or story.get("link_data") or {}
    hashes = image_hashes(c)
    link = c.get("link_url") or next(
        (u.get("website_url", "") for u in feed.get("link_urls") or []), "")
    cta = c.get("call_to_action_type") or next(iter(feed.get("call_to_action_types") or []), "")
    return {
        "account_id": acc, "ad_id": ad_id, "creative_id": c.get("id", ""),
        "format": creative_format(c),
        "title": c.get("title") or _first_text(feed.get("titles")) or tmpl.get("name", "")
        or tmpl.get("title", ""),
        "body": c.get("body") or _first_text(feed.get("bodies")) or tmpl.get("message", ""),
        "link_url": link, "cta": cta,
        "n_images": len(feed.get("images") or []) or (1 if hashes else 0),
        "image_file": next((files[h] for h in hashes if h in files), ""),
    }


def download(images: list[dict], folder: Path) -> dict[str, str]:
    """Scarica le immagini (hash → nome del file). Salta quelle già presenti."""
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for img in images:
        h, url = img.get("hash", ""), img.get("url", "")
        if not h.isalnum():
            continue
        name = f"{h}.jpg"
        if (folder / name).exists():
            out[h] = name
            continue
        host = urlparse(url).hostname or ""
        if urlparse(url).scheme != "https" or not host.endswith(ALLOWED_HOST):
            print(f"  salto {h}: indirizzo non Meta", file=sys.stderr)
            continue
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                data = r.read()
        except OSError as e:
            print(f"  salto {h}: {e}", file=sys.stderr)
            continue
        (folder / name).write_bytes(data)
        out[h] = name
    return out


def convert(export: dict, acc: str, folder: Path) -> list[dict]:
    files = download(export.get("images") or [], folder / "creativita")
    creatives = {c["id"]: c for c in export.get("creatives") or []}
    return [creative_row(a["id"], creatives[a["creative_id"]], acc, files)
            for a in export.get("ads") or [] if a.get("creative_id") in creatives]


def write(rows: list[dict], folder: Path, acc: str) -> Path:
    """Sostituisce le righe dell'account, tiene quelle degli altri account."""
    path = folder / "meta_ad_creatives.csv"
    old = []
    if path.exists():
        with open(path, encoding="utf-8", newline="") as f:
            old = [r for r in csv.DictReader(f) if r["account_id"] != acc]
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(old + rows)
    return path


def main() -> None:
    src, acc, out = sys.argv[1:4]
    folder = Path(out)
    rows = convert(json.loads(Path(src).read_text(encoding="utf-8")), acc, folder)
    path = write(rows, folder, acc)
    with_img = sum(1 for r in rows if r["image_file"])
    print(f"{path}: {len(rows)} annunci, {with_img} con immagine")


if __name__ == "__main__":
    main()

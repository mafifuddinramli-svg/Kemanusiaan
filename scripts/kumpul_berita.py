"""Kumpul berita sektor NGO/yayasan Malaysia daripada Google News RSS.

Dijalankan oleh GitHub Actions setiap minggu. Hanya pustaka standard Python.
Hasil: data/berita.json (maksimum 300 item, terbaharu dahulu).
"""
import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "berita.json"
MAX_ITEMS = 300

# Kategori -> senarai kata kunci carian
KATEGORI = {
    "Perundangan": [
        '"Akta Pertubuhan" pindaan',
        '"Akta Kebajikan" NGO',
        '"Charities Act" Malaysia',
        "RoS kutipan derma",
        "SSM syarikat berhad menurut jaminan derma",
    ],
    "Cukai & pematuhan": [
        "LHDN 44(6) derma",
        "e-Derma LHDN",
        "e-Invois NGO",
    ],
    "Penguatkuasaan": [
        "SPRM NGO derma",
        "NGO seleweng dana derma",
        "pecah amanah derma NGO",
        "MACC NGO donations",
    ],
    "Agama & zakat": [
        "Majlis Agama Islam kutipan derma kebenaran",
        "NGO Islam tadbir urus dana",
    ],
    "Penipuan derma": [
        "penipuan derma dalam talian",
        "scam derma TikTok",
    ],
    "Yayasan Ikhlas": [
        '"Yayasan Ikhlas"',
    ],
}


def rss_url(q: str) -> str:
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q + " when:30d", "hl": "ms", "gl": "MY", "ceid": "MY:ms"}
    )


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (pantau-kemanusiaan)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def parse(xml_bytes: bytes, kategori: str, kata_kunci: str):
    items = []
    root = ET.fromstring(xml_bytes)
    for it in root.iter("item"):
        tajuk = (it.findtext("title") or "").strip()
        pautan = (it.findtext("link") or "").strip()
        sumber_el = it.find("source")
        sumber = sumber_el.text.strip() if sumber_el is not None and sumber_el.text else ""
        tarikh_raw = it.findtext("pubDate") or ""
        try:
            tarikh = parsedate_to_datetime(tarikh_raw).astimezone(timezone.utc).isoformat()
        except (TypeError, ValueError):
            tarikh = ""
        if sumber and tajuk.endswith(" - " + sumber):
            tajuk = tajuk[: -len(" - " + sumber)]
        if tajuk and pautan:
            items.append({
                "tajuk": tajuk,
                "pautan": pautan,
                "sumber": sumber,
                "tarikh": tarikh,
                "kategori": kategori,
                "kata_kunci": kata_kunci,
            })
    return items


def main() -> int:
    lama = []
    if OUT.exists():
        try:
            lama = json.loads(OUT.read_text(encoding="utf-8")).get("item", [])
        except (json.JSONDecodeError, AttributeError):
            lama = []

    baharu, ralat = [], []
    for kategori, senarai in KATEGORI.items():
        for q in senarai:
            try:
                baharu.extend(parse(fetch(rss_url(q)), kategori, q))
            except Exception as e:  # satu carian gagal tidak menghentikan yang lain
                ralat.append(f"{q}: {e}")
            time.sleep(1)

    # Gabung & buang pendua (ikut tajuk), simpan yang terbaharu dahulu
    dilihat, gabung = set(), []
    for it in sorted(baharu + lama, key=lambda x: x.get("tarikh", ""), reverse=True):
        kunci = it["tajuk"].lower()
        if kunci in dilihat:
            continue
        dilihat.add(kunci)
        gabung.append(it)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "dikemas_kini": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "jumlah": len(gabung[:MAX_ITEMS]),
                "ralat": ralat,
                "item": gabung[:MAX_ITEMS],
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    print(f"{len(baharu)} diambil, {len(gabung[:MAX_ITEMS])} disimpan, {len(ralat)} ralat")
    for r in ralat:
        print("  ralat:", r, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Kumpul berita sektor NGO/yayasan Malaysia daripada Google News RSS.

Dua aliran:
  1. Domestik  - carian Bahasa Malaysia, edisi Malaysia.
  2. Antarabangsa - berita, pandangan dan kenyataan dari luar negara tentang
     NGO/yayasan di Malaysia (edisi AS, UK, Singapura, Australia, India,
     Indonesia). Tajuk diterjemah automatik ke Bahasa Malaysia.

Dijalankan oleh GitHub Actions setiap hari. Hanya pustaka standard Python.
Hasil: data/berita.json (terbaharu dahulu).
"""
import json
import sys
import time
import urllib.parse
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "berita.json"
MAX_ITEMS = 400
MAX_TERJEMAH_SEKALI = 80  # had terjemahan baharu bagi setiap larian

# ---------------------------------------------------------------- domestik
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

KATA_RELEVAN = [
    "ngo", "npo", "derma", "yayasan", "pertubuhan", "amal", "kebajikan", "zakat", "infak",
    "sedekah", "wakaf", "sumbangan", "dana awam", "kutipan", "charity", "charities",
    "donation", "donor", "dana", "tabung", "ros", "ssm", "lhdn", "sprm", "macc", "pecah amanah", "kemanusiaan",
]
SYARAT_KATEGORI = {"Yayasan Ikhlas": ["ikhlas"]}
SUMBER_DISEKAT = ["vietnam.vn"]

# ----------------------------------------------------------- antarabangsa
EDISI_EN = [("US", "en-US", "US:en"), ("GB", "en-GB", "GB:en"), ("SG", "en-SG", "SG:en")]
EDISI_ID = [("ID", "id", "ID:id")]

CARIAN_ANTARABANGSA_EN = [
    "Malaysia NGO",
    "Malaysian NGOs",
    "Malaysia charity donations",
    "Malaysia foundation charity",
    "Malaysia civil society",
    "Malaysia nonprofit",
    "Malaysia humanitarian NGO",
    "Malaysia Societies Act NGO",
    "MACC NGO donations",
    "site:hrw.org Malaysia",
    "site:amnesty.org Malaysia",
    "site:civicus.org Malaysia",
    "site:thediplomat.com Malaysia civil society",
    "site:fulcrum.sg Malaysia",
    "site:eastasiaforum.org Malaysia",
]
CARIAN_ANTARABANGSA_ID = [
    "LSM Malaysia",
    "yayasan Malaysia bantuan",
    "relawan Malaysia kemanusiaan",
]

# Kata kuat sahaja: mesti merujuk organisasi/sektor, bukan sekadar "derma"
KATA_RELEVAN_ANTARABANGSA = [
    "ngo", "ngos", "npo", "charity", "charities", "charitable", "foundation", "nonprofit",
    "non-profit", "civil society", "humanitarian group", "humanitarian organisation",
    "humanitarian organization", "aid group", "aid groups", "activist", "activists",
    "rights group", "rights groups", "human rights defenders", "freedom of association",
    "societies act", "charities act", "zakat", "waqf", "lsm", "yayasan", "organisasi kemanusiaan",
    "lembaga kemanusiaan", "ormas", "macc", "anti-graft",
]

# Domain media Malaysia: item daripada sumber ini bukan "luar negara"
DOMAIN_MALAYSIA = [
    ".my", "malaymail.com", "freemalaysiatoday.com", "malaysiakini.com", "theedgemalaysia.com",
    "thevibes.com", "malaysianow.com", "bernama.com", "astroawani.com", "says.com",
    "theborneopost.com", "malaysiagazette.com", "sinchew.com.my", "codeblue.galencentre.org",
    "focusmalaysia.my", "theanalyst.my", "therakyatpost.com", "worldofbuzz.com",
    "themalaysianreserve.com", "newswav.com", "jesseltontimes.com", "dailyexpress.com.my",
]

SUMBER_PANDANGAN = ["thediplomat", "fulcrum", "eastasiaforum", "lowyinstitute", "brookings",
                    "carnegie", "csis", "iseas", "opinion", "commentary"]
SUMBER_KENYATAAN = ["hrw.org", "amnesty", "civicus", "un.org", "ohchr", "unhcr", "fatf",
                    "state.gov", "europa.eu", "transparency.org", "fortifyrights", "article19",
                    "forum-asia", "frontlinedefenders", "ifex"]
KATA_PANDANGAN = ["opinion", "commentary", "op-ed", "analysis", "why ", "how ", "the case for",
                  "lessons", "perspective", "view:"]
KATA_KENYATAAN = [" says", " urges", " calls ", " call on", " statement", " condemns", " welcomes",
                  " must ", " should ", "press release", " appeal", "joint letter"]


def domain(url: str) -> str:
    try:
        return urllib.parse.urlparse(url).netloc.lower().removeprefix("www.")
    except ValueError:
        return ""


def sumber_malaysia(it: dict) -> bool:
    d = domain(it.get("sumber_url", ""))
    return bool(d) and any(d.endswith(x) or d == x.lstrip(".") for x in DOMAIN_MALAYSIA)


def ada_kata(teks: str, senarai) -> bool:
    t = " " + teks.lower() + " "
    return any((" " + k + " ") in t or (len(k) > 5 and k in t) for k in senarai)


def relevan(it: dict) -> bool:
    if it.get("antarabangsa"):
        asal = it.get("tajuk_asal") or it.get("tajuk", "")
        return ("malaysia" in asal.lower()) and ada_kata(asal, KATA_RELEVAN_ANTARABANGSA) \
            and not sumber_malaysia(it)
    t = " " + it.get("tajuk", "").lower() + " "
    if it.get("sumber", "").lower() in SUMBER_DISEKAT:
        return False
    wajib = SYARAT_KATEGORI.get(it.get("kategori"))
    if wajib and not any(w in t for w in wajib):
        return False
    return any((" " + k + " ") in t or (len(k) > 4 and k in t) for k in KATA_RELEVAN)


def jenis_antarabangsa(it: dict) -> str:
    d = domain(it.get("sumber_url", ""))
    asal = (it.get("tajuk_asal") or "").lower()
    if any(s in d for s in SUMBER_KENYATAAN) or ada_kata(asal, KATA_KENYATAAN):
        return "Kenyataan"
    if any(s in d for s in SUMBER_PANDANGAN) or ada_kata(asal, KATA_PANDANGAN):
        return "Pandangan"
    return "Berita"


# ------------------------------------------------------------------ fetch
def rss_url(q: str, hl="ms", gl="MY", ceid="MY:ms", tempoh="30d") -> str:
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q + " when:" + tempoh, "hl": hl, "gl": gl, "ceid": ceid}
    )


def fetch(url: str, timeout=30, cubaan=3) -> bytes:
    """Ambil URL; jika disekat sementara (429/503), tunggu dan cuba semula."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (pantau-kemanusiaan)"})
    for n in range(cubaan):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and n < cubaan - 1:
                tunggu = int(e.headers.get("Retry-After") or 0) or 30 * (n + 1)
                time.sleep(min(tunggu, 90))
                continue
            raise


def parse(xml_bytes: bytes, kategori: str, kata_kunci: str):
    items = []
    root = ET.fromstring(xml_bytes)
    for it in root.iter("item"):
        tajuk = (it.findtext("title") or "").strip()
        pautan = (it.findtext("link") or "").strip()
        sumber_el = it.find("source")
        sumber = sumber_el.text.strip() if sumber_el is not None and sumber_el.text else ""
        sumber_url = sumber_el.get("url", "") if sumber_el is not None else ""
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
                "sumber_url": sumber_url,
                "tarikh": tarikh,
                "kategori": kategori,
                "kata_kunci": kata_kunci,
            })
    return items


# -------------------------------------------------------------- terjemah
def terjemah_google(teks: str, src: str) -> str:
    url = "https://translate.googleapis.com/translate_a/single?" + urllib.parse.urlencode(
        {"client": "gtx", "sl": src, "tl": "ms", "dt": "t", "q": teks})
    data = json.loads(fetch(url, timeout=20).decode("utf-8"))
    return "".join(seg[0] for seg in data[0] if seg and seg[0]).strip()


def terjemah_mymemory(teks: str, src: str) -> str:
    url = "https://api.mymemory.translated.net/get?" + urllib.parse.urlencode(
        {"q": teks, "langpair": f"{'en' if src == 'auto' else src}|ms"})
    data = json.loads(fetch(url, timeout=20).decode("utf-8"))
    hasil = (data.get("responseData") or {}).get("translatedText", "").strip()
    if not hasil or "MYMEMORY WARNING" in hasil.upper():
        raise ValueError("MyMemory tiada hasil")
    return hasil


def terjemah(teks: str, src: str = "auto"):
    """Pulangkan (teks_bm, enjin) atau (teks_asal, None) jika gagal."""
    for enjin, fn in (("google", terjemah_google), ("mymemory", terjemah_mymemory)):
        try:
            hasil = fn(teks, src)
            if hasil:
                return hasil, enjin
        except Exception:
            continue
    return teks, None


# ------------------------------------------------------------------ main
def kumpul_domestik(ralat):
    hasil = []
    for kategori, senarai in KATEGORI.items():
        for q in senarai:
            try:
                hasil.extend(parse(fetch(rss_url(q)), kategori, q))
            except Exception as e:
                ralat.append(f"{q}: {e}")
            time.sleep(1.5)
    return hasil


def kumpul_antarabangsa(ralat, tempoh="30d"):
    hasil = []
    kerja = [(q, e, "en") for q in CARIAN_ANTARABANGSA_EN for e in EDISI_EN] + \
            [(q, e, "id") for q in CARIAN_ANTARABANGSA_ID for e in EDISI_ID]
    for q, (negara, hl, ceid), bahasa in kerja:
        try:
            for it in parse(fetch(rss_url(q, hl=hl, gl=negara, ceid=ceid, tempoh=tempoh)), "Antarabangsa", q):
                it.update({"antarabangsa": True, "tajuk_asal": it["tajuk"],
                           "bahasa_asal": bahasa, "edisi": negara})
                hasil.append(it)
        except Exception as e:
            ralat.append(f"[{negara}] {q}: {e}")
        time.sleep(1.5)
    return hasil


def main() -> int:
    lama = []
    if OUT.exists():
        try:
            lama = json.loads(OUT.read_text(encoding="utf-8")).get("item", [])
        except (json.JSONDecodeError, AttributeError):
            lama = []

    ralat = []
    domestik = kumpul_domestik(ralat)
    # Selagi stok antarabangsa sedikit, lihat ke belakang 90 hari untuk mengisi arkib
    stok = sum(1 for i in lama if i.get("antarabangsa"))
    antara = [it for it in kumpul_antarabangsa(ralat, "90d" if stok < 20 else "30d") if relevan(it)]

    # Terjemah hanya item antarabangsa yang belum pernah disimpan
    sudah = {(i.get("tajuk_asal") or "").lower() for i in lama if i.get("antarabangsa")}
    dilihat_asal, baru_antara, diterjemah, gagal = set(), [], 0, 0
    for it in sorted(antara, key=lambda x: x.get("tarikh", ""), reverse=True):
        k = it["tajuk_asal"].lower()
        if k in sudah or k in dilihat_asal:
            continue
        dilihat_asal.add(k)
        if diterjemah + gagal >= MAX_TERJEMAH_SEKALI:
            break
        bm, enjin = terjemah(it["tajuk_asal"], it.get("bahasa_asal") or "auto")
        it["tajuk"] = bm
        it["diterjemah"] = enjin is not None
        it["enjin_terjemah"] = enjin
        it["jenis"] = jenis_antarabangsa(it)
        diterjemah += enjin is not None
        gagal += enjin is None
        baru_antara.append(it)
        time.sleep(0.4)

    # Cuba semula terjemahan yang gagal pada larian lepas
    for it in lama:
        if it.get("antarabangsa") and not it.get("diterjemah") and diterjemah < MAX_TERJEMAH_SEKALI:
            bm, enjin = terjemah(it.get("tajuk_asal") or it["tajuk"], it.get("bahasa_asal") or "auto")
            if enjin:
                it.update({"tajuk": bm, "diterjemah": True, "enjin_terjemah": enjin})
                diterjemah += 1

    dilihat, gabung = set(), []
    for it in sorted(domestik + baru_antara + lama, key=lambda x: x.get("tarikh", ""), reverse=True):
        if not relevan(it):
            continue
        kunci = (it.get("tajuk_asal") or it["tajuk"]).lower()
        if kunci in dilihat:
            continue
        dilihat.add(kunci)
        if it.get("antarabangsa"):
            it["jenis"] = jenis_antarabangsa(it)
        gabung.append(it)

    simpan = gabung[:MAX_ITEMS]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "dikemas_kini": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "jumlah": len(simpan),
                "jumlah_antarabangsa": sum(1 for i in simpan if i.get("antarabangsa")),
                "ralat": ralat,
                "item": simpan,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    print(f"domestik {len(domestik)}, antarabangsa relevan {len(antara)}, "
          f"baharu diterjemah {diterjemah}, gagal terjemah {gagal}, disimpan {len(simpan)}, ralat {len(ralat)}")
    for r in ralat[:20]:
        print("  ralat:", r, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

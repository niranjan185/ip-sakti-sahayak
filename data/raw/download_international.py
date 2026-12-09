"""Download official international legal corpus documents."""
import os
import sys
import hashlib
from pathlib import Path
import urllib.request
import urllib.error

SOURCES = [
    {
        "id": "doc-trips-1994",
        "title": "Agreement on Trade-Related Aspects of Intellectual Property Rights (TRIPS Agreement)",
        "filename": "wto_trips_agreement_1994.pdf",
        "url": "https://www.wto.org/english/docs_e/legal_e/27-trips.pdf",
        "fallback_url": "https://www.wto.org/english/docs_e/legal_e/trips_e.htm",
    },
    {
        "id": "doc-cbd-1992",
        "title": "Convention on Biological Diversity (CBD)",
        "filename": "un_cbd_convention_1992.pdf",
        "url": "https://www.cbd.int/doc/legal/cbd-en.pdf",
        "fallback_url": None,
    },
    {
        "id": "doc-nagoya-protocol-2010",
        "title": "Nagoya Protocol on Access to Genetic Resources and the Fair and Equitable Sharing of Benefits Arising from their Utilization",
        "filename": "un_cbd_nagoya_protocol_2010.pdf",
        "url": "https://www.cbd.int/abs/doc/protocol/nagoya-protocol-en.pdf",
        "fallback_url": None,
    },
    {
        "id": "doc-wipo-gratk-2024",
        "title": "WIPO Treaty on Intellectual Property, Genetic Resources and Associated Traditional Knowledge",
        "filename": "wipo_gratk_treaty_2024.pdf",
        "url": "https://www.wipo.int/edocs/mdocs/tk/en/gratk_dc/gratk_dc_7.pdf",
        "fallback_url": None,
    },
    {
        "id": "doc-us-fda-botanical-2016",
        "title": "Botanical Drug Development: Guidance for Industry",
        "filename": "us_fda_botanical_drug_development_guidance_2016.pdf",
        "url": "https://www.fda.gov/media/93113/download",
        "fallback_url": None,
    },
    {
        "id": "doc-eu-directive-2004-24-ec",
        "title": "Directive 2004/24/EC of the European Parliament and of the Council on Traditional Herbal Medicinal Products",
        "filename": "eu_directive_2004_24_ec.pdf",
        "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=CELEX:32004L0024",
        "fallback_url": None,
    },
]

TARGET_DIR = Path("data/raw/international")
TARGET_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml,application/pdf,*/*;q=0.9",
    "Accept-Language": "en-US,en;q=0.9",
}

def download_file(src):
    dest = TARGET_DIR / src["filename"]
    if dest.exists() and dest.stat().st_size > 1000:
        print(f"[EXISTS] {src['filename']} ({dest.stat().st_size} bytes)")
        return dest

    print(f"[DOWNLOADING] {src['title']} from {src['url']}...")
    req = urllib.request.Request(src["url"], headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=30) as response, open(dest, "wb") as out_file:
            data = response.read()
            out_file.write(data)
        print(f"[SAVED] {src['filename']} ({dest.stat().st_size} bytes)")
        return dest
    except Exception as e:
        print(f"[FAILED] Error downloading {src['url']}: {e}")
        if src.get("fallback_url"):
            print(f"[ATTEMPTING FALLBACK] {src['fallback_url']}...")
            try:
                req_fallback = urllib.request.Request(src["fallback_url"], headers=HEADERS)
                with urllib.request.urlopen(req_fallback, timeout=30) as response, open(dest, "wb") as out_file:
                    out_file.write(response.read())
                print(f"[SAVED FALLBACK] {src['filename']} ({dest.stat().st_size} bytes)")
                return dest
            except Exception as e2:
                print(f"[FALLBACK FAILED] {e2}")
        return None

if __name__ == "__main__":
    for s in SOURCES:
        download_file(s)


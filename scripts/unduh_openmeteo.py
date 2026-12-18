"""Mengunduh data cuaca per jam 38 ibu kota provinsi dari Open-Meteo.

Setiap kota disimpan sebagai JSON mentah di data/raw/openmeteo/<kode>.json.
Kota yang sudah terunduh dilewati, jadi skrip aman dijalankan ulang bila terputus.

Contoh:
  python scripts/unduh_openmeteo.py                      # semua 38 kota, 2020–2024
  python scripts/unduh_openmeteo.py --hanya jakarta aceh
  python scripts/unduh_openmeteo.py --paksa              # unduh ulang semuanya

Sumber data: Open-Meteo Historical Weather API (https://open-meteo.com), lisensi CC BY 4.0,
berbasis reanalisis ERA5 dari Copernicus Climate Change Service. Tanpa API key; batas
pemakaian gratis 600 request/menit, 5.000/jam, 10.000/hari, sehingga skrip memberi jeda
antar kota dan mengulang dengan jeda bertambah bila mendapat HTTP 429.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.lokasi import LOKASI  # noqa: E402

API_URL = "https://archive-api.open-meteo.com/v1/archive"
RAW_DIR = ROOT / "data" / "raw" / "openmeteo"

# Variabel per jam yang diminta dari API
VARIABEL_API = ["temperature_2m", "precipitation", "relative_humidity_2m", "wind_speed_10m"]


def unduh_kota(lok: dict, mulai: str, akhir: str, maks_coba: int = 6) -> dict:
    """Mengambil data per jam satu kota dalam zona waktu lokalnya (WIB/WITA/WIT)."""
    params = {
        "latitude": lok["lat"],
        "longitude": lok["lon"],
        "start_date": mulai,
        "end_date": akhir,
        "hourly": ",".join(VARIABEL_API),
        "timezone": lok["zona_waktu"],
    }
    url = f"{API_URL}?{urllib.parse.urlencode(params)}"
    tunggu = 30
    for percobaan in range(1, maks_coba + 1):
        try:
            with urllib.request.urlopen(url, timeout=120) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code == 429 and percobaan < maks_coba:
                print(f"    batas request tercapai, menunggu {tunggu} detik (percobaan {percobaan})")
                time.sleep(tunggu)
                tunggu = min(tunggu * 2, 600)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            if percobaan < maks_coba:
                print(f"    gagal koneksi ({e}), mencoba lagi dalam {tunggu} detik")
                time.sleep(tunggu)
                continue
            raise
    raise RuntimeError("Gagal mengunduh setelah beberapa percobaan")


def unduh_semua(lokasi: list, mulai: str, akhir: str, jeda: float, paksa: bool) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for i, lok in enumerate(lokasi, 1):
        path = RAW_DIR / f"{lok['kode']}.json"
        if path.exists() and not paksa:
            print(f"[{i}/{len(lokasi)}] {lok['kota']}: sudah ada, dilewati")
            continue
        print(f"[{i}/{len(lokasi)}] {lok['kota']} ({lok['provinsi']}): mengunduh...")
        data = unduh_kota(lok, mulai, akhir)
        jumlah = len(data.get("hourly", {}).get("time", []))
        if jumlah == 0:
            raise RuntimeError(f"Respons kosong untuk {lok['kota']}: {data.get('reason')}")
        path.write_text(json.dumps(data), encoding="utf-8")
        print(f"    {jumlah:,} baris tersimpan")
        if i < len(lokasi):
            time.sleep(jeda)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mulai", default="2020-01-01", help="Tanggal awal (YYYY-MM-DD)")
    parser.add_argument("--akhir", default="2024-12-31", help="Tanggal akhir (YYYY-MM-DD)")
    parser.add_argument("--jeda", type=float, default=20, help="Jeda antar kota dalam detik (default 20)")
    parser.add_argument("--hanya", nargs="*", help="Kode provinsi tertentu saja, misal: jakarta aceh")
    parser.add_argument("--paksa", action="store_true", help="Unduh ulang walaupun file mentah sudah ada")
    args = parser.parse_args()

    lokasi = LOKASI
    if args.hanya:
        kode_valid = {lok["kode"] for lok in LOKASI}
        salah = set(args.hanya) - kode_valid
        if salah:
            raise SystemExit(f"Kode tidak dikenal: {', '.join(sorted(salah))}")
        lokasi = [lok for lok in LOKASI if lok["kode"] in args.hanya]

    unduh_semua(lokasi, args.mulai, args.akhir, args.jeda, args.paksa)


if __name__ == "__main__":
    main()

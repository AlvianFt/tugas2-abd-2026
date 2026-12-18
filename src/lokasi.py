"""Daftar 38 ibu kota provinsi Indonesia beserta koordinat dan zona waktunya.

Koordinat adalah titik perkiraan pusat kota (dibulatkan 4 desimal). Karena data
Open-Meteo berbentuk grid 9–28 km, selisih kecil koordinat tidak berpengaruh berarti.
"""

from typing import Dict, List

WIB = "Asia/Jakarta"
WITA = "Asia/Makassar"
WIT = "Asia/Jayapura"

LOKASI: List[Dict] = [
    # --- Sumatera (WIB) ---
    {"kode": "aceh", "provinsi": "Aceh", "kota": "Banda Aceh", "lat": 5.5483, "lon": 95.3238, "zona_waktu": WIB},
    {"kode": "sumut", "provinsi": "Sumatera Utara", "kota": "Medan", "lat": 3.5952, "lon": 98.6722, "zona_waktu": WIB},
    {"kode": "sumbar", "provinsi": "Sumatera Barat", "kota": "Padang", "lat": -0.9471, "lon": 100.4172, "zona_waktu": WIB},
    {"kode": "riau", "provinsi": "Riau", "kota": "Pekanbaru", "lat": 0.5071, "lon": 101.4478, "zona_waktu": WIB},
    {"kode": "kepri", "provinsi": "Kepulauan Riau", "kota": "Tanjungpinang", "lat": 0.9188, "lon": 104.4554, "zona_waktu": WIB},
    {"kode": "jambi", "provinsi": "Jambi", "kota": "Jambi", "lat": -1.6101, "lon": 103.6131, "zona_waktu": WIB},
    {"kode": "sumsel", "provinsi": "Sumatera Selatan", "kota": "Palembang", "lat": -2.9761, "lon": 104.7754, "zona_waktu": WIB},
    {"kode": "babel", "provinsi": "Kepulauan Bangka Belitung", "kota": "Pangkalpinang", "lat": -2.1291, "lon": 106.1090, "zona_waktu": WIB},
    {"kode": "bengkulu", "provinsi": "Bengkulu", "kota": "Bengkulu", "lat": -3.8004, "lon": 102.2655, "zona_waktu": WIB},
    {"kode": "lampung", "provinsi": "Lampung", "kota": "Bandar Lampung", "lat": -5.3971, "lon": 105.2668, "zona_waktu": WIB},
    # --- Jawa (WIB) ---
    {"kode": "jakarta", "provinsi": "DKI Jakarta", "kota": "Jakarta", "lat": -6.2088, "lon": 106.8456, "zona_waktu": WIB},
    {"kode": "banten", "provinsi": "Banten", "kota": "Serang", "lat": -6.1200, "lon": 106.1503, "zona_waktu": WIB},
    {"kode": "jabar", "provinsi": "Jawa Barat", "kota": "Bandung", "lat": -6.9175, "lon": 107.6191, "zona_waktu": WIB},
    {"kode": "jateng", "provinsi": "Jawa Tengah", "kota": "Semarang", "lat": -6.9667, "lon": 110.4167, "zona_waktu": WIB},
    {"kode": "diy", "provinsi": "DI Yogyakarta", "kota": "Yogyakarta", "lat": -7.7956, "lon": 110.3695, "zona_waktu": WIB},
    {"kode": "jatim", "provinsi": "Jawa Timur", "kota": "Surabaya", "lat": -7.2575, "lon": 112.7521, "zona_waktu": WIB},
    # --- Bali & Nusa Tenggara (WITA) ---
    {"kode": "bali", "provinsi": "Bali", "kota": "Denpasar", "lat": -8.6705, "lon": 115.2126, "zona_waktu": WITA},
    {"kode": "ntb", "provinsi": "Nusa Tenggara Barat", "kota": "Mataram", "lat": -8.5833, "lon": 116.1167, "zona_waktu": WITA},
    {"kode": "ntt", "provinsi": "Nusa Tenggara Timur", "kota": "Kupang", "lat": -10.1772, "lon": 123.6070, "zona_waktu": WITA},
    # --- Kalimantan ---
    {"kode": "kalbar", "provinsi": "Kalimantan Barat", "kota": "Pontianak", "lat": -0.0263, "lon": 109.3425, "zona_waktu": WIB},
    {"kode": "kalteng", "provinsi": "Kalimantan Tengah", "kota": "Palangka Raya", "lat": -2.2161, "lon": 113.9135, "zona_waktu": WIB},
    # Ibu kota Kalimantan Selatan pindah dari Banjarmasin ke Banjarbaru (UU No. 8 Tahun 2022).
    {"kode": "kalsel", "provinsi": "Kalimantan Selatan", "kota": "Banjarbaru", "lat": -3.4425, "lon": 114.8303, "zona_waktu": WITA},
    {"kode": "kaltim", "provinsi": "Kalimantan Timur", "kota": "Samarinda", "lat": -0.5022, "lon": 117.1536, "zona_waktu": WITA},
    {"kode": "kaltara", "provinsi": "Kalimantan Utara", "kota": "Tanjung Selor", "lat": 2.8441, "lon": 117.3657, "zona_waktu": WITA},
    # --- Sulawesi (WITA) ---
    {"kode": "sulut", "provinsi": "Sulawesi Utara", "kota": "Manado", "lat": 1.4748, "lon": 124.8421, "zona_waktu": WITA},
    {"kode": "gorontalo", "provinsi": "Gorontalo", "kota": "Gorontalo", "lat": 0.5435, "lon": 123.0568, "zona_waktu": WITA},
    {"kode": "sulteng", "provinsi": "Sulawesi Tengah", "kota": "Palu", "lat": -0.8917, "lon": 119.8707, "zona_waktu": WITA},
    {"kode": "sulbar", "provinsi": "Sulawesi Barat", "kota": "Mamuju", "lat": -2.6748, "lon": 118.8885, "zona_waktu": WITA},
    {"kode": "sulsel", "provinsi": "Sulawesi Selatan", "kota": "Makassar", "lat": -5.1477, "lon": 119.4327, "zona_waktu": WITA},
    {"kode": "sultra", "provinsi": "Sulawesi Tenggara", "kota": "Kendari", "lat": -3.9985, "lon": 122.5129, "zona_waktu": WITA},
    # --- Maluku & Papua (WIT) ---
    {"kode": "maluku", "provinsi": "Maluku", "kota": "Ambon", "lat": -3.6954, "lon": 128.1814, "zona_waktu": WIT},
    {"kode": "malut", "provinsi": "Maluku Utara", "kota": "Sofifi", "lat": 0.7333, "lon": 127.5667, "zona_waktu": WIT},
    {"kode": "papua", "provinsi": "Papua", "kota": "Jayapura", "lat": -2.5337, "lon": 140.7181, "zona_waktu": WIT},
    {"kode": "pabar", "provinsi": "Papua Barat", "kota": "Manokwari", "lat": -0.8615, "lon": 134.0620, "zona_waktu": WIT},
    {"kode": "pabarda", "provinsi": "Papua Barat Daya", "kota": "Sorong", "lat": -0.8762, "lon": 131.2558, "zona_waktu": WIT},
    {"kode": "papteng", "provinsi": "Papua Tengah", "kota": "Nabire", "lat": -3.3667, "lon": 135.4833, "zona_waktu": WIT},
    {"kode": "pappeg", "provinsi": "Papua Pegunungan", "kota": "Wamena", "lat": -4.0928, "lon": 138.9447, "zona_waktu": WIT},
    {"kode": "papsel", "provinsi": "Papua Selatan", "kota": "Merauke", "lat": -8.4932, "lon": 140.4018, "zona_waktu": WIT},
]

assert len(LOKASI) == 38, "Harus ada tepat 38 provinsi"
assert len({lok["kode"] for lok in LOKASI}) == 38, "Kode provinsi harus unik"

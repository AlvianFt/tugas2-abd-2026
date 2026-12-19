# Panduan Dataset — Tugas 2 (Data Product)

Folder ini digunakan untuk menempatkan dataset yang dipakai dalam dashboard analitik.

> **PENTING:** Jangan pernah melakukan `git commit` atau `git push` file dataset besar (>100MB) langsung ke repository GitHub! File data besar harus diabaikan melalui `.gitignore`.

---

## Informasi Dataset Kelompok

- **Nama Dataset:** Open-Meteo Historical Weather API — data cuaca per jam 38 ibu kota provinsi Indonesia
- **Sumber Data:** https://open-meteo.com/en/docs/historical-weather-api (reanalisis ERA5 / ERA5-Land / ECMWF IFS)
- **Lisensi:** CC BY 4.0 — wajib mencantumkan atribusi: *Weather data by Open-Meteo.com*, *Generated using Copernicus Climate Change Service information*
- **Rentang Waktu:** 1 Januari 2020 – 31 Desember 2024, per jam, waktu lokal tiap kota (WIB/WITA/WIT)
- **Dataset Olahan:** https://huggingface.co/datasets/Alv5/cuaca-ekstrem-indonesia
- **Jumlah Baris:** 43.848 jam × 38 kota = **1.666.224 baris**
- **Format File:** JSON (respons API, mentah) → Parquet terpartisi per tahun, kompresi ZSTD (hasil olahan, sekitar 6,1 MB)

---

## Instruksi Pengunduhan & Penyiapan Data

Dashboard membaca dataset dari HuggingFace, jadi langkah ini hanya diperlukan untuk membangun ulang data dari sumbernya. API Open-Meteo tidak memerlukan API key.

```bash
pip install -r requirements.txt
python scripts/unduh_openmeteo.py
python scripts/buat_parquet.py
```

1. `unduh_openmeteo.py` mengunduh satu JSON per kota ke `data/raw/openmeteo/<kode>.json`, dengan jeda antar kota agar tidak melewati batas API gratis. Kota yang sudah terunduh dilewati, jadi skrip aman dijalankan ulang bila terputus. Opsi: `--hanya jakarta aceh` untuk kota tertentu, `--paksa` untuk mengunduh ulang.
2. `buat_parquet.py` menggabungkan semua JSON dengan Polars, menjalankan validasi, lalu menulis Parquet dengan DuckDB ke `data/processed/cuaca/tahun=YYYY/`.

Publikasi ke HuggingFace Datasets (perlu `hf auth login` dengan token Write):

```bash
hf upload Alv5/cuaca-ekstrem-indonesia data/processed . --repo-type dataset
```

Folder `data/raw/` dan `data/processed/` diabaikan oleh `.gitignore`, sehingga data tidak ikut ter-commit.

---

## Cara Dashboard Membaca Data

`src/queries.py` membaca `hf://datasets/Alv5/cuaca-ekstrem-indonesia/cuaca/**/*.parquet` langsung dengan DuckDB. Untuk memakai data lokal, atur environment variable sebelum menjalankan aplikasi (PowerShell):

```powershell
$env:CUACA_PARQUET = "data/processed/cuaca/**/*.parquet"
streamlit run app.py
```

---

## Kualitas Data

Aturan di `src/validasi.py` dijalankan sebelum Parquet ditulis; bila ada yang gagal, proses berhenti.

| Pemeriksaan | Aturan | Hasil |
|-------------|--------|-------|
| Kelengkapan | Setiap kota punya satu baris untuk setiap jam | Lengkap, 43.848 baris per kota |
| Duplikat | Pasangan (`kode`, `waktu`) unik | Tidak ada |
| Null | Dihitung per kolom dan dilaporkan | Tidak ada |
| Rentang nilai | Suhu −10–50 °C, hujan 0–500 mm/jam, kelembapan 0–100%, angin 0–250 km/jam | Semua dalam rentang |

---

## Skema Struktur Kolom Data

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `waktu` | Datetime | Waktu pengamatan per jam, waktu lokal kota (WIB/WITA/WIT) |
| `kode` | Utf8 | Kode singkat provinsi, misal `jakarta`, `sumut` |
| `provinsi` | Utf8 | Nama provinsi (38 provinsi) |
| `kota` | Utf8 | Nama ibu kota provinsi tempat titik data diambil |
| `lat` | Float64 | Lintang titik pengambilan data |
| `lon` | Float64 | Bujur titik pengambilan data |
| `zona_waktu` | Utf8 | Zona waktu IANA: `Asia/Jakarta`, `Asia/Makassar`, atau `Asia/Jayapura` |
| `suhu_c` | Float64 | Suhu udara 2 m di atas permukaan (°C) |
| `curah_hujan_mm` | Float64 | Total presipitasi dalam 1 jam sebelumnya (mm) |
| `kelembapan_pct` | Float64 | Kelembapan relatif 2 m (%) |
| `kecepatan_angin_kmh` | Float64 | Kecepatan angin 10 m (km/jam) |
| `tahun` | Int64 | Kolom partisi Parquet (dari `waktu`) |

---

## Batasan Data

- Data adalah **hasil reanalisis** (model yang menggabungkan observasi), bukan pengukuran langsung stasiun BMKG. Satu titik mewakili grid sekitar 9–28 km, sehingga hujan lokal yang sangat sempit cenderung tercatat lebih rendah dari kenyataan.
- Contoh: pada 1 Januari 2020 (banjir besar Jabodetabek), data ini mencatat 73,2 mm/hari untuk titik Jakarta, hanya kategori lebat. Bandingkan dengan data stasiun BMKG saat kejadian tersebut untuk melihat selisihnya.
- Koordinat ibu kota provinsi di `src/lokasi.py` adalah titik perkiraan pusat kota.

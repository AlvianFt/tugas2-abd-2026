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
python scripts/latih_model.py
```

1. `unduh_openmeteo.py` mengunduh satu JSON per kota ke `data/raw/openmeteo/<kode>.json`, dengan jeda antar kota agar tidak melewati batas API gratis. Kota yang sudah terunduh dilewati, jadi skrip aman dijalankan ulang bila terputus. Opsi: `--hanya jakarta aceh` untuk kota tertentu, `--paksa` untuk mengunduh ulang.
2. `buat_parquet.py` menggabungkan semua JSON dengan Polars, menjalankan validasi, lalu menulis Parquet dengan DuckDB ke `data/processed/cuaca/tahun=YYYY/`.
3. `latih_model.py` melatih model suhu maksimum, mencetak evaluasinya, dan menyimpan prediksi 2024 ke `data/processed/prediksi/prediksi_suhu.parquet`.

Publikasi ke HuggingFace Datasets (perlu `hf auth login` dengan token Write):

```bash
hf upload Alv5/cuaca-ekstrem-indonesia data/processed . --repo-type dataset
```

Folder `data/raw/` dan `data/processed/` diabaikan oleh `.gitignore`, sehingga data tidak ikut ter-commit.

---

## Cara Dashboard Membaca Data

`src/queries.py` membaca `hf://datasets/Alv5/cuaca-ekstrem-indonesia/cuaca/**/*.parquet` dengan DuckDB. Saat aplikasi mulai, `app.py` menyalin dataset itu sekali ke disk server agar kueri berikutnya cepat. Untuk memakai data lokal, atur environment variable sebelum menjalankan aplikasi (PowerShell):

```powershell
$env:CUACA_PARQUET = "data/processed/cuaca/**/*.parquet"
$env:PREDIKSI_PARQUET = "data/processed/prediksi/prediksi_suhu.parquet"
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

## Data Prediksi Suhu

`prediksi/prediksi_suhu.parquet` berisi hasil model pada data uji 2024: 13.908 baris (366 hari × 38 kota).

| Nama Kolom | Tipe Data | Deskripsi |
|------------|:---------:|-----------|
| `tanggal` | Date | Tanggal yang diprediksi |
| `kode`, `provinsi`, `kota` | Utf8 | Lokasi, sama dengan data cuaca |
| `aktual` | Float64 | Suhu maksimum harian sebenarnya (°C) |
| `prediksi` | Float64 | Suhu maksimum menurut model (°C) |
| `baseline` | Float64 | Suhu maksimum hari sebelumnya (°C), sebagai pembanding |

**Cara model bekerja** (`src/model.py`):
- **Model:** satu `HistGradientBoostingRegressor` dari scikit-learn untuk semua kota.
- **Fitur:** suhu maksimum 1, 2, 3, dan 7 hari sebelumnya; rata-rata 7 dan 30 hari sebelumnya; suhu minimum, hujan, kelembapan, dan angin kemarin; posisi hari dalam setahun; serta lintang dan bujur. Semua fitur cuaca berasal dari hari sebelum tanggal yang diprediksi.
- **Pembagian data:** latih 2020–2023, uji 2024. Pengaturan model dipilih dengan latih 2020–2022 dan validasi 2023, sehingga data uji tidak ikut memengaruhi pilihan.
- **Hemat memori:** model dilatih dari ringkasan harian (sekitar 69 ribu baris) hasil agregasi DuckDB, bukan dari 1,67 juta baris per jam.

| Metrik (data uji 2024) | Model | Baseline |
|------------------------|:-----:|:--------:|
| RMSE | **1,134 °C** | 1,407 °C |
| MAE | **0,874 °C** | 1,042 °C |

RMSE turun 19,4% dari baseline, dan lebih rendah di semua 38 provinsi. Kelemahannya, model cenderung meremehkan hari yang sangat panas.

---

## Batasan Data

- Data adalah **hasil reanalisis** (model yang menggabungkan observasi), bukan pengukuran langsung stasiun BMKG. Satu titik mewakili grid sekitar 9–28 km, sehingga hujan lokal yang sangat sempit cenderung tercatat lebih rendah dari kenyataan.
- Contoh: pada 1 Januari 2020 (banjir besar Jabodetabek), data ini mencatat 73,2 mm/hari untuk titik Jakarta, hanya kategori lebat. Bandingkan dengan data stasiun BMKG saat kejadian tersebut untuk melihat selisihnya.
- Koordinat ibu kota provinsi di `src/lokasi.py` adalah titik perkiraan pusat kota.

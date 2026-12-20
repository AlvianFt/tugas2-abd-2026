# Dashboard Pemantauan Cuaca Ekstrem 38 Provinsi Indonesia

**Tugas 2 Analisis Big Data, kelompok Kotak Bulat**

Dashboard interaktif untuk melihat pola hujan, suhu, dan kejadian cuaca ekstrem di 38 ibu kota provinsi Indonesia sepanjang 2020–2024. Datanya 1.666.224 baris per jam dari Open-Meteo, diolah dengan DuckDB dan Polars, lalu ditampilkan dengan Streamlit dan Plotly.

---

## Tautan Produk Data

- **Live Dashboard (Streamlit Community Cloud):** https://cuaca-ekstrem-indonesia.streamlit.app
- **Dataset Olahan (HuggingFace Datasets):** https://huggingface.co/datasets/Alv5/cuaca-ekstrem-indonesia
- **Video Demo (3–5 Menit):** menyusul

---

## Fitur Dashboard

| Tab | Isi |
|-----|-----|
| **Tren** | Hujan, suhu, kelembapan, atau angin: harian, rata-rata 7/30 hari, atau bulanan; perbandingan sampai 5 provinsi |
| **Ekstrem & Anomali** | Jumlah hari hujan lebat menurut kategori BMKG, heatmap hujan bulan × provinsi, dan box plot suhu dengan hari anomali (IQR) |
| **Peta** | Rata-rata indikator dan jumlah hari hujan ekstrem di 38 ibu kota provinsi |
| **Prediksi Suhu** | Prediksi suhu maksimum esok hari, dibandingkan dengan nilai aktual dan baseline |
| **Tabel** | Data harian sesuai filter, bisa diunduh sebagai CSV |

Filter di sidebar: wilayah, provinsi, rentang tanggal, indikator utama, dan ambang hujan ekstrem.

---

## Anggota Kelompok dan Peran

Identitas lengkap (nama, NIM, akun GitHub, peran) dicantumkan di [`identitas.md`](identitas.md). Setiap anggota memegang **satu peran**, dan peran itulah dasar nilai perorangan (lihat [Penilaian](#penilaian)).

| No | Nama | Peran | Wilayah Kerja Utama |
|:--:|------|-------|---------------------|
| 1 | Alvian Farhat | **Data Backend + Repo & Deploy Maintainer** | `src/`, `tests/`, `scripts/`, `data/README.md`, dataset di HuggingFace Datasets, `.github/`, `Dockerfile`, `requirements.txt`, `README.md`, pengaturan repo dan Streamlit Community Cloud |
| 2 | Alfito Afdhan Nugraha | **Aplikasi Frontend** | `app.py`, `pages/` (jika ada), `.streamlit/config.toml` |

Kelompok 2 orang: salah satu anggota merangkap **Repo & Deploy Maintainer**.

---

## Prasyarat dan Menjalankan Dashboard Secara Lokal

Butuh Python 3.12 (versi yang dipakai CI dan Streamlit Community Cloud) dan koneksi internet, karena data dibaca dari HuggingFace. Tidak perlu API key atau token.

```bash
git clone https://github.com/AlvianFt/tugas2-abd-2026.git
cd tugas2-abd-2026
```

### 1. Menjalankan Langsung dengan Python (Lokal)
```bash
pip install -r requirements.txt
streamlit run app.py
```
Akses dashboard di browser melalui: `http://localhost:8501`

### 2. Menjalankan di Lingkungan Docker (bukti reprodusibilitas)
```bash
docker build -t bigdata-dashboard .
docker run -p 8501:8501 bigdata-dashboard
```

### 3. Menjalankan Test
```bash
pip install pytest
python -m pytest -q
```

Cara membangun ulang dataset dan model dari sumbernya ada di [`data/README.md`](data/README.md).

---

## Arsitektur dan Deploy

```text
Open-Meteo API ──▶ scripts/ (unduh, validasi, Parquet, model) ──▶ HuggingFace Datasets
                                                                        │ hf://
                          app.py (Streamlit, cache) ◀── src/queries.py (DuckDB) ◀──┘

branch fitur ──PR──▶ GitHub Actions (lint + test) ──lolos + review──▶ main ──▶ Streamlit Community Cloud
```

- Setiap merge ke `main` langsung dideploy oleh Streamlit Community Cloud. Cloud membangun environment dari `requirements.txt`, sedangkan `Dockerfile` dipakai untuk menjalankan dashboard secara lokal.
- Workflow `jaga_app_aktif.yml` membuka dashboard setiap 6 jam agar tidak tidur.
- Rancangan lengkap ada di [`docs/architecture.md`](docs/architecture.md), langkah deploy di [`docs/tutorial_deploy.md`](docs/tutorial_deploy.md).

---

## Struktur Folder Repositori

```text
.
├── .github/workflows/
│   ├── lint_check.yml           # CI: compile, lint, test
│   └── jaga_app_aktif.yml       # Cron setiap 6 jam: jaga dashboard tetap aktif
├── .streamlit/config.toml       # Tema dashboard
├── data/README.md               # Sumber, skema, kualitas, dan batasan data
├── docs/                        # Dokumen arsitektur dan tutorial deploy
├── scripts/
│   ├── unduh_openmeteo.py       # Mengunduh data mentah per kota
│   ├── buat_parquet.py          # Validasi dan konversi ke Parquet per tahun
│   └── latih_model.py           # Melatih dan mengevaluasi model suhu
├── src/
│   ├── lokasi.py                # Daftar 38 ibu kota provinsi
│   ├── validasi.py              # Aturan kualitas data
│   ├── queries.py               # Kueri DuckDB berparameter dan transformasi Polars
│   └── model.py                 # Fitur, model, dan metrik prediksi suhu
├── tests/                       # Test otomatis (pytest)
├── app.py                       # Aplikasi Streamlit
├── Dockerfile                   # Menjalankan dashboard secara lokal
├── identitas.md                 # Nama, NIM, akun GitHub, dan peran anggota
└── requirements.txt             # Pustaka Python dengan versi pasti
```

---

## Insight Utama

Semua angka berasal dari data lengkap 2020–2024 di 38 ibu kota provinsi.

1. **Kemarau 2023 paling kering dalam lima tahun.** Rata-rata hujan 30 hari turun sampai 3,1 mm/hari pada Agustus 2023, sedangkan titik terendah 2022 masih 6,9 mm/hari. Kondisi ini bertepatan dengan El Niño 2023. *(Tab Tren)*
2. **Hujan lebat terpusat di beberapa kota.** Jayapura (47 hari), Padang (42 hari), dan Bengkulu (30 hari) menyumbang lebih dari seperempat dari 432 kejadian hujan lebat ke atas. Hujan ekstrem di atas 150 mm/hari hanya 27 kejadian, 6 di antaranya di Jayapura. *(Tab Ekstrem & Anomali, grafik batang)*
3. **Musim hujan tidak datang bersamaan.** Kupang hanya menerima 6–21 mm/bulan pada Mei–September, sedangkan Ambon justru mencapai puncaknya pada Juli (537 mm/bulan). *(Tab Ekstrem & Anomali, heatmap)*
4. **Hari panas tidak biasa menumpuk di 2023 dan 2024.** Dari 686 hari anomali yang lebih panas dari biasanya, 615 hari (sekitar 90%) terjadi pada dua tahun itu, terutama September–Oktober. *(Tab Ekstrem & Anomali, box plot)*
5. **Daerah kering pun bisa mengalami hujan paling ekstrem.** Kupang punya rata-rata hujan terendah (4,3 mm/hari), tetapi juga hujan harian tertinggi: 301,9 mm pada 4 April 2021, saat Siklon Tropis Seroja. *(Tab Peta dan kartu KPI)*
6. **Suhu esok hari bisa diperkirakan lebih baik dari baseline, tetapi belum untuk hari terpanas.** RMSE model 1,13 °C, 19,4% lebih rendah dari baseline 1,41 °C. Pada hari-hari terpanas, prediksinya rata-rata 1,3 °C terlalu rendah. *(Tab Prediksi Suhu)*

---

## Etika Data dan UU PDP

**Apakah ada data pribadi?** Tidak. Dataset hanya berisi waktu, nama dan koordinat ibu kota provinsi, serta nilai cuaca. Tidak ada data yang mengidentifikasi seseorang, baik data pribadi umum maupun spesifik seperti yang diatur UU No. 27 Tahun 2022 tentang Pelindungan Data Pribadi. Koordinatnya adalah titik pusat kota, bukan lokasi orang atau rumah.

**Risiko yang mungkin muncul dan cara menguranginya:**

| Risiko | Cara mengurangi |
|--------|-----------------|
| Data dianggap pengukuran resmi, padahal hasil reanalisis | Catatan di bagian bawah dashboard: bukan pengukuran langsung stasiun BMKG |
| Satu titik ibu kota dianggap mewakili seluruh provinsi | Dijelaskan di dashboard dan di batasan data pada `data/README.md` |
| Prediksi dipakai sebagai peringatan dini | Kelemahan model pada hari terpanas ditulis di tab Prediksi. Untuk keputusan keselamatan, gunakan informasi resmi BMKG |
| Daerah tertentu dicap berbahaya dari angka saja | Narasi menjelaskan konteks, dan data lima tahun tidak dipakai untuk menyimpulkan tren iklim |
| Data pengunjung dashboard | Aplikasi tidak meminta login atau data diri, dan statistik penggunaan Streamlit dinonaktifkan di `.streamlit/config.toml` |

**Lisensi dan keamanan.** Data Open-Meteo berlisensi CC BY 4.0, dan sumbernya dicantumkan di dashboard, dataset, serta dokumentasi. Dataset bersifat publik, jadi aplikasi tidak memerlukan token, dan tidak ada token atau kata sandi yang disimpan di repositori.

---

## Pernyataan Penggunaan AI (AI Disclosure Statement)

- **Apakah menggunakan AI (ChatGPT / Claude / GitHub Copilot / LLM lain)?** Ya
- **Alat yang digunakan:** Claude (Claude Code), sebagai alat pendukung
- **Yang dikerjakan tim:** menentukan topik, sumber data, pembagian peran, dan rencana pengerjaan; mengelola repositori dan branch protection; me-review dan me-merge pull request; mempublikasikan dataset di HuggingFace; serta men-deploy dashboard.
- **Komponen yang dibantu AI:** penulisan kode, pengujian, dan penyusunan dokumentasi.
- **Komitmen Tim:** Seluruh anggota tim memahami sepenuhnya kode yang diserahkan dan bertanggung jawab penuh atas integritas serta fungsionalitas aplikasi saat evaluasi/presentasi.

---

# Ketentuan Tugas dari Dosen

Bagian di bawah ini berasal dari template [`UMM-GURU/tugas2-abd-2026`](https://github.com/UMM-GURU/tugas2-abd-2026) dan dipertahankan sebagai acuan.

## Informasi Umum

| Parameter | Keterangan |
|-----------|------------|
| **Tipe Tugas** | Kelompok (2–3 Mahasiswa) |
| **Diumumkan** | Pertemuan 8 (Phase 1); repositori dibagikan Pertemuan 9 |
| **Platform Pengumpulan** | GitHub (fork dari [`UMM-GURU/tugas2-abd-2026`](https://github.com/UMM-GURU/tugas2-abd-2026)) & Streamlit Community Cloud |
| **Bobot Penilaian** | 30% dari Nilai Akhir Mata Kuliah (Sub-CPMK 3 dan 4) |
| **Deadline Final** | Minggu 14 |

---

## Jenis Data

- Data **tabular** (CSV/Parquet), minimal >1 juta baris atau >500 MB, dengan kolom waktu dan kategori/wilayah.
- Data **teks** (ulasan, tweet, berita) boleh, asalkan tiap baris punya metadata (waktu, kategori/wilayah) dan dihitung per dokumen.
- Pemrosesan NLP (sentimen, topik, kata kunci) dilakukan **offline**; dashboard hanya membaca hasilnya dalam Parquet.
- Korpus teks murni tanpa metadata **tidak diterima**.

---

## Tahapan Milestone Pengerjaan (Incremental Milestones)

| Fase | Diberikan | Target Check-in | Deliverable Utama |
|------|:---------:|:---------------:|-------------------|
| **Phase 1: Pitch dan Architecture** | Pertemuan 8 | Pertemuan 10 | Pembentukan tim, fork repositori dan pengisian `identitas.md`, pengajuan proposal topik dan skema arsitektur data di `docs/architecture.md`. |
| **Phase 2: Data Pipeline dan Query Engine** | Pertemuan 10 | Pertemuan 11 | Integrasi DuckDB/Polars backend, skrip ekstraksi data dan caching efisien siap dihubungkan ke Streamlit. |
| **Phase 3: Streamlit UI dan Deploy** | Pertemuan 11 | Pertemuan 12 | Prototype dashboard live di Streamlit Community Cloud, CI hijau di GitHub Actions, pengujian interaktivitas widget dan chart Plotly. |
| **Final Release dan Presentasi** | Pertemuan 12 | Minggu 14 | Final deployment production, video demo 3–5 menit, penyelesaian laporan `README.md`. Presentasi tim bergiliran mulai Minggu 12/13, selesai paling lambat Minggu 14. |

---

## Penilaian

Tugas 2 menghasilkan **dua nilai per mahasiswa**: **Sub-CPMK 3** (analitik skala besar, model, dan evaluasi) dan **Sub-CPMK 4** (data app, deployment, Docker, dan etika data). Setiap nilai dihitung dari tiga komponen:

| Komponen | Bobot | Dinilai dari |
|----------|:-----:|--------------|
| **Produk tim** | 40% | Sama untuk semua anggota |
| **Peran perorangan** | 50% | Rubrik sesuai peran di `identitas.md`, hanya dari commit dan PR milik sendiri |
| **Pemahaman perorangan** | 10% | Tanya jawab saat presentasi tentang bagian yang dikerjakan sendiri |

Setiap kriteria dimulai dari 100 dan dikurangi dengan alasan tertulis, seperti Tugas 1. Bobot di tabel berikut adalah bobot di dalam Sub-CPMK yang sama.

### Produk Tim (40%)

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Skala data | 3 | 50% | Dataset > 1 juta baris atau > 500 MB, terverifikasi lewat tautan HF Datasets |
| Relevansi & insight | 3 | 50% | `docs/architecture.md` terisi; minimal 5 butir di bagian **Insight Utama** |
| Dashboard live & berfungsi | 4 | 40% | URL `*.streamlit.app` di README bisa dibuka; semua filter dan grafik berjalan saat demo |
| Video demo & presentasi | 4 | 35% | Video 3–5 menit (tautan di README); presentasi tim runtut dan tepat waktu |
| Etika data & UU PDP | 4 | 25% | Bagian **Etika Data dan UU PDP** di README: risiko data pribadi dan cara melindunginya |

### Rubrik Peran (50%)

Bukti diambil dari **commit dan pull request akun GitHub Anda sendiri**: baris yang Anda tulis (dilihat dengan `git blame`) di wilayah peran Anda. Pekerjaan anggota lain di wilayah peran Anda tidak dihitung untuk Anda; membantu peran lain boleh, tetapi tidak menggantikan pekerjaan di peran sendiri.

**Data Backend** — wilayah: `src/`, `tests/`, `scripts/`, `notebooks/`, `data/README.md`

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Pipeline data skala besar | 3 | 40% | Skrip unduh dan pembersihan yang bisa dijalankan ulang; DuckDB/Polars (bukan Pandas); pemrosesan out-of-core; output Parquet; data besar tidak di-commit |
| Analitik lanjutan & evaluasi model | 3 | 35% | Minimal satu analitik lanjutan (ML, NLP/sentimen, forecasting, clustering, atau deteksi anomali) dengan data latih/uji, metrik evaluasi (F1, RMSE, AUC, dll.), dan strategi hemat memori |
| Kualitas data & test | 3 | 25% | Aturan validasi dan penanganan null/duplikat; minimal 3 test sendiri di `tests/` |
| Query engine untuk dashboard | 4 | 60% | `src/queries.py` dipakai `app.py`: kueri berparameter (`?`), agregasi di DuckDB, data dibaca dari HF Datasets (`hf://`) |
| Dokumentasi & publikasi data | 4 | 40% | `data/README.md` diisi sendiri; Parquet olahan dipublikasikan di HuggingFace Datasets |

**Aplikasi Frontend** — wilayah: `app.py`, `pages/`, `.streamlit/config.toml`

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Analisis & narasi insight | 3 | 100% | Minimal 5 narasi insight di dashboard yang menjelaskan grafik dan hasil model |
| Interaktivitas | 4 | 30% | Minimal 3 widget filter; hasil kosong ditangani dengan pesan, bukan error |
| Visualisasi | 4 | 35% | Minimal 6 grafik Plotly/Altair, minimal 3 jenis, dengan judul dan label sumbu |
| Performa & caching | 4 | 20% | `@st.cache_data`/`@st.cache_resource`; data mentah tidak dibaca langsung di aplikasi |
| Tata letak & KPI | 4 | 15% | Kartu KPI (`st.metric`), tab/kolom, filter di sidebar |

**Repo & Deploy Maintainer** — wilayah: `.github/`, `Dockerfile`, `requirements.txt`, `packages.txt`, `README.md`

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Reprodusibilitas & pengujian otomatis | 3 | 100% | `requirements.txt` dengan versi; CI menjalankan `pytest` dan hijau di `main`; README menjelaskan cara menjalankan |
| Alur kerja Git & pull request | 4 | 35% | Branch protection + status check wajib di `main`; minimal 5 PR di-merge, mayoritas di-review anggota lain; pesan commit bermakna |
| Deploy & Docker | 4 | 40% | Aplikasi live dari `main` di Streamlit Community Cloud; tidak ada token/rahasia di repo; `Dockerfile` menjalankan Streamlit |
| Dokumentasi & rilis | 4 | 25% | README tanpa isian template, AI disclosure terisi, rilis/tag `v1.0` |

Kelompok 2 orang: anggota yang merangkap Maintainer dinilai dengan rata-rata rubrik kedua perannya. Mahasiswa yang mengerjakan sendiri memegang ketiga peran.

### Aturan Kontribusi

- Anggota **tanpa commit sendiri** di wilayah perannya mendapat nilai peran 0.
- Kerjakan bertahap: commit sendiri yang hanya tersebar di kurang dari 3 hari mengurangi nilai peran 10 poin.
- Akun GitHub di `identitas.md` harus sama dengan akun yang dipakai untuk commit, karena kontribusi dihitung dari riwayat commit. Pastikan email commit terhubung ke akun GitHub (*Settings → Emails*).
- Baris `identitas.md` yang belum diisi nama dan NIM mengurangi 10 poin di tiap Sub-CPMK.

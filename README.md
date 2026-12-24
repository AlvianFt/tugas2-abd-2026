# Tugas 2: Data Product — Dashboard Analitik Interaktif

**Dashboard Pemantauan Cuaca Ekstrem 38 Provinsi Indonesia, kelompok Kotak Bulat**

Dashboard interaktif untuk melihat pola hujan, suhu, dan kejadian cuaca ekstrem di 38 ibu kota provinsi Indonesia sepanjang 2020–2024. Datanya 1.666.224 baris per jam dari Open-Meteo, diolah dengan DuckDB dan Polars, lalu ditampilkan dengan Streamlit dan Plotly.

**Fitur dashboard:**

| Tab | Isi |
|-----|-----|
| **Tren** | Hujan, suhu, kelembapan, atau angin: harian, rata-rata 7/30 hari, atau bulanan; perbandingan sampai 5 provinsi |
| **Ekstrem & Anomali** | Jumlah hari hujan lebat menurut kategori BMKG, heatmap hujan bulan × provinsi, dan box plot suhu dengan hari anomali (IQR) |
| **Peta** | Rata-rata indikator dan jumlah hari hujan ekstrem di 38 ibu kota provinsi |
| **Prediksi Suhu** | Prediksi suhu maksimum esok hari, dibandingkan dengan nilai aktual dan baseline |
| **Tabel** | Data harian sesuai filter, bisa diunduh sebagai CSV |

Filter di sidebar: wilayah, provinsi, rentang tanggal, indikator utama, dan ambang hujan ekstrem.

---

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
| **Final Release dan Presentasi** | Pertemuan 12 | Minggu 14 | Final deployment production, video presentasi 3–4 menit, penyelesaian laporan `README.md`. Tautan video dan dashboard di README paling lambat Minggu 14 (lihat **Video Presentasi**). Tidak ada presentasi di kelas. |

---

## Persiapan GitHub

### 1. Fork Repositori Tugas (oleh satu anggota)

Anggota yang berperan **Repo & Deploy Maintainer** melakukan fork repositori berikut ke akun GitHub-nya. Di repo milik akun pribadi, hanya pemilik yang bisa mengatur *Settings* (branch protection, GitHub Actions), jadi pemilik fork sebaiknya sekaligus Maintainer:

https://github.com/UMM-GURU/tugas2-abd-2026

1. Login ke GitHub dan buka repositori di atas.
2. Klik tombol **Fork** di pojok kanan atas.
3. Hasil fork akan berada di `https://github.com/AlvianFt/tugas2-abd-2026`.

### 2. Tambahkan Anggota Lain sebagai Collaborator

Pada repositori hasil fork, buka **Settings → Collaborators → Add people**, lalu undang akun GitHub anggota lain. Setiap anggota wajib menerima undangan tersebut agar dapat melakukan push.

### 3. Clone Repositori

Setiap anggota melakukan clone repositori hasil fork milik ketua:

```bash
git clone https://github.com/AlvianFt/tugas2-abd-2026.git
cd tugas2-abd-2026
```

### 4. Isi `identitas.md`

Isi nama, NIM, dan akun GitHub seluruh anggota pada file [`identitas.md`](identitas.md), lalu commit dan push sebagai commit pertama kelompok:

```bash
git add identitas.md
git commit -m "Isi identitas kelompok"
git push origin main
```

Kontribusi setiap anggota dinilai dari riwayat commit, jadi pastikan akun GitHub yang dicantumkan sama dengan akun yang digunakan untuk commit.

---

## Anggota Kelompok dan Peran

Identitas lengkap (nama, NIM, akun GitHub, peran) dicantumkan di [`identitas.md`](identitas.md). Setiap anggota memegang **satu peran**, dan peran itulah dasar nilai perorangan (lihat [Penilaian](#penilaian)).

| No | Nama | Peran | Wilayah Kerja Utama |
|:--:|------|-------|---------------------|
| 1 | Alvian Farhat | **Data Backend + Repo & Deploy Maintainer** | `src/`, `tests/`, `scripts/`, `data/README.md`, dataset di HuggingFace Datasets, `.github/`, `Dockerfile`, `requirements.txt`, `README.md`, pengaturan repo dan Streamlit Community Cloud |
| 2 | Alfito Afdhan Nugraha | **Aplikasi Frontend** | `app.py`, `.streamlit/config.toml`, `aset/` |

Kelompok 2 orang: salah satu anggota merangkap **Repo & Deploy Maintainer**.

---

## Tautan Produk Data

- **Live Dashboard (Streamlit Community Cloud):** https://cuaca-ekstrem-indonesia.streamlit.app
- **Dataset Olahan (HuggingFace Datasets):** https://huggingface.co/datasets/Alv5/cuaca-ekstrem-indonesia
- **Video Presentasi (3–4 Menit):** https://www.youtube.com/watch?v=ZEuTcjNswFk

---

## Prasyarat dan Menjalankan Dashboard Secara Lokal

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

Butuh Python 3.12 (versi yang dipakai CI dan Streamlit Community Cloud) dan koneksi internet, karena data dibaca dari HuggingFace. Tidak perlu API key atau token. Test dijalankan dengan:

```bash
pip install pytest
python -m pytest -q
```

Cara membangun ulang dataset dan model dari sumbernya ada di [`data/README.md`](data/README.md).

---

## Deploy dan CI/CD

Langkah lengkap ada di **[`docs/tutorial_deploy.md`](docs/tutorial_deploy.md)**. Ringkasnya:

```text
branch fitur ──PR──▶ GitHub Actions (lint + test) ──lolos + review──▶ merge ke main ──▶ Streamlit Community Cloud deploy otomatis
                                                                                          │
                                         dataset olahan (Parquet) di HuggingFace Datasets ┘  dibaca lewat hf://
```

Streamlit Community Cloud **tidak memakai Docker**: environment dibangun dari `requirements.txt` (dan `packages.txt` untuk paket sistem). `Dockerfile` tetap dipertahankan untuk menjalankan dashboard secara lokal dan dinilai sebagai bukti reprodusibilitas.

Alur data proyek ini:

```text
Open-Meteo API ──▶ scripts/ (unduh, validasi, Parquet, model) ──▶ HuggingFace Datasets
                                                                        │ hf://
                          app.py (Streamlit, cache) ◀── src/queries.py (DuckDB) ◀──┘
```

- Workflow `jaga_app_aktif.yml` membuka dashboard setiap 6 jam agar tidak tidur.
- Rancangan lengkap ada di [`docs/architecture.md`](docs/architecture.md).

---

## Struktur Folder Repositori

```text
.
├── .github/
│   ├── scripts/
│   │   └── bangunkan_app.py     # Membuka dashboard agar tidak tidur (dipakai jaga_app_aktif.yml)
│   └── workflows/
│       ├── lint_check.yml       # CI GitHub Actions: compile, lint, test
│       └── jaga_app_aktif.yml   # Cron setiap 6 jam: jaga dashboard Streamlit tetap aktif
├── .streamlit/
│   └── config.toml              # Tema dashboard
├── aset/
│   └── peta_indonesia.json      # Bentuk pulau untuk peta di bagian atas dashboard
├── data/
│   └── README.md                # Petunjuk pengunduhan dataset besar
├── docs/
│   ├── architecture.md          # Dokumen Pitch & Arsitektur Data Product (Phase 1)
│   └── tutorial_deploy.md       # Tutorial deploy & CI/CD (Phase 3)
├── scripts/
│   ├── unduh_openmeteo.py       # Mengunduh data mentah per kota
│   ├── buat_parquet.py          # Validasi dan konversi ke Parquet per tahun
│   └── latih_model.py           # Melatih dan mengevaluasi model suhu
├── src/
│   ├── lokasi.py                # Daftar 38 ibu kota provinsi
│   ├── validasi.py              # Aturan kualitas data
│   ├── model.py                 # Fitur, model, dan metrik prediksi suhu
│   └── queries.py               # Modul kueri DuckDB dan transformasi Polars
├── tests/
│   ├── test_model.py            # Test model prediksi suhu
│   ├── test_validasi.py         # Test aturan kualitas data
│   └── test_queries.py          # Test otomatis (pytest), dijalankan CI
├── app.py                       # Skrip utama aplikasi Streamlit
├── Dockerfile                   # Container untuk menjalankan lokal (bukan untuk deploy)
├── identitas.md                 # Nama, NIM, akun GitHub, dan peran anggota
├── requirements.txt             # Daftar pustaka Python (juga dipakai Streamlit Community Cloud)
└── README.md                    # Laporan utama proyek tim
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

## Penilaian

Tugas 2 menghasilkan **dua nilai per mahasiswa**: **Sub-CPMK 3** (analitik skala besar, model, dan evaluasi) dan **Sub-CPMK 4** (data app, deployment, Docker, dan etika data). Setiap nilai dihitung dari tiga komponen:

| Komponen | Bobot | Dinilai dari |
|----------|:-----:|--------------|
| **Produk tim** | 40% | Sama untuk semua anggota |
| **Peran perorangan** | 50% | Rubrik sesuai peran di `identitas.md`, hanya dari commit dan PR milik sendiri |
| **Pemahaman perorangan** | 10% | Penjelasan Anda sendiri di video tentang bagian yang Anda kerjakan |

Setiap kriteria dimulai dari 100 dan dikurangi dengan alasan tertulis, seperti Tugas 1. Bobot di tabel berikut adalah bobot di dalam Sub-CPMK yang sama.

### Produk Tim (40%)

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Skala data | 3 | 50% | Dataset > 1 juta baris atau > 500 MB, terverifikasi lewat tautan HF Datasets |
| Relevansi & insight | 3 | 50% | `docs/architecture.md` terisi; minimal 5 butir di bagian **Insight Utama** |
| Dashboard live & berfungsi | 4 | 40% | URL `*.streamlit.app` di README bisa dibuka; semua filter dan grafik berjalan saat dicoba dosen di masa penilaian |
| Video presentasi & demo | 4 | 35% | Video 3–4 menit sesuai isi wajib di bagian **Video Presentasi** di bawah |
| Etika data & UU PDP | 4 | 25% | Bagian **Etika Data dan UU PDP** di README: risiko data pribadi dan cara melindunginya |

### Video Presentasi

Presentasi kelompok **seluruhnya berupa video rekaman** berdurasi **3–4 menit**; tidak ada presentasi di kelas. Unggah ke YouTube (boleh *unlisted*) atau Google Drive yang bisa dibuka siapa saja, lalu cantumkan tautannya di **Tautan Produk Data**. Setiap anggota **tampil dan bersuara** menjelaskan bagian perannya sendiri; penjelasan ini menjadi nilai **Pemahaman perorangan** (anggota yang tidak tampil mendapat 0).

| Perkiraan waktu | Segmen | Penyaji | Wajib terlihat |
|---|---|---|---|
| 0:00–0:20 | Pembuka | bebas | Kelompok dan anggota, pertanyaan bisnis, sumber dan skala data (jumlah baris, ukuran) |
| 0:20–1:00 | Pipeline data | Data Backend | Alur data mentah → Parquet → HF Datasets, contoh query DuckDB, model dan metrik evaluasi (jika ada) |
| 1:00–2:30 | Demo dashboard | Aplikasi Frontend | Dibuka dari URL `*.streamlit.app` (bukan localhost), memakai filter, KPI dan grafik, **2–3 insight utama beserta angkanya** |
| 2:30–3:10 | Repo dan deploy | Maintainer | PR yang di-review, CI hijau, proteksi `main`, redeploy otomatis setelah merge, cron keep-alive, rilis `v1.0` |
| 3:10–3:40 | Etika dan penutup | bebas | Risiko data pribadi dan UU PDP, keterbatasan analisis, kesimpulan |

Nilai video dimulai dari 100 dan dikurangi:

| Temuan | Pengurangan |
|---|---|
| Durasi di luar 3:00–4:15 | −10 |
| Segmen wajib tidak ada | −10 per segmen |
| Demo dari localhost, bukan URL Streamlit Cloud | −15 |
| Insight hanya membaca grafik, tanpa angka dan maknanya | −10 |
| Suara atau tampilan tidak jelas | −5 |
| Tautan tidak ada atau tidak bisa dibuka | nilai video 0 |

Kelompok dengan anggota kurang dari tiga tetap menyajikan semua segmen.

**Dashboard harus tetap live** sampai nilai diumumkan: dosen membuka URL dan mencoba filter serta grafik sendiri (Langkah 8 tutorial menjaga aplikasi tidak tidur).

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

---

## Pernyataan Penggunaan AI (AI Disclosure Statement)

Wajib diisi oleh seluruh kelompok:
- **Apakah menggunakan AI (ChatGPT / Claude / GitHub Copilot / LLM lain)?** Ya
- **Jika Ya, sebutkan alat yang digunakan:** Claude (Claude Code), sebagai alat pendukung
- **Yang dikerjakan tim:** menentukan topik, sumber data, pembagian peran, dan rencana pengerjaan, mengelola repositori dan branch protection, me-review dan me-merge pull request, mempublikasikan dataset di HuggingFace, men-deploy dashboard, revisi desain, serta tampil dan menjelaskan bagian masing-masing di video.
- **Komponen mana yang dibantu AI:** perbaikan kode, mereferensikan desain tampilan dashboard, dan pengujian dashboard.
- **Komitmen Tim:** Seluruh anggota tim memahami sepenuhnya kode yang diserahkan dan bertanggung jawab penuh atas integritas serta fungsionalitas aplikasi saat evaluasi/presentasi.

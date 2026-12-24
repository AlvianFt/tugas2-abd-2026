# Dokumen Arsitektur & Pitch Proposal Produk Data (Phase 1)

**Mata Kuliah:** Analisis Big Data  
**Target Check-in:** Pertemuan 10 (Diumumkan Pertemuan 8, repositori dibagikan Pertemuan 9)  
**Nama Tim:** Kotak Bulat  
**Topik / Judul Produk Data:** Dashboard Pemantauan Cuaca Ekstrem 38 Provinsi Indonesia (2020–2024)  

---

## 1. Problem Statement & Sasaran Pengguna (The Pitch)

### 1.1 Latar Belakang Masalah
Indonesia sering mengalami kejadian cuaca ekstrem seperti hujan sangat lebat yang memicu banjir dan longsor, serta periode suhu panas yang berkepanjangan. Data cuaca historis sebenarnya tersedia, tetapi berbentuk deret waktu per jam yang sangat panjang: untuk 38 ibu kota provinsi selama 5 tahun saja terdapat lebih dari 1,6 juta baris. Data sebesar ini sulit dibaca dalam bentuk tabel atau laporan statis.

Dashboard interaktif dibutuhkan agar pengguna dapat:
- membandingkan pola cuaca antarprovinsi dalam satu tampilan,
- melihat kapan dan di mana kejadian ekstrem paling sering terjadi,
- memfilter wilayah, rentang waktu, dan jenis variabel sesuai kebutuhan analisis.

### 1.2 Target Pengguna (Target Audience)
- **BPBD dan pemangku kebijakan kebencanaan daerah:** mengetahui bulan dan wilayah yang paling rawan hujan ekstrem untuk perencanaan kesiapsiagaan.
- **Dinas pertanian dan penyuluh:** memahami pola musim hujan dan kemarau untuk penjadwalan tanam.
- **Peneliti, mahasiswa, dan masyarakat umum:** mengeksplorasi tren iklim lokal tanpa harus mengolah data mentah.

### 1.3 Nilai Tambah & Wawasan Utama
Setelah menggunakan dashboard, pengguna dapat menjawab pertanyaan seperti:
- Provinsi mana yang paling sering mengalami hujan sangat lebat dan ekstrem?
- Pada bulan apa puncak hujan ekstrem terjadi di tiap wilayah?
- Apakah frekuensi hari panas atau hujan ekstrem meningkat dari 2020 ke 2024?
- Pada jam berapa hujan lebat paling sering terjadi (pola diurnal)?
- Hari-hari mana saja yang tergolong anomali dibanding kondisi normal di kota tersebut?
- Seberapa akurat suhu maksimum esok hari bisa diperkirakan dari data hari-hari sebelumnya?

---

## 2. Sumber Dataset & Skala Data

| Parameter | Keterangan |
|-----------|------------|
| **Nama Dataset** | Open-Meteo Historical Weather API (reanalisis ERA5 / ERA5-Land / ECMWF IFS) |
| **Sumber Resmi** | https://open-meteo.com/en/docs/historical-weather-api |
| **Format Awal** | JSON API, disimpan sebagai Parquet setelah ekstraksi |
| **Ukuran Data** | 43.848 baris per jam per kota (sudah diuji untuk Jakarta, 2020–2024) × 38 ibu kota provinsi = **1.666.224 baris** (>1 juta baris) |
| **Dimensi Waktu / Temporal** | 1 Januari 2020 – 31 Desember 2024, frekuensi **per jam** |
| **Fitur / Kolom Kunci** | `waktu`, `provinsi`, `kota`, `latitude`, `longitude`, `suhu_c` (`temperature_2m`), `curah_hujan_mm` (`precipitation`), `kelembapan_pct` (`relative_humidity_2m`), `kecepatan_angin_kmh` (`wind_speed_10m`) |

**Lisensi dan ketentuan penggunaan:**
- Data dilisensikan **CC BY 4.0**, sehingga sumber wajib dicantumkan di dashboard dan laporan: Open-Meteo dan Copernicus Climate Change Service (ERA5).
- API gratis diperbolehkan untuk penggunaan pendidikan dan non-komersial, dengan batas kurang dari 600 panggilan per menit, 5.000 per jam, dan 10.000 per hari.

**Batasan data:** Data ini adalah hasil reanalisis (model yang menggabungkan observasi), bukan pengukuran langsung stasiun BMKG. Nilai pada satu titik koordinat mewakili area grid sekitar 9–28 km (ECMWF IFS 9 km, ERA5-Land 0,1°, ERA5 0,25°), sehingga hujan lokal yang sangat sempit dapat tercatat lebih rendah dari kenyataan.

---

## 3. Diagram Arsitektur Data & Aliran Informasi

```mermaid
flowchart TD
    A[Open-Meteo Historical Weather API<br/>JSON per kota, per jam] -->|scripts/: unduh 38 kota + jeda antar request| B[Data mentah<br/>data/raw/*.json]
    B -->|Validasi + normalisasi kolom| C[Parquet terpartisi<br/>data/processed/cuaca/tahun=YYYY/]
    C -->|Unggah hasil olahan| H[HuggingFace Datasets]
    C -->|Latih & evaluasi model| M[Prediksi suhu maks H+1<br/>Parquet hasil prediksi]
    M --> H
    H -->|read_parquet hf://| D[DuckDB In-Process Engine<br/>src/queries.py: kueri berparameter]
    C -.->|Pengembangan lokal| D
    D -->|Hasil agregat ringkas| E[Polars<br/>moving average, anomali, pivot]
    E --> F[Streamlit Caching Layer di app.py<br/>@st.cache_resource + @st.cache_data]
    F --> G[UI Streamlit: filter sidebar<br/>+ KPI + chart Plotly + peta + narasi insight]
    G --> I[Streamlit Community Cloud Live Web App]
```

**Alasan desain penyimpanan:** File `*.parquet` diabaikan oleh `.gitignore`, sehingga data olahan tidak disimpan di GitHub. Data Parquet (data cuaca dan hasil prediksi) dipublikasikan di HuggingFace Datasets dan dibaca DuckDB langsung lewat `hf://` saat aplikasi berjalan di Streamlit Community Cloud. Aplikasi tidak memanggil API Open-Meteo secara langsung, agar dashboard tetap cepat dan tidak terkena batas request.

---

## 4. Rencana Pemrosesan Data & Strategi Caching

### 4.1 Peran DuckDB (SQL Engine)
- **Pembacaan data:** membaca langsung folder Parquet terpartisi per tahun dari HuggingFace Datasets (`read_parquet('hf://datasets/Alv5/cuaca-ekstrem-indonesia/cuaca/**/*.parquet', hive_partitioning = true)`), atau dari `data/processed/` saat pengembangan lokal. Filter tahun hanya membaca partisi yang dibutuhkan.
- **Kueri berparameter:** semua nilai filter dashboard (provinsi, rentang tanggal) dikirim sebagai parameter `?`, tidak disisipkan langsung ke teks SQL.
- **Operasi analitik berat yang didelegasikan ke DuckDB:**
  - Agregasi per jam → harian: total curah hujan harian, suhu rata-rata/maksimum/minimum harian.
  - Agregasi harian → bulanan dan per provinsi.
  - Klasifikasi intensitas hujan harian dengan `CASE WHEN` mengikuti BMKG: **lebat** 50–100 mm/hari dan **sangat lebat** >100 mm/hari ([Buletin Hujan Bulanan BMKG, Maret 2021](https://iklim.bmkg.go.id/publikasi-klimat/ftp/buletin/2021/Buletin_Hujan_Bulanan_Edisi_Maret2021.pdf)), serta **ekstrem** >150 mm/hari ([Siaran Pers BMKG](https://www.bmkg.go.id/siaran-pers/puncak-musim-hujan-di-depan-mata-bmkg-ingatkan-kesiapsiagaan-hadapi-cuaca-ekstrem)). Dengan demikian kelas yang dipakai: lebat (50–100), sangat lebat (100–150), dan ekstrem (>150).
  - Peringkat provinsi berdasarkan jumlah hari hujan ekstrem menggunakan window function `RANK() OVER (...)`.
  - Pola diurnal: rata-rata curah hujan per jam dalam sehari (`EXTRACT(hour FROM waktu)`).

### 4.2 Peran Polars (Transformasi Data)
- **Moving average** 7 dan 30 hari untuk suhu dan curah hujan, dihitung per kota.
- **Deteksi anomali** suhu harian per kota dengan metode IQR, dihitung terpisah per kota agar ambang menyesuaikan iklim lokal.
- **Hari panas ekstrem:** hari dengan suhu maksimum di atas persentil ke-95 kota tersebut.
- **Pivoting** data bulanan per provinsi untuk heatmap bulan × provinsi.
- **Fitur lag** (suhu maksimum 1, 2, 3, dan 7 hari sebelumnya, rata-rata bergerak, bulan) sebagai masukan model di bagian 4.3.

### 4.3 Analitik Lanjutan: Prediksi Suhu Maksimum Harian H+1
- **Tujuan:** memperkirakan suhu maksimum esok hari di tiap ibu kota provinsi sebagai dasar peringatan hari panas.
- **Data:** agregat harian hasil DuckDB (sekitar 69 ribu baris: 38 kota × 1.827 hari), bukan data per jam, agar pelatihan hemat memori.
- **Pembagian latih/uji berbasis waktu:** data **2020–2023 untuk latih**, data **2024 untuk uji**, sehingga model tidak "melihat masa depan".
- **Model:** regresi dengan scikit-learn (misalnya Gradient Boosting), dibandingkan dengan **baseline persistensi** (suhu besok = suhu hari ini).
- **Metrik evaluasi:** **RMSE** dan **MAE** pada data uji, keseluruhan dan per provinsi.
- **Keluaran:** Parquet berisi tanggal, kota, nilai aktual, dan prediksi, dipublikasikan bersama data cuaca dan ditampilkan di dashboard.

### 4.4 Kualitas Data
- Validasi setelah ekstraksi: jumlah baris per kota harus 43.848, tidak ada duplikat pasangan (`kode`, `waktu`), nilai null dihitung dan dilaporkan, serta nilai di luar rentang wajar (misalnya curah hujan negatif atau suhu di luar −10–50 °C) ditandai.
- Aturan validasi diuji otomatis dengan `pytest` di `tests/` dan dijalankan GitHub Actions pada setiap pull request.

### 4.5 Strategi Optimasi Memori & Caching Streamlit
- Streamlit Community Cloud gratis hanya menyediakan memori sekitar 1 GB untuk satu aplikasi. Data mentah per jam (1,6 juta baris) **tidak** dimuat ke memori Streamlit atau `st.session_state`. DuckDB mengagregasi lebih dulu, lalu hanya hasil ringkas (ratusan sampai puluhan ribu baris) yang dikirim ke Polars dan chart.
- Di `app.py`, fungsi pemanggil kueri dibungkus `@st.cache_data` dengan parameter filter (provinsi, rentang tanggal, variabel) sebagai kunci cache, sehingga kombinasi filter yang sama tidak dihitung ulang.
- Koneksi DuckDB dibuat satu kali dengan `@st.cache_resource`.
- Hanya kolom yang dibutuhkan yang dibaca dari Parquet (column pruning), dan filter tanggal ditulis di klausa `WHERE` agar DuckDB bisa melewati partisi yang tidak relevan.

---

## 5. Rencana Tampilan Dashboard (Wireframe & Fitur UI)

1. **Header & Key Metrics KPI (`st.metric`):**
   - Total hari hujan ekstrem (>150 mm/hari) pada filter terpilih.
   - Curah hujan harian tertinggi beserta kota dan tanggalnya.
   - Suhu maksimum tertinggi beserta kota dan tanggalnya.
   - Perubahan jumlah hari hujan lebat dibanding tahun sebelumnya (dalam persen).
2. **Filter Interaktif (Sidebar), minimal 3 widget:**
   - Pilihan provinsi (multiselect).
   - Slider rentang tanggal (2020–2024).
   - Pilihan variabel: suhu, curah hujan, kelembapan, atau kecepatan angin.
   - Pilihan agregasi waktu: harian, mingguan, atau bulanan.
   - Jika kombinasi filter tidak menghasilkan data, tampilkan pesan informatif, bukan error.
3. **Panel Visualisasi Utama (minimal 6 grafik dari minimal 3 jenis, semuanya berjudul dan berlabel sumbu):**
   - **Tab 1 — Tren Temporal:** line chart dengan range slider dan moving average 7/30 hari, perbandingan beberapa provinsi.
   - **Tab 2 — Kejadian Ekstrem & Anomali:** bar chart jumlah hari per kategori intensitas hujan, heatmap bulan × provinsi, box plot suhu dengan titik anomali.
   - **Tab 3 — Peta Spasial:** scatter map 38 ibu kota provinsi, ukuran dan warna titik menunjukkan curah hujan atau jumlah hari ekstrem.
   - **Tab 4 — Prediksi Suhu:** line chart prediksi vs aktual 2024 dan bar chart RMSE model vs baseline per provinsi.
   - **Tab 5 — Tabel Data Detail:** cuplikan data harian terfilter dengan tombol download ringkasan CSV.
4. **Narasi insight:** minimal 5 paragraf singkat di dashboard yang menjelaskan grafik dan hasil model.
5. **Footer:** atribusi sumber data (Open-Meteo, Copernicus ERA5, lisensi CC BY 4.0) dan catatan batasan data reanalisis.

---

## 6. Pembagian Tugas & Tanggung Jawab Anggota Tim

Setiap anggota memegang satu peran, dan nilai perorangan dihitung dari rubrik peran tersebut (lihat bagian **Penilaian** di `README.md`).

| Anggota Tim | Peran | Tanggung Jawab Utama di Phase 1 - 4 |
|-------------|-------|-------------------------------------|
| Alvian Farhat (@AlvianFt) | Data Backend + Repo & Deploy Maintainer | Skrip unduh dan validasi data Open-Meteo, Parquet di HuggingFace Datasets, `src/queries.py` (kueri berparameter DuckDB dan transformasi Polars), model prediksi suhu dan evaluasinya, test di `tests/`, `data/README.md`; branch protection dan review PR, GitHub Actions, `requirements.txt`, Dockerfile, deploy ke Streamlit Community Cloud, `README.md` |
| Alfito Afdhan Nugraha (@pitobravooo69) | Aplikasi Frontend | `app.py` dan `.streamlit/config.toml`: filter, KPI, visualisasi Plotly, caching, narasi insight |
| Bersama | — | Review pull request anggota lain dan video presentasi 3–4 menit |

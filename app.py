"""Dashboard Pemantauan Cuaca Ekstrem 38 Provinsi Indonesia (2020–2024).

Data: Open-Meteo Historical Weather API (reanalisis ERA5), per jam, 38 ibu kota provinsi.
Data diolah oleh pipeline di scripts/ dan dibaca lewat fungsi kueri di src/.
"""

import tempfile
from datetime import date
from pathlib import Path

import duckdb
import polars as pl
import streamlit as st

from src import queries
from src.lokasi import LOKASI

TANGGAL_AWAL = date(2020, 1, 1)
TANGGAL_AKHIR = date(2024, 12, 31)

PULAU = {
    "Sumatera": ["aceh", "sumut", "sumbar", "riau", "kepri", "jambi", "sumsel", "babel", "bengkulu", "lampung"],
    "Jawa": ["jakarta", "banten", "jabar", "jateng", "diy", "jatim"],
    "Bali & Nusa Tenggara": ["bali", "ntb", "ntt"],
    "Kalimantan": ["kalbar", "kalteng", "kalsel", "kaltim", "kaltara"],
    "Sulawesi": ["sulut", "gorontalo", "sulteng", "sulbar", "sulsel", "sultra"],
    "Maluku & Papua": ["maluku", "malut", "papua", "pabar", "pabarda", "papteng", "pappeg", "papsel"],
}

# Indikator yang bisa dipilih pengguna: label tampilan -> nama kolom di dataset
INDIKATOR = {
    "Curah hujan (mm)": "curah_hujan_mm",
    "Suhu (°C)": "suhu_c",
    "Kelembapan (%)": "kelembapan_pct",
    "Kecepatan angin (km/jam)": "kecepatan_angin_kmh",
}

st.set_page_config(
    page_title="Cuaca Ekstrem Indonesia",
    page_icon="🌦️",
    layout="wide",
    initial_sidebar_state="expanded",
)



# --- Koneksi dan caching ---
# Data per jam tetap di Parquet, tidak dimuat utuh ke memori; yang disimpan di cache hanya hasil agregasi DuckDB per kombinasi filter.
@st.cache_resource(show_spinner="Mengambil dataset dari HuggingFace...")
def koneksi() -> duckdb.DuckDBPyConnection:
    """Satu koneksi DuckDB yang dipakai bersama oleh semua sesi pengguna."""
    # Kueri langsung ke hf:// perlu beberapa detik setiap kali karena file diperiksa ulang lewat internet.
    # Karena itu dataset (sekitar 6 MB) disalin sekali ke disk server, lalu semua kueri membaca salinannya.
    salinan = (Path(tempfile.mkdtemp(prefix="cuaca_")) / "cuaca").as_posix()
    with queries.buat_koneksi() as sumber:
        sumber.execute(
            f"COPY (SELECT * FROM cuaca) TO '{salinan}' (FORMAT PARQUET, PARTITION_BY (tahun), COMPRESSION ZSTD)"
        )
    return queries.buat_koneksi(f"{salinan}/**/*.parquet")


@st.cache_data(ttl=3600, max_entries=30, show_spinner="Memuat data harian...")
def muat_harian(provinsi: tuple, mulai: date, akhir: date) -> pl.DataFrame:
    # cursor() membuat koneksi turunan yang aman dipakai bersamaan oleh beberapa sesi
    return queries.query_harian(koneksi().cursor(), provinsi, mulai, akhir)


@st.cache_data(ttl=3600, max_entries=100, show_spinner="Menghitung ringkasan...")
def muat_kpi(provinsi: tuple, mulai: date, akhir: date, ambang_hujan: int) -> dict:
    return queries.query_kpi(koneksi().cursor(), provinsi, mulai, akhir, ambang_hujan)


st.title("🌦️ Pemantauan Cuaca Ekstrem 38 Provinsi Indonesia")
st.caption(
    "Suhu, curah hujan, kelembapan, dan kecepatan angin per jam di 38 ibu kota provinsi, "
    "1 Januari 2020 – 31 Desember 2024."
)

# --- Sidebar filter ---
st.sidebar.header("🔍 Filter")

pulau_terpilih = st.sidebar.multiselect(
    "Wilayah (pulau)",
    options=list(PULAU),
    default=list(PULAU),
    help="Mempersempit daftar provinsi di bawah.",
)
kode_tersedia = [kode for pulau in pulau_terpilih for kode in PULAU[pulau]]
nama_provinsi = {lok["kode"]: lok["provinsi"] for lok in LOKASI}

provinsi_terpilih = st.sidebar.multiselect(
    "Provinsi",
    options=kode_tersedia,
    default=kode_tersedia,
    format_func=lambda kode: nama_provinsi[kode],
)

rentang_tanggal = st.sidebar.date_input(
    "Rentang tanggal",
    value=(TANGGAL_AWAL, TANGGAL_AKHIR),
    min_value=TANGGAL_AWAL,
    max_value=TANGGAL_AKHIR,
    format="DD/MM/YYYY",
)

label_indikator = st.sidebar.selectbox("Indikator utama", options=list(INDIKATOR))

ambang_hujan = st.sidebar.slider(
    "Ambang hujan ekstrem harian (mm)",
    min_value=50,
    max_value=200,
    value=100,
    step=10,
    help="BMKG: hujan lebat 50–100 mm/hari, sangat lebat > 100 mm/hari, ekstrem > 150 mm/hari.",
)

# date_input mengembalikan satu tanggal selama pengguna baru memilih tanggal awal, atau kosong bila dihapus
if len(rentang_tanggal) != 2:
    st.info("Pilih tanggal awal dan tanggal akhir di sidebar untuk menampilkan data.")
    st.stop()
tanggal_mulai, tanggal_selesai = rentang_tanggal

filter_aktif = {
    # Diurutkan agar pilihan yang sama selalu memakai cache yang sama
    "provinsi": tuple(sorted(nama_provinsi[kode] for kode in provinsi_terpilih)),
    "tanggal_mulai": tanggal_mulai,
    "tanggal_selesai": tanggal_selesai,
    "indikator": INDIKATOR[label_indikator],
    "ambang_hujan": ambang_hujan,
}

st.sidebar.caption(
    f"{len(provinsi_terpilih)} provinsi · {tanggal_mulai:%d/%m/%Y} – {tanggal_selesai:%d/%m/%Y}"
)

# --- Data sesuai filter ---
if not filter_aktif["provinsi"]:
    st.warning("Belum ada provinsi yang dipilih. Pilih minimal satu provinsi di sidebar.")
    st.stop()

try:
    df_harian = muat_harian(filter_aktif["provinsi"], tanggal_mulai, tanggal_selesai)
    kpi = muat_kpi(filter_aktif["provinsi"], tanggal_mulai, tanggal_selesai, ambang_hujan)
except duckdb.Error:
    st.error("Dataset di HuggingFace belum bisa dibaca. Periksa koneksi internet, lalu muat ulang halaman.")
    st.stop()

if df_harian.is_empty():
    st.warning("Tidak ada data untuk kombinasi filter ini. Ubah provinsi atau rentang tanggal di sidebar.")
    st.stop()



def angka(nilai: float, desimal: int = 0) -> str:
    """Format angka Indonesia: titik untuk ribuan, koma untuk desimal."""
    return f"{nilai:,.{desimal}f}".translate(str.maketrans(",.", ".,"))


# --- Kartu KPI ---
kpi_1, kpi_2, kpi_3, kpi_4 = st.columns(4)
with kpi_1:
    st.metric("Hujan harian tertinggi", f"{angka(kpi['hujan_harian_maks'], 1)} mm")
    st.caption(f"{kpi['kota_hujan_maks']}, {kpi['tanggal_hujan_maks']:%d/%m/%Y}")
with kpi_2:
    st.metric("Suhu tertinggi", f"{angka(kpi['suhu_maks'], 1)} °C")
    st.caption(f"{kpi['kota_suhu_maks']}, {kpi['tanggal_suhu_maks']:%d/%m/%Y}")
with kpi_3:
    st.metric(
        "Hari hujan ekstrem",
        angka(kpi["hari_ekstrem"]),
        help="Dihitung per kota: dua kota yang melewati ambang pada tanggal yang sama dihitung dua hari.",
    )
    st.caption(f"Hujan di atas {ambang_hujan} mm/hari")
with kpi_4:
    st.metric("Provinsi dipilih", f"{len(provinsi_terpilih)} dari 38")
    st.caption(f"Dari {angka(kpi['total_baris_jam'])} data per jam")

# --- Tab utama ---
tab_tren, tab_ekstrem, tab_peta, tab_prediksi, tab_tabel = st.tabs(
    ["📈 Tren", "⛈️ Ekstrem & Anomali", "🗺️ Peta", "🌡️ Prediksi Suhu", "📋 Tabel"]
)

with tab_tren:
    st.subheader("Tren Suhu dan Curah Hujan")
    st.info("Grafik tren harian/bulanan dan rata-rata bergerak akan ditampilkan di sini.")

with tab_ekstrem:
    st.subheader("Kejadian Hujan Ekstrem dan Anomali")
    st.info("Distribusi kategori hujan BMKG, heatmap bulan × provinsi, dan anomali akan ditampilkan di sini.")

with tab_peta:
    st.subheader("Sebaran per Provinsi")
    st.info("Peta 38 ibu kota provinsi beserta nilai indikator cuaca akan ditampilkan di sini.")

with tab_prediksi:
    st.subheader("Prediksi Suhu Maksimum Esok Hari")
    st.info("Hasil model prediksi dan perbandingannya dengan baseline akan ditampilkan di sini.")

with tab_tabel:
    st.subheader("Data Terfilter")
    st.caption(f"{angka(df_harian.height)} baris harian sesuai filter")
    st.dataframe(
        df_harian.select(
            "tanggal", "provinsi", "kota", "hujan_mm", "kategori_hujan",
            "suhu_rata", "suhu_maks", "suhu_min", "kelembapan_rata", "angin_maks",
        ),
        hide_index=True,
        column_config={
            "tanggal": st.column_config.DateColumn("Tanggal", format="DD/MM/YYYY"),
            "provinsi": "Provinsi",
            "kota": "Kota",
            "hujan_mm": "Hujan (mm)",
            "kategori_hujan": "Kategori hujan",
            "suhu_rata": "Suhu rata-rata (°C)",
            "suhu_maks": "Suhu maks (°C)",
            "suhu_min": "Suhu min (°C)",
            "kelembapan_rata": "Kelembapan (%)",
            "angin_maks": "Angin maks (km/jam)",
        },
    )

st.divider()
st.caption(
    "Sumber data: [Open-Meteo](https://open-meteo.com) Historical Weather API, "
    "berbasis reanalisis ERA5 (Copernicus), lisensi CC BY 4.0."
)

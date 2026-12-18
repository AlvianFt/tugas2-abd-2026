"""Dashboard Pemantauan Cuaca Ekstrem 38 Provinsi Indonesia (2020–2024).

Data: Open-Meteo Historical Weather API (reanalisis ERA5), per jam, 38 ibu kota provinsi.
Data diolah oleh pipeline di scripts/ dan dibaca lewat fungsi kueri di src/.
"""

import streamlit as st

st.set_page_config(
    page_title="Cuaca Ekstrem Indonesia",
    page_icon="🌦️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("🌦️ Pemantauan Cuaca Ekstrem 38 Provinsi Indonesia")
st.caption(
    "Suhu, curah hujan, kelembapan, dan kecepatan angin per jam di 38 ibu kota provinsi, "
    "1 Januari 2020 – 31 Desember 2024."
)

# --- Kartu KPI (diisi setelah kueri backend tersedia) ---
kpi_1, kpi_2, kpi_3, kpi_4 = st.columns(4)
kpi_1.metric("Hujan harian tertinggi", "–")
kpi_2.metric("Suhu tertinggi", "–")
kpi_3.metric("Hari hujan ekstrem", "–")
kpi_4.metric("Provinsi dipantau", "38")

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
    st.info("Tabel data sesuai filter dan tombol unduh akan ditampilkan di sini.")

st.divider()
st.caption(
    "Sumber data: [Open-Meteo](https://open-meteo.com) Historical Weather API, "
    "berbasis reanalisis ERA5 (Copernicus), lisensi CC BY 4.0."
)

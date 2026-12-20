"""Dashboard Pemantauan Cuaca Ekstrem 38 Provinsi Indonesia (2020–2024).

Data: Open-Meteo Historical Weather API (reanalisis ERA5), per jam, 38 ibu kota provinsi.
Data diolah oleh pipeline di scripts/ dan dibaca lewat fungsi kueri di src/.
"""

import tempfile
from datetime import date
from pathlib import Path

import duckdb
import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from src import queries
from src.lokasi import LOKASI
from src.model import hitung_metrik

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

# Indikator yang bisa dipilih pengguna: label tampilan -> nama kolom di data harian
INDIKATOR = {
    "Curah hujan (mm/hari)": "hujan_mm",
    "Suhu rata-rata (°C)": "suhu_rata",
    "Kelembapan rata-rata (%)": "kelembapan_rata",
    "Kecepatan angin maksimum (km/jam)": "angin_maks",
}

# Warna antarprovinsi, urutannya aman untuk buta warna
WARNA_KATEGORI = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
MAKS_BANDING = len(WARNA_KATEGORI)
# Tabel hanya cuplikan agar halaman ringan; data lengkap tersedia lewat tombol unduh
MAKS_BARIS_TABEL = 1000
# Kategori hujan BMKG dari ringan ke berat: biru makin gelap
WARNA_HUJAN = dict(zip(queries.URUTAN_KATEGORI[1:], ["#84b9f3", "#257de0", "#0e3d7e"]))
# Skala nilai rendah ke tinggi untuk heatmap dan peta
SKALA_BIRU = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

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
    # Polars harus dipakai sekali sebelum DuckDB. Tanpa ini server bisa mati (segmentation fault) bila
    # halaman ditutup saat data pertama dimuat, lalu sesi berikutnya memakai Polars di thread lain.
    pl.DataFrame({"a": [1]}).lazy().select(pl.col("a").sum()).collect()

    # Kueri langsung ke hf:// perlu beberapa detik setiap kali karena file diperiksa ulang lewat internet.
    # Karena itu dataset (sekitar 6 MB) disalin sekali ke disk server, lalu semua kueri membaca salinannya.
    salinan = (Path(tempfile.mkdtemp(prefix="cuaca_")) / "cuaca").as_posix()
    with queries.buat_koneksi() as sumber:
        sumber.execute(
            f"COPY (SELECT * FROM cuaca) TO '{salinan}' (FORMAT PARQUET, PARTITION_BY (tahun), COMPRESSION ZSTD)"
        )
    return queries.buat_koneksi(f"{salinan}/**/*.parquet")


# cache_resource memakai satu DataFrame bersama untuk semua sesi. Dengan cache_data setiap sesi mendapat salinan
# sendiri (sampai 69 ribu baris), sehingga memori 1 GB di Streamlit Cloud habis setelah sekitar 30 sesi.
# Aman karena operasi Polars di bawah selalu menghasilkan DataFrame baru, tidak mengubah yang ada di cache.
@st.cache_resource(ttl=3600, max_entries=10, show_spinner="Memuat data harian...")
def muat_harian(provinsi: tuple, mulai: date, akhir: date) -> pl.DataFrame:
    # cursor() membuat koneksi turunan yang aman dipakai bersamaan oleh beberapa sesi
    return queries.query_harian(koneksi().cursor(), provinsi, mulai, akhir)


@st.cache_data(ttl=3600, max_entries=100, show_spinner="Menghitung ringkasan...")
def muat_kpi(provinsi: tuple, mulai: date, akhir: date, ambang_hujan: int) -> dict:
    return queries.query_kpi(koneksi().cursor(), provinsi, mulai, akhir, ambang_hujan)


@st.cache_data(ttl=3600, max_entries=30, show_spinner="Menghitung kategori hujan...")
def muat_kategori_hujan(provinsi: tuple, mulai: date, akhir: date) -> pl.DataFrame:
    return queries.query_kategori_hujan(koneksi().cursor(), provinsi, mulai, akhir)


@st.cache_data(ttl=3600, max_entries=30, show_spinner="Menghitung data bulanan...")
def muat_bulanan(provinsi: tuple, mulai: date, akhir: date) -> pl.DataFrame:
    return queries.query_bulanan(koneksi().cursor(), provinsi, mulai, akhir)


@st.cache_data(ttl=3600, max_entries=30, show_spinner="Menghitung anomali suhu...")
def ringkas_suhu(provinsi: tuple, mulai: date, akhir: date) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Kuartil suhu maksimum per provinsi dan daftar hari anomalinya menurut metode IQR.

    Hanya ringkasan ini yang dikirim ke browser, bukan puluhan ribu titik data harian.
    """
    df = queries.deteksi_anomali_iqr_polars(muat_harian(provinsi, mulai, akhir), "suhu_maks")
    normal = pl.col("suhu_maks").filter(~pl.col("is_outlier"))
    kuartil = (
        df.group_by("provinsi")
        .agg(
            normal.min().alias("bawah"),
            pl.col("suhu_maks").quantile(0.25).alias("q1"),
            pl.col("suhu_maks").median().alias("median"),
            pl.col("suhu_maks").quantile(0.75).alias("q3"),
            normal.max().alias("atas"),
        )
        .sort("median", "provinsi")
    )
    return kuartil, df.filter(pl.col("is_outlier")).select("provinsi", "kota", "tanggal", "suhu_maks")


@st.cache_data(ttl=3600, show_spinner="Memuat hasil prediksi...")
def muat_prediksi() -> pl.DataFrame:
    # Dimuat sekali untuk semua provinsi (sekitar 14 ribu baris) agar ganti provinsi tidak mengunduh ulang
    return queries.query_prediksi(koneksi().cursor())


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

def tampilkan(fig, tinggi: int = 420) -> None:
    """Menampilkan grafik Plotly dengan format angka Indonesia dan ukuran yang seragam."""
    fig.update_layout(height=tinggi, separators=",.", margin={"l": 10, "r": 10, "t": 60, "b": 10})
    st.plotly_chart(fig, width="stretch")


def narasi(judul: str, isi: str) -> None:
    """Kotak penjelasan temuan. Angkanya dihitung dari data lengkap, jadi tidak berubah mengikuti filter."""
    with st.container(border=True):
        st.markdown(f"**💡 {judul}**")
        st.markdown(isi)
        st.caption("Berdasarkan data lengkap 2020–2024 di 38 ibu kota provinsi, tidak mengikuti filter.")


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
    st.subheader("Tren dari Waktu ke Waktu")
    kolom = filter_aktif["indikator"]
    kol_tampilan, kol_banding = st.columns([1, 2])
    tampilan = kol_tampilan.selectbox(
        "Tampilan",
        ["Rata-rata 30 hari", "Rata-rata 7 hari", "Harian", "Rata-rata bulanan"],
        help="Rata-rata 7 dan 30 hari menghaluskan naik turun harian agar pola musim lebih mudah dilihat.",
    )
    banding = kol_banding.multiselect(
        f"Bandingkan provinsi (maksimal {MAKS_BANDING})",
        options=filter_aktif["provinsi"],
        max_selections=MAKS_BANDING,
        placeholder="Kosong = rata-rata semua provinsi terpilih",
    )

    if banding:
        df_tren = df_harian.filter(pl.col("provinsi").is_in(banding)).select("provinsi", "tanggal", kolom)
    else:
        df_tren = (
            df_harian.group_by("tanggal")
            .agg(pl.col(kolom).mean())
            .with_columns(pl.lit(f"Rata-rata {len(filter_aktif['provinsi'])} provinsi").alias("provinsi"))
        )

    sumbu_y = kolom
    if tampilan == "Rata-rata bulanan":
        df_tren = df_tren.group_by("provinsi", pl.col("tanggal").dt.truncate("1mo")).agg(pl.col(kolom).mean())
    elif tampilan != "Harian":
        hari = 7 if "7" in tampilan else 30
        df_tren = queries.hitung_moving_average_polars(df_tren, kolom, hari, by="provinsi")
        sumbu_y = f"ma_{hari}d_{kolom}"
    df_tren = df_tren.drop_nulls(sumbu_y).sort("provinsi", "tanggal")

    if df_tren.is_empty():
        st.info("Rentang tanggal terlalu pendek untuk rata-rata ini. Perpanjang rentang atau pilih tampilan Harian.")
    else:
        fig = px.line(
            df_tren,
            x="tanggal",
            y=sumbu_y,
            color="provinsi",
            color_discrete_sequence=WARNA_KATEGORI,
            category_orders={"provinsi": banding},
            title=f"{label_indikator}: {tampilan.lower()}",
            labels={"tanggal": "Tanggal", sumbu_y: label_indikator, "provinsi": "Provinsi"},
            markers=tampilan == "Rata-rata bulanan",
        )
        fig.update_traces(line_width=2, hovertemplate="%{y:,.1f}")
        fig.update_layout(hovermode="x unified", showlegend=bool(banding))
        fig.update_xaxes(hoverformat="%d/%m/%Y")
        tampilkan(fig)

    narasi(
        "Kemarau 2023 paling kering dalam lima tahun",
        "Rata-rata hujan 30 hari turun sampai 3,1 mm/hari pada Agustus 2023, terendah selama 2020–2024. "
        "Pada 2022 titik terendahnya masih 6,9 mm/hari. Kondisi ini bertepatan dengan El Niño 2023. "
        "Hujan kemudian naik lagi sampai 12,0 mm/hari pada akhir Januari 2024, yang tertinggi dalam lima tahun.",
    )

with tab_ekstrem:
    st.subheader("Kejadian Hujan Ekstrem dan Anomali")
    df_kategori = muat_kategori_hujan(filter_aktif["provinsi"], tanggal_mulai, tanggal_selesai).filter(
        pl.col("kategori_hujan") != queries.URUTAN_KATEGORI[0]
    )
    if df_kategori.is_empty():
        st.info("Tidak ada hari dengan hujan lebat (50 mm/hari atau lebih) pada filter ini.")
    else:
        urutan = df_kategori.group_by("provinsi").agg(pl.col("jumlah_hari").sum()).sort("jumlah_hari", "provinsi")
        fig = px.bar(
            df_kategori,
            x="jumlah_hari",
            y="provinsi",
            color="kategori_hujan",
            orientation="h",
            color_discrete_map=WARNA_HUJAN,
            category_orders={"kategori_hujan": list(WARNA_HUJAN), "provinsi": urutan["provinsi"].to_list()[::-1]},
            title="Jumlah hari hujan lebat per provinsi menurut kategori BMKG (mm/hari)",
            labels={"jumlah_hari": "Jumlah hari", "provinsi": "Provinsi", "kategori_hujan": "Kategori"},
        )
        fig.update_traces(marker_line={"color": "white", "width": 1})
        fig.update_layout(legend={"orientation": "h", "y": 1, "yanchor": "bottom", "x": 0, "title": None}, bargap=0.25)
        fig.update_yaxes(title=None, dtick=1)
        tampilkan(fig, tinggi=160 + 22 * urutan.height)
        tanpa_lebat = len(filter_aktif["provinsi"]) - urutan.height
        if tanpa_lebat:
            st.caption(f"{tanpa_lebat} provinsi lain tidak mencatat hari hujan lebat pada filter ini.")

    narasi(
        "Hujan lebat terpusat di beberapa kota",
        "Jayapura (Papua) mencatat 47 hari hujan lebat, disusul Padang (Sumatera Barat) 42 hari dan Bengkulu 30 hari. "
        "Tiga kota ini menyumbang lebih dari seperempat dari 432 kejadian di 38 kota. Hujan ekstrem di atas "
        "150 mm/hari jauh lebih jarang, hanya 27 kejadian, dan 6 di antaranya di Jayapura.",
    )

    df_pivot = queries.pivot_bulan_provinsi_polars(
        muat_bulanan(filter_aktif["provinsi"], tanggal_mulai, tanggal_selesai)
    )
    # Provinsi diurutkan dari barat ke timur mengikuti daftar pulau, agar pola musim antarwilayah terlihat
    urutan_barat_timur = [nama_provinsi[kode] for daftar in PULAU.values() for kode in daftar]
    df_pivot = df_pivot.sort(pl.col("provinsi").replace_strict(urutan_barat_timur, range(len(urutan_barat_timur))))
    kolom_bulan = [k for k in df_pivot.columns if k != "provinsi"]
    fig = px.imshow(
        df_pivot.select(kolom_bulan).to_numpy(),
        x=[BULAN[int(k) - 1] for k in kolom_bulan],
        y=df_pivot["provinsi"].to_list(),
        color_continuous_scale=SKALA_BIRU,
        zmin=0,
        aspect="auto",
        title="Rata-rata curah hujan per bulan kalender",
        labels={"x": "Bulan", "y": "Provinsi", "color": "mm/bulan"},
    )
    fig.update_traces(xgap=2, ygap=2, hovertemplate="%{y}, %{x}<br>%{z:,.0f} mm/bulan<extra></extra>")
    fig.update_yaxes(title=None, dtick=1)
    tampilkan(fig, tinggi=160 + 22 * df_pivot.height)
    st.caption(
        "Provinsi diurutkan dari barat ke timur. Bulan yang hanya sebagian masuk rentang tanggal "
        "akan terlihat lebih kering dari sebenarnya."
    )
    narasi(
        "Musim hujan tidak datang bersamaan",
        "Di Kupang (Nusa Tenggara Timur), curah hujan Mei–September hanya 6–21 mm/bulan, padahal Februari mencapai "
        "343 mm. Ambon (Maluku) justru sebaliknya: puncak hujannya pada Juli, 537 mm/bulan, saat Jawa dan Nusa Tenggara "
        "sedang kemarau. Karena itu kesiapsiagaan banjir tidak bisa memakai satu jadwal untuk semua daerah.",
    )

    df_kuartil, df_anomali = ringkas_suhu(filter_aktif["provinsi"], tanggal_mulai, tanggal_selesai)
    fig = go.Figure()
    fig.add_box(
        y=df_kuartil["provinsi"],
        lowerfence=df_kuartil["bawah"],
        q1=df_kuartil["q1"],
        median=df_kuartil["median"],
        q3=df_kuartil["q3"],
        upperfence=df_kuartil["atas"],
        orientation="h",
        name="Sebaran normal",
        line={"color": WARNA_KATEGORI[0], "width": 1.5},
    )
    fig.add_scatter(
        x=df_anomali["suhu_maks"],
        y=df_anomali["provinsi"],
        mode="markers",
        name="Hari anomali",
        marker={"color": WARNA_KATEGORI[1], "size": 6, "opacity": 0.6},
        customdata=df_anomali.select("kota", pl.col("tanggal").dt.strftime("%d/%m/%Y")).rows(),
        hovertemplate="%{customdata[0]}, %{customdata[1]}<br>%{x:,.1f} °C<extra></extra>",
    )
    fig.update_layout(
        title="Sebaran suhu maksimum harian dan hari anomali",
        legend={"orientation": "h", "y": 1, "yanchor": "bottom", "x": 0},
    )
    fig.update_xaxes(title="Suhu maksimum harian (°C)")
    fig.update_yaxes(
        dtick=1, categoryorder="array", categoryarray=df_kuartil["provinsi"].to_list(), showgrid=False
    )
    tampilkan(fig, tinggi=160 + 22 * df_kuartil.height)
    st.caption(
        f"Ditemukan {angka(df_anomali.height)} hari anomali. Hari disebut anomali bila suhunya lebih dari 1,5 kali "
        "rentang antarkuartil (IQR) di luar kotak. Batasnya dihitung per kota, jadi menyesuaikan iklim setempat."
    )
    narasi(
        "Hari panas tidak biasa menumpuk di 2023 dan 2024",
        "Dari 686 hari anomali yang lebih panas dari biasanya, 615 hari (sekitar 90%) terjadi pada 2023 dan 2024. "
        "Sebagian besar muncul pada September dan Oktober, di akhir kemarau. Data lima tahun belum cukup untuk "
        "menyimpulkan tren perubahan iklim, tetapi pola ini layak dipantau.",
    )

with tab_peta:
    st.subheader("Sebaran per Provinsi")
    df_peta = (
        df_harian.group_by("provinsi", "kota", "lat", "lon")
        .agg(
            pl.col(filter_aktif["indikator"]).mean().alias("nilai"),
            (pl.col("hujan_mm") > ambang_hujan).sum().alias("hari_ekstrem"),
        )
        # Ditambah 2 agar kota tanpa hari ekstrem tetap terlihat sebagai titik kecil
        .with_columns((pl.col("hari_ekstrem") + 2).alias("ukuran"))
        .sort("provinsi")
    )
    fig = px.scatter_map(
        df_peta,
        lat="lat",
        lon="lon",
        color="nilai",
        size="ukuran",
        size_max=26,
        color_continuous_scale=SKALA_BIRU,
        custom_data=["kota", "provinsi", "nilai", "hari_ekstrem"],
        map_style="carto-positron",
        center={"lat": -2.3, "lon": 118},
        zoom=3.4,
        title=f"{label_indikator} di ibu kota provinsi",
        labels={"nilai": label_indikator},
    )
    fig.update_traces(
        hovertemplate=(
            "<b>%{customdata[0]}</b>, %{customdata[1]}<br>"
            + label_indikator
            + ": %{customdata[2]:,.1f}<br>Hari hujan ekstrem: %{customdata[3]}<extra></extra>"
        )
    )
    fig.update_layout(
        coloraxis_colorbar={"orientation": "h", "y": -0.02, "yanchor": "top", "thickness": 12, "title_side": "top"}
    )
    tampilkan(fig, tinggi=560)
    st.caption(
        "Warna menunjukkan rata-rata indikator pada rentang tanggal terpilih. "
        f"Makin besar titik, makin banyak hari dengan hujan di atas {ambang_hujan} mm."
    )
    narasi(
        "Daerah kering pun bisa mengalami hujan paling ekstrem",
        "Jayapura paling basah dengan rata-rata 15,2 mm/hari, sekitar 3,5 kali Kupang yang paling kering (4,3 mm/hari). "
        "Namun hujan harian tertinggi justru tercatat di Kupang, 301,9 mm pada 4 April 2021, saat Siklon Tropis Seroja. "
        "Rata-rata yang rendah tidak berarti risikonya rendah.",
    )

with tab_prediksi:
    st.subheader("Prediksi Suhu Maksimum Esok Hari")
    st.caption(
        "Model gradient boosting dilatih dengan data 2020–2023, lalu diuji pada 2024. Pembandingnya adalah baseline "
        "sederhana: suhu besok dianggap sama dengan hari ini. Tab ini selalu memakai seluruh data uji 2024, "
        "jadi tidak mengikuti filter tanggal."
    )
    try:
        df_prediksi = muat_prediksi().filter(pl.col("provinsi").is_in(filter_aktif["provinsi"]))
    except duckdb.Error:
        st.error("Hasil prediksi di HuggingFace belum bisa dibaca. Muat ulang halaman beberapa saat lagi.")
    else:
        metrik = hitung_metrik(df_prediksi).row(0, named=True)
        kol_rmse, kol_mae, kol_perbaikan = st.columns(3)
        with kol_rmse:
            st.metric(
                "RMSE model",
                f"{angka(metrik['rmse_model'], 2)} °C",
                help="Ukuran rata-rata kesalahan yang memberi bobot lebih besar pada kesalahan besar.",
            )
            st.caption(f"Baseline {angka(metrik['rmse_baseline'], 2)} °C")
        with kol_mae:
            st.metric(
                "MAE model", f"{angka(metrik['mae_model'], 2)} °C", help="Rata-rata selisih prediksi dan suhu aktual."
            )
            st.caption(f"Baseline {angka(metrik['mae_baseline'], 2)} °C")
        with kol_perbaikan:
            st.metric("RMSE turun", f"{angka(metrik['perbaikan_pct'], 1)}%")
            st.caption("Dibanding baseline")

        provinsi_prediksi = st.selectbox("Provinsi", options=filter_aktif["provinsi"], key="provinsi_prediksi")
        df_garis = (
            df_prediksi.filter(pl.col("provinsi") == provinsi_prediksi)
            .rename({"aktual": "Aktual", "prediksi": "Prediksi"})
            .unpivot(on=["Aktual", "Prediksi"], index="tanggal", variable_name="jenis", value_name="suhu")
        )
        fig = px.line(
            df_garis,
            x="tanggal",
            y="suhu",
            color="jenis",
            color_discrete_map={"Aktual": "#8a97a6", "Prediksi": WARNA_KATEGORI[0]},
            title=f"Suhu maksimum aktual dan prediksi di {provinsi_prediksi}, 2024",
            labels={"tanggal": "Tanggal", "suhu": "Suhu maksimum (°C)", "jenis": ""},
        )
        fig.update_traces(line_width=2, hovertemplate="%{y:,.1f} °C")
        fig.update_layout(
            hovermode="x unified", legend={"orientation": "h", "y": 1, "yanchor": "bottom", "x": 0, "title": None}
        )
        fig.update_xaxes(hoverformat="%d/%m/%Y")
        tampilkan(fig)

        df_rmse = hitung_metrik(df_prediksi, per="provinsi").sort("rmse_model", descending=True)
        fig = px.bar(
            df_rmse.rename({"rmse_model": "Model", "rmse_baseline": "Baseline"}).unpivot(
                on=["Baseline", "Model"], index="provinsi", variable_name="jenis", value_name="rmse"
            ),
            x="rmse",
            y="provinsi",
            color="jenis",
            barmode="group",
            orientation="h",
            color_discrete_map={"Model": WARNA_KATEGORI[0], "Baseline": "#c3ccd6"},
            title="RMSE model dan baseline per provinsi (makin kecil makin akurat)",
            labels={"rmse": "RMSE (°C)", "provinsi": "Provinsi", "jenis": ""},
        )
        fig.update_traces(hovertemplate="%{y}: %{x:,.2f} °C")
        fig.update_layout(
            legend={"orientation": "h", "y": 1, "yanchor": "bottom", "x": 0, "title": None, "traceorder": "reversed"},
            bargap=0.3,
        )
        fig.update_yaxes(
            title=None, dtick=1, categoryorder="array", categoryarray=df_rmse["provinsi"].to_list()
        )
        tampilkan(fig, tinggi=160 + 26 * df_rmse.height)

        narasi(
            "Model lebih akurat dari baseline, tetapi meremehkan hari terpanas",
            "Kesalahan prediksi (RMSE) model 1,13 °C, atau 19,4% lebih rendah dari baseline 1,41 °C, dan lebih baik di "
            "semua 38 provinsi. Prediksi paling akurat di Kepulauan Riau (0,69 °C) dan paling sulit di Papua Pegunungan "
            "(1,82 °C). Pada hari-hari terpanas (5% teratas di tiap kota), prediksinya rata-rata 1,3 °C terlalu rendah, "
            "jadi model ini belum cukup untuk peringatan dini gelombang panas.",
        )

with tab_tabel:
    st.subheader("Data Terfilter")
    keterangan = f"{angka(df_harian.height)} baris harian sesuai filter."
    if df_harian.height > MAKS_BARIS_TABEL:
        keterangan += f" Tabel menampilkan {angka(MAKS_BARIS_TABEL)} baris pertama, unduh CSV untuk data lengkap."
    st.caption(keterangan)
    df_tabel = df_harian.select(
        "tanggal", "provinsi", "kota", "hujan_mm", "kategori_hujan",
        "suhu_rata", "suhu_maks", "suhu_min", "kelembapan_rata", "angin_maks",
    )
    st.download_button(
        "Unduh CSV",
        # Dipanggil hanya saat tombol diklik; BOM membuat Excel membaca huruf dengan benar
        data=lambda: df_tabel.write_csv(include_bom=True).encode("utf-8"),
        file_name=f"cuaca_harian_{tanggal_mulai}_{tanggal_selesai}.csv",
        mime="text/csv",
        icon=":material/download:",
        on_click="ignore",
    )
    st.dataframe(
        df_tabel.head(MAKS_BARIS_TABEL),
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
    "Sumber data: [Weather data by Open-Meteo.com](https://open-meteo.com), lisensi "
    "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Generated using Copernicus Climate Change Service "
    "information. Data digabung dan diolah menjadi ringkasan harian."
)
st.caption(
    "Data ini hasil reanalisis (model yang menggabungkan pengamatan), bukan pengukuran langsung stasiun BMKG. Hujan "
    "lokal yang sangat sempit bisa tercatat lebih rendah dari kenyataan. Satu titik ibu kota mewakili tiap provinsi."
)

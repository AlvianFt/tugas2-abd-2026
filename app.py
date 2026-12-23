"""Dashboard Pemantauan Cuaca Ekstrem 38 Provinsi Indonesia (2020–2024).

Data: Open-Meteo Historical Weather API (reanalisis ERA5), per jam, 38 ibu kota provinsi.
Data diolah oleh pipeline di scripts/ dan dibaca lewat fungsi kueri di src/.
"""

import base64
import importlib
import json
import random
import tempfile
from datetime import date
from pathlib import Path

import duckdb
import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st
from plotly.colors import sample_colorscale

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
WARNA_KATEGORI = ["#4fa3dc", "#c98f35", "#3fae90", "#e5745a", "#a886de"]
MAKS_BANDING = len(WARNA_KATEGORI)
# Tabel hanya cuplikan agar halaman ringan; data lengkap tersedia lewat tombol unduh
MAKS_BARIS_TABEL = 1000
# Merah di seluruh dashboard berarti "ekstrem" atau "tidak biasa"
WARNA_EKSTREM = "#f27a5a"
WARNA_HUJAN = dict(zip(queries.URUTAN_KATEGORI[1:], ["#5b9dc0", "#aedcef", WARNA_EKSTREM]))
WARNA_KARTU = "#1f303a"
# Skala nilai rendah ke tinggi seperti radar cuaca: makin terang makin tinggi.
# Tiap indikator punya skala sendiri agar tidak tertukar saat indikator diganti
SKALA_HUJAN = ["#4a7f9b", "#5b9dc0", "#7dbfde", "#aedcef", "#ecf8fc"]
SKALA_INDIKATOR = {
    "hujan_mm": SKALA_HUJAN,
    "suhu_rata": ["#7a4a40", "#ad604b", "#dd7f60", "#f4ab8a", "#fde3d3"],
    "kelembapan_rata": ["#3d706a", "#4c9081", "#6bb5a1", "#a0d6c6", "#e2f6ef"],
    "angin_maks": ["#66747e", "#85939d", "#a7b3bb", "#cbd4d9", "#f3f6f8"],
}
# Peta dasar: relief Bumi dari Natural Earth, dengan laut, batas negara, dan nama negara dari OpenStreetMap.
# Semuanya disajikan OpenFreeMap, gratis dan tanpa API key
PETA_BUMI = {
    "version": 8,
    "glyphs": "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf",
    "sources": {
        "relief": {
            "type": "raster",
            "tiles": ["https://tiles.openfreemap.org/natural_earth/ne2sr/{z}/{x}/{y}.png"],
            "tileSize": 256,
            "maxzoom": 6,
        },
        "peta": {"type": "vector", "url": "https://tiles.openfreemap.org/planet"},
    },
    "layers": [
        {"id": "darat", "type": "background", "paint": {"background-color": "#728c58"}},
        {"id": "relief", "type": "raster", "source": "relief", "paint": {"raster-opacity": 0.35}},
        {
            "id": "laut",
            "type": "fill",
            "source": "peta",
            "source-layer": "water",
            "paint": {"fill-color": "#3a7192"},
        },
        {
            "id": "batas",
            "type": "line",
            "source": "peta",
            "source-layer": "boundary",
            "filter": ["all", ["==", ["get", "admin_level"], 2], ["!=", ["get", "maritime"], 1]],
            "paint": {"line-color": "#e8ecd9", "line-width": 1},
        },
        {
            "id": "negara",
            "type": "symbol",
            "source": "peta",
            "source-layer": "place",
            "filter": ["all", ["==", ["get", "class"], "country"], ["!=", ["get", "iso_a2"], "ID"]],
            "layout": {
                "text-field": ["coalesce", ["get", "name:id"], ["get", "name:latin"]],
                "text-font": ["Noto Sans Regular"],
                "text-size": 12,
                "text-max-width": 7,
            },
            "paint": {"text-color": "#ffffff", "text-halo-color": "#2a3e49cc", "text-halo-width": 1.2},
        },
    ],
}
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

st.set_page_config(
    page_title="Cuaca Ekstrem Indonesia",
    page_icon="🌦️",
    layout="wide",
    initial_sidebar_state="auto",  # terbuka di laptop, tertutup di HP
)

# Gaya tambahan yang belum bisa diatur lewat .streamlit/config.toml.
# Kelas .st-key-<nama> dibuat Streamlit dari parameter key pada st.container.
st.html("""
<style>
:root { --tepi: clamp(1.25rem, 4cqw, 4.5rem); --tinggi-pembuka: calc(42.6cqw + 6.5rem); }
[data-testid="stAppViewContainer"] { background: #2c434f; isolation: isolate; timeline-scope: --menu; }
/* Halaman menggelap bertahap dari atas ke bawah, titik tengahnya tepat di tombol navigasi. Lapisannya selebar layar,
   termasuk di belakang sidebar, dan posisinya mengikuti tombol itu saat halaman digulir */
:root { --gelap: linear-gradient(transparent, #16232b26 3.5rem, #16232b80 11rem, #16232bd9 18.5rem, #16232b 22rem); }
[data-testid="stTabs"] { view-timeline: --menu block; }
[data-testid="stAppViewContainer"]::before { content: ""; position: absolute; z-index: -1; inset: -9.8rem 0 auto; height: calc(100vh + 45rem);
                                             background: var(--gelap); pointer-events: none; transform: translateY(200vh);
                                             animation: ikut-menu linear both; animation-timeline: --menu;
                                             animation-range: cover -20rem cover calc(100vh + 20rem); }
@keyframes ikut-menu { from { transform: translateY(calc(100vh + 20rem)); } to { transform: translateY(-20rem); } }
/* Browser yang belum mendukung cara di atas memakai gradasi yang sama, hanya di area utama */
@supports not (animation-timeline: view()) {
  [data-testid="stAppViewContainer"]::before { display: none; }
  [data-testid="stMainBlockContainer"] { isolation: isolate; }
  [data-testid="stTabs"]::before { content: ""; position: absolute; z-index: -1; top: -9.2rem; left: calc(-1 * var(--tepi)); width: 100cqw;
                                   height: calc(100% + 60rem); background: var(--gelap); pointer-events: none; }
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMain"] { container: utama / inline-size; }
[data-testid="stMainBlockContainer"] { padding: 0 var(--tepi) 3rem; max-width: none; }
[data-testid="stCaptionContainer"] { color: #b9c9d1; opacity: 1; }

/* Pembuka: peta 3D selebar layar */
.pembuka { position: relative; width: 100cqw; margin-left: calc(-1 * var(--tepi)); height: var(--tinggi-pembuka); overflow: hidden;
           background: 
             radial-gradient(36% 38% at 91% 58%, #5f7f4a4d 0%, transparent 100%),
             radial-gradient(34% 30% at 62% 70%, #2f7aa84d 0%, transparent 100%),
             radial-gradient(50% 60% at 50% 39%, #34789a 0%, #34789a8c 50%, #34789a00 100%); }
/* Tulisan besar samar di belakang peta */
.pembuka::before { content: "INDONESIA"; position: absolute; left: 50%; top: 19%; transform: translateX(-50%); font-size: 16.5cqw; font-weight: 800;
                   line-height: 1; letter-spacing: -0.03em; color: #ffffff12; pointer-events: none; white-space: nowrap; }
.pembuka::after { content: ""; position: absolute; inset: auto 0 0; height: 2rem; pointer-events: none;
                  background: linear-gradient(transparent, #2c434f); }
.pembuka-teks { position: absolute; left: var(--tepi); top: 2.75rem; z-index: 2; pointer-events: none; }
.pembuka-teks h1 { font-size: clamp(1.9rem, 3.6cqw, 4.6rem); line-height: 1.04; letter-spacing: -0.045em; font-weight: 700;
                   color: #ffffff; margin: 0; padding: 0; max-width: 16em; text-wrap: balance; }
.pembuka-teks p { color: #b9c9d1; font-size: clamp(0.88rem, 1cqw, 1.1rem); line-height: 1.6; margin: 0.9rem 0 0; max-width: 34em; }
.peta { position: absolute; left: 3cqw; width: 94cqw; top: 5.5rem; }
.peta img { display: block; width: 100%; }
.peta img + img { position: absolute; inset: 0; }
.kota { position: absolute; width: 1.5rem; height: 1.5rem; margin: -0.75rem 0 0 -0.75rem; z-index: 1; }
.kota:hover { z-index: 3; }
.kota span { position: absolute; left: 1.35rem; top: 50%; transform: translateY(-50%); white-space: nowrap; pointer-events: none; font-size: clamp(0.72rem, 0.92cqw, 1rem);
             font-weight: 600; color: #ffffff; opacity: 0; transition: opacity 0.15s; text-shadow: 0 0 6px #2a3e49, 0 0 6px #2a3e49, 0 0 2px #2a3e49; }
.kota.kiri span { left: auto; right: 1.35rem; text-align: right; }
.kota.tampak span, .kota:hover span { opacity: 1; }
.kota:hover span { background: #f4f7f5; color: #1d2e37; text-shadow: none; box-shadow: 0 0.4rem 1.2rem #16252d66; border-radius: 0.5rem; padding: 0.4rem 0.7rem; }
.kota i { display: block; font-style: normal; font-weight: 400; font-size: 0.86em; color: #b9c9d1; }
.kota:hover i { color: #4c626d; }
.kota.puncak span { font-size: clamp(0.85rem, 1.2cqw, 1.35rem); font-weight: 700; }
.kota.puncak i { color: #ffc7b6; font-size: 0.7em; }
.kota.puncak:hover i { color: #b03a28; }
.peta-ket { position: absolute; right: var(--tepi); top: 4.2rem; z-index: 2; text-align: right; color: #b9c9d1;
            font-size: 0.82rem; line-height: 1.6; }
.peta-ket b { color: #ffffff; font-weight: 600; }
.peta-skala { height: 0.5rem; border-radius: 99px; margin: 0.55rem 0 0.25rem;
              background: linear-gradient(90deg, #629fc6, #7dbfde 28%, #aedcef 64%, #ecf8fc); }
.peta-ujung { display: flex; justify-content: space-between; font-size: 0.78rem; }

/* Kartu angka: tiap ukuran punya warna sendiri, dengan grafik mini di bawahnya */
[class*="st-key-angka_"] { background: linear-gradient(150deg, var(--dasar), var(--ujung) 80%);
                           border-radius: 1.5rem; padding: 1.4rem 1.6rem 1.3rem; gap: 0.3rem; }
[class*="st-key-angka_"] [data-testid="stMetricValue"] { font-size: clamp(1.9rem, 3cqw, 3.6rem); font-weight: 700; letter-spacing: -0.055em;
                                                         line-height: 1.15; }
[class*="st-key-angka_"] [data-testid="stMetricLabel"], [class*="st-key-angka_"] [data-testid="stCaptionContainer"] { color: #d5e0e5; }
[class*="st-key-angka_kpi_"] { --dasar: #3f6a80; --ujung: #30454f; }
[class*="st-key-angka_model_"] { --dasar: #2c4f61; --ujung: #1f303a; }
.mini { display: flex; align-items: flex-end; gap: 2px; height: 3rem; margin-top: 0.7rem; }
.mini span { flex: 1; min-width: 1px; border-radius: 2px 2px 0 0; opacity: 0.6; }
.mini span.atas { opacity: 1; }
.mini-titik { display: grid; grid-template-columns: repeat(19, 1fr); gap: 0.3rem; height: 3rem; align-content: end; margin-top: 0.7rem; }
.mini-titik span { aspect-ratio: 1; border-radius: 50%; background: #3a525f; }
.mini-titik span.nyala { background: #8cc7e2; }

/* Tab sebagai tombol navigasi di tengah */
[data-testid="stTabs"] { margin-top: 2rem; }
[data-testid="stTabs"] [role="tablist"] { gap: 0.25rem; background: #263a45; border-radius: 99px; padding: 0.4rem;
                                          width: fit-content; max-width: 100%; margin: 0 auto 1.25rem; }
[data-testid="stTab"] { padding: 0.65rem 1.35rem; border-radius: 99px; height: auto; color: #b9c9d1; }
[data-testid="stTab"]:hover { background: #2c414d; color: #ffffff; }
[data-testid="stTab"][aria-selected="true"] { background: #8cc7e2; color: #16252d; }
[data-testid="stTab"] .react-aria-SelectionIndicator { display: none; }
[data-testid="stTab"] p { font-weight: 600; font-size: 0.93rem; }

/* Panel: grafik di kiri, insight di kanan */
[data-testid="stTabs"] h3 { font-size: clamp(1.7rem, 2.7cqw, 3rem); font-weight: 700; letter-spacing: -0.045em; padding-bottom: 0.4rem; }
[class*="st-key-panel_"] { background: #1f303a; border-radius: 1.75rem; padding: 1.75rem; }
[class*="st-key-narasi_"] { background: radial-gradient(120% 70% at 100% 0%, #4f6d3e99 0%, transparent 75%), #283d48;
                            border-radius: 1.25rem; padding: 1.6rem; gap: 0.8rem; }
[class*="st-key-narasi_"] p { font-size: 0.9rem; line-height: 1.7; color: #d5e0e5; }
[class*="st-key-narasi_"] [data-testid="stCaptionContainer"] p { font-size: 0.76rem; color: #d5e0e5; }
.narasi-judul { font-size: 1.15rem; font-weight: 600; line-height: 1.35; color: #ffffff; text-wrap: balance; }
.sorot { color: #c0dc9b; font-size: clamp(1.8rem, 2.5cqw, 3.2rem); font-weight: 700; letter-spacing: -0.06em; line-height: 1.05;
         margin-top: 1.4rem; }
.sorot-ket { color: #d5e0e5; font-size: 0.85rem; margin-top: 0.3rem; }

/* Efek gerak. Semuanya CSS, jadi tidak memperlambat perhitungan data */
@property --sudut { syntax: "\\3c angle>"; inherits: false; initial-value: 0deg; }
@keyframes putar { to { --sudut: 360deg; } }
@keyframes masuk { from { opacity: 0; transform: translateY(2.5rem); } }
@keyframes bangkit { from { opacity: 0; transform: perspective(1400px) rotateX(48deg) translateY(12%) scale(0.86); } }
@keyframes pudar { from { opacity: 0; } }
@keyframes tumbuh { from { transform: scaleY(0); } }
@keyframes nyalakan { from { opacity: 0; transform: scale(0); } }
@keyframes kilap { 0%, 60% { transform: translateX(-130%) skewX(-18deg); } 100% { transform: translateX(330%) skewX(-18deg); } }
@keyframes sambar { 0% { opacity: 0; } 1% { opacity: 0.55; } 3% { opacity: 0.08; } 4% { opacity: 0.32; } 11%, 100% { opacity: 0; } }
@keyframes gambar-garis { from { clip-path: inset(-20% 100% -20% 0); } to { clip-path: inset(-20% -5% -20% 0); } }
.pembuka-teks h1 { animation: masuk 1.1s cubic-bezier(0.2, 0.8, 0.2, 1) both; }
.pembuka-teks p { animation: masuk 1.1s cubic-bezier(0.2, 0.8, 0.2, 1) 0.2s both; }
.peta-ket { animation: masuk 1.1s cubic-bezier(0.2, 0.8, 0.2, 1) 0.4s both; }
.peta { animation: bangkit 1.5s cubic-bezier(0.2, 0.8, 0.2, 1) both; transform-origin: 50% 80%; }
.kota.tampak span { animation: nyalakan 0.6s cubic-bezier(0.2, 0.8, 0.2, 1) var(--label) backwards; transform-origin: 0 50%; }
/* Sapuan radar berpusat di kota pemegang rekor hujan */
.radar { position: absolute; width: 64%; aspect-ratio: 1; transform: translate(-50%, -50%) scaleY(0.52); pointer-events: none; border-radius: 50%;
         background: repeating-radial-gradient(circle, transparent 0 12.3%, #8cc7e21f 12.4% 12.5%),
                     conic-gradient(from var(--sudut), transparent 0 92%, #8cc7e203 93%, #8cc7e22e 99.7%, #8cc7e24d 100%);
         -webkit-mask: radial-gradient(circle, #000 25%, transparent 70%); mask: radial-gradient(circle, #000 25%, transparent 70%);
         animation: pudar 0.8s ease-out var(--label) backwards, putar 7s linear var(--label) infinite; }
.sambaran { position: absolute; inset: 0; pointer-events: none; opacity: 0; animation: sambar 7s linear var(--petir) infinite;
            background: radial-gradient(60% 80% at 52% 45%, #ffffff, transparent); }
/* Kartu: garis cahaya berkeliling di tepi, kilap melintas, dan terangkat saat disorot */
[class*="st-key-angka_"] { position: relative; overflow: hidden; animation: masuk 0.9s cubic-bezier(0.2, 0.8, 0.2, 1) both;
                           transition: transform 0.35s, box-shadow 0.35s; }
.st-key-angka_kpi_1 { animation-delay: 0.12s; } .st-key-angka_kpi_2 { animation-delay: 0.24s; } .st-key-angka_kpi_3 { animation-delay: 0.36s; }
[class*="st-key-angka_"]:hover { transform: perspective(900px) rotateX(5deg) translateY(-8px); box-shadow: 0 1.2rem 2.4rem #16252d73; }
[class*="st-key-angka_"]::before { content: ""; position: absolute; inset: 0; border-radius: inherit; padding: 1px; pointer-events: none;
    background: conic-gradient(from var(--sudut), transparent 0 62%, #8cc7e2 92%, transparent 100%);
    -webkit-mask: linear-gradient(#000 0 0) content-box exclude, linear-gradient(#000 0 0); mask: linear-gradient(#000 0 0) content-box exclude, linear-gradient(#000 0 0);
    animation: putar 6s linear infinite; }
[class*="st-key-angka_"]::after { content: ""; position: absolute; top: 0; bottom: 0; left: 0; width: 38%; pointer-events: none;
    background: linear-gradient(90deg, transparent, #ffffff1f, transparent); animation: kilap 6s ease-in-out infinite; }
.mini span { transform-origin: bottom; animation: tumbuh 1s cubic-bezier(0.2, 0.8, 0.2, 1) 0.5s backwards; }
.mini-titik span { animation: nyalakan 0.5s cubic-bezier(0.2, 0.8, 0.2, 1) 0.6s backwards; }
/* Grafik garis tergambar dari kiri ke kanan; panel muncul saat digulir */
.js-plotly-plot .scatterlayer { animation: gambar-garis 1.8s cubic-bezier(0.4, 0, 0.2, 1) both; }
[data-testid="stTab"][aria-selected="true"] { box-shadow: 0 0 1.6rem #8cc7e266; }
@supports (animation-timeline: view()) {
  [class*="st-key-panel_"] { animation: masuk linear both; animation-timeline: view(); animation-range: entry 0% entry 35%; }
}
@media (prefers-reduced-motion: reduce) {
  [data-testid="stMain"] *, [data-testid="stMain"] *::before, [data-testid="stMain"] *::after { animation: none !important; }
  .radar { display: none; }
}

/* Dropdown Streamlit adalah kolom teks, jadi kursornya diganti menjadi tangan seperti tombol */
:is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) :is([role="group"], input) { cursor: pointer; }

/* Klik pada kolom dropdown yang sedang terbuka selalu membukanya lagi. Selama terbuka, kolom dibuat tembus klik agar
   klik itu dianggap klik di luar dan menutup daftarnya; tombol hapus pilihan tetap bisa diklik */
:is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]):has(input[aria-expanded="true"]) { cursor: pointer; }
:is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) [role="group"]:has(input[aria-expanded="true"]) { pointer-events: none; }
:is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) [role="group"] button:not([aria-label="Open"]) { pointer-events: auto; }

/* Aksen biru di sidebar memakai teks gelap agar terbaca */
section[data-testid="stSidebar"] [data-tag], section[data-testid="stSidebar"] [data-tag] button { color: #16252d; }
[data-testid="stDateInputCalendar"] td [role="button"][data-selection-start],
[data-testid="stDateInputCalendar"] td [role="button"][data-selection-end] { color: #16252d; }

/* Sidebar filter: panel melayang di kiri dengan garis cahaya di tepinya */
section[data-testid="stSidebar"] h2 { font-size: 1.5rem; font-weight: 700; letter-spacing: -0.04em; padding-top: 0; }
[data-testid="stSidebarUserContent"] { padding: 0 0 2rem; margin: 0 -0.65rem; }
@media (min-width: 1000px) {
  section[data-testid="stSidebar"][data-collapsed="false"] { background: transparent; border: 0 !important; box-shadow: none; }
  section[data-testid="stSidebar"][data-collapsed="false"] > [data-testid="stSidebarContent"] {
    margin: 1rem 0 1rem 1rem; height: calc(100% - 2rem); width: calc(100% - 1rem); border-radius: 1.5rem; border: 1px solid #506b78;
    background: radial-gradient(120% 40% at 0% 0%, #3f6f88 0%, transparent 75%), linear-gradient(#30454f, #263a45); box-shadow: 0 0.8rem 2.4rem #16252d59; }
  section[data-testid="stSidebar"][data-collapsed="false"]::before {
    content: ""; position: absolute; inset: 1rem 0 1rem 1rem; border-radius: 1.5rem; padding: 1px; pointer-events: none; z-index: 1;
    background: conic-gradient(from var(--sudut), transparent 0 70%, #8cc7e2 94%, transparent 100%);
    -webkit-mask: linear-gradient(#000 0 0) content-box exclude, linear-gradient(#000 0 0); mask: linear-gradient(#000 0 0) content-box exclude, linear-gradient(#000 0 0);
    animation: putar 9s linear infinite; }
}
[data-testid="stSidebarResizeHandle"] { background: transparent !important; }
@media (prefers-reduced-motion: reduce) { section[data-testid="stSidebar"]::before { animation: none !important; } }

/* Ukuran di bawah ini mengikuti lebar halaman utama, jadi tetap pas saat sidebar dibuka atau ditutup */
@container utama (min-width: 900px) {
  /* Insight ikut turun saat grafik yang panjang digulir */
  [data-testid="stLayoutWrapper"]:has(> [class*="st-key-narasi_"]) { position: sticky; top: 2rem; }
}
@container utama (max-width: 1000px) {
  .pembuka-teks p { display: none; }
  /* Kartu angka menjadi dua baris agar angkanya tidak terpotong */
  [data-testid="stHorizontalBlock"]:has(> * [class*="st-key-angka_kpi_"]) { flex-wrap: wrap; }
  [data-testid="stHorizontalBlock"]:has(> * [class*="st-key-angka_kpi_"]) > [data-testid="stColumn"] { flex: 1 1 calc(50% - 1rem); min-width: calc(50% - 1rem); }
}
@container utama (max-width: 720px) {
  .pembuka { height: auto; padding: 4rem 0 1rem; }
  .pembuka-teks, .peta, .peta-ket { position: static; }
  .pembuka-teks p { display: block; }
  .pembuka-teks, .peta-ket { padding: 0 var(--tepi); text-align: left; }
  .peta { position: relative; width: 100cqw; left: 0; top: 0; }
  .pembuka::after { display: none; }
  .kota.tampak:not(.puncak) span { opacity: 0; }
  .kota.puncak span { left: auto; right: 1.35rem; text-align: right; }
  [class*="st-key-panel_"] { padding: 1.1rem; border-radius: 1rem; }
}
</style>
""")


# --- Koneksi dan caching ---
# Data per jam tetap di Parquet, tidak dimuat utuh ke memori; yang disimpan di cache hanya hasil agregasi DuckDB per kombinasi filter.
@st.cache_resource(show_spinner="Mengambil dataset dari HuggingFace...")
def koneksi() -> duckdb.DuckDBPyConnection:
    """Satu koneksi DuckDB yang dipakai bersama oleh semua sesi pengguna."""
    # Polars harus dipakai sekali sebelum DuckDB. Tanpa ini server bisa mati (segmentation fault) bila
    # halaman ditutup saat data pertama dimuat, lalu sesi berikutnya memakai Polars di thread lain.
    pl.DataFrame({"a": [1]}).lazy().select(pl.col("a").sum()).collect()

    # Modul berat yang dipakai Plotly dan Streamlit di balik layar dimuat di sini satu kali. Tanpa ini beberapa
    # pengunjung pertama yang datang bersamaan bisa mendapat error "partially initialized module".
    importlib.import_module("pandas")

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


# --- Pembuka ---
# Diisi setelah data sesuai filter tersedia, karena tiang pada peta mengikuti filter
@st.cache_data
def muat_garis_peta() -> dict:
    """Garis pantai Indonesia dan sekitarnya (Natural Earth, domain publik) sebagai path SVG."""
    return json.loads((Path(__file__).parent / "aset" / "peta_indonesia.json").read_text(encoding="utf-8"))


JUDUL = (
    '<div class="pembuka-teks"><h1>Pemantauan Cuaca Ekstrem 38 Provinsi Indonesia</h1>'
    "<p>Suhu, curah hujan, kelembapan, dan kecepatan angin per jam di 38 ibu kota provinsi, 2020–2024.</p></div>"
)
wadah_pembuka = st.container(key="pembuka").empty()


def berhenti(tampilkan_pesan, pesan: str) -> None:
    """Menampilkan judul dan pesan, lalu menghentikan halaman, misalnya saat hasil filter kosong."""
    wadah_pembuka.html(f'<div class="pembuka">{JUDUL}</div>')
    tampilkan_pesan(pesan)
    st.stop()


# --- Sidebar filter ---
st.sidebar.header("Filter data")

pulau_terpilih = st.sidebar.multiselect(
    "Wilayah (pulau)",
    options=list(PULAU),
    placeholder="Semua wilayah",
    help="Kosong berarti semua wilayah. Daftar provinsi di bawahnya ikut menyesuaikan.",
)
kode_tersedia = [kode for pulau in pulau_terpilih or PULAU for kode in PULAU[pulau]]
nama_provinsi = {lok["kode"]: lok["provinsi"] for lok in LOKASI}

provinsi_dipilih = st.sidebar.multiselect(
    "Provinsi",
    options=kode_tersedia,
    format_func=lambda kode: nama_provinsi[kode],
    placeholder="Semua provinsi",
    help="Kosong berarti semua provinsi di wilayah terpilih.",
)
provinsi_terpilih = provinsi_dipilih or kode_tersedia

rentang_tanggal = st.sidebar.date_input(
    "Rentang tanggal",
    value=(TANGGAL_AWAL, TANGGAL_AKHIR),
    min_value=TANGGAL_AWAL,
    max_value=TANGGAL_AKHIR,
    format="DD/MM/YYYY",
)

label_indikator = st.sidebar.selectbox("Indikator utama", options=list(INDIKATOR))

ambang_hujan = st.sidebar.slider(
    "Ambang ekstrem (mm)",
    min_value=50,
    max_value=200,
    value=100,
    step=10,
    help="BMKG: hujan lebat 50–100 mm/hari, sangat lebat > 100 mm/hari, ekstrem > 150 mm/hari.",
)

# date_input mengembalikan satu tanggal selama pengguna baru memilih tanggal awal, atau kosong bila dihapus
if len(rentang_tanggal) != 2:
    berhenti(st.info, "Pilih tanggal awal dan tanggal akhir di sidebar untuk menampilkan data.")
tanggal_mulai, tanggal_selesai = rentang_tanggal

filter_aktif = {
    # Diurutkan agar pilihan yang sama selalu memakai cache yang sama
    "provinsi": tuple(sorted(nama_provinsi[kode] for kode in provinsi_terpilih)),
    "tanggal_mulai": tanggal_mulai,
    "tanggal_selesai": tanggal_selesai,
    "indikator": INDIKATOR[label_indikator],
    "ambang_hujan": ambang_hujan,
}

# --- Data sesuai filter ---
try:
    df_harian = muat_harian(filter_aktif["provinsi"], tanggal_mulai, tanggal_selesai)
    kpi = muat_kpi(filter_aktif["provinsi"], tanggal_mulai, tanggal_selesai, ambang_hujan)
except duckdb.Error:
    berhenti(st.error, "Dataset di HuggingFace belum bisa dibaca. Periksa koneksi internet, lalu muat ulang halaman.")

if df_harian.is_empty():
    berhenti(st.warning, "Tidak ada data untuk kombinasi filter ini. Ubah provinsi atau rentang tanggal di sidebar.")

def tampilkan(wadah, fig, tinggi: int = 420) -> None:
    """Menampilkan grafik Plotly di dalam wadah dengan format angka Indonesia dan gaya yang seragam."""
    fig.update_layout(height=tinggi, separators=",.", margin={"l": 10, "r": 10, "t": 60, "b": 10})
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", title_font_size=16)
    fig.update_layout(barcornerradius=4, title_font_weight=600)
    fig.update_layout(modebar={"bgcolor": "rgba(0,0,0,0)", "color": "#b9c9d1", "activecolor": "#8cc7e2"})
    wadah.plotly_chart(fig, width="stretch")


def kolom_grafik(kunci: str) -> tuple:
    """Satu panel berisi grafik di kiri dan insight di kanan. Di layar sempit keduanya bertumpuk."""
    return st.container(key=f"panel_{kunci}").columns([2.6, 1], gap="large")


def narasi(wadah, kunci: str, judul: str, sorot: str, sorot_ket: str, isi: str) -> None:
    """Kotak insight dengan satu angka utama. Angkanya dari data lengkap, jadi tidak berubah mengikuti filter."""
    with wadah.container(key=f"narasi_{kunci}"):
        st.html(f'<div class="narasi-judul">{judul}</div><div class="sorot">{sorot}</div><div class="sorot-ket">{sorot_ket}</div>')
        st.markdown(isi)
        st.caption("Berdasarkan data lengkap 2020–2024 di 38 ibu kota provinsi, tidak mengikuti filter.")


def angka(nilai: float, desimal: int = 0) -> str:
    """Format angka Indonesia: titik untuk ribuan, koma untuk desimal."""
    return f"{nilai:,.{desimal}f}".translate(str.maketrans(",.", ".,"))


HARI_LEBAT = 50  # mm/hari, batas bawah kategori hujan lebat BMKG
KEMIRINGAN = 0.62  # peta dipipihkan agar tampak dilihat dari samping atas
TINGGI_TIANG = 200
WAKTU_PEMBUKA = (1.6, 4.0)  # detik mulai munculnya cahaya kota dan hujan saat halaman baru dibuka


@st.cache_data(show_spinner=False)
def gambar_pulau() -> str:
    """Pulau berhutan dengan pantai pasir dan laut dangkal. Dipisah dari cahaya dan hujan karena tidak bergerak."""
    # Satu petak kecil berisi pohon acak diulang sebagai motif, jadi gambarnya tetap ringan
    acak, petak = random.Random(38), 90
    pohon = []
    for _ in range(140):
        x, y, r = acak.uniform(0, petak), acak.uniform(0, petak), acak.uniform(2.6, 5)
        warna = acak.choice(("#4d6a37", "#587840", "#66874a", "#749656"))
        # Pohon di tepi petak digambar juga di sisi seberangnya agar sambungan motif tidak terlihat
        for dx in (-petak, 0, petak):
            for dy in (-petak, 0, petak):
                if -8 < x + dx < petak + 8 and -8 < y + dy < petak + 8:
                    pohon.append((y + dy, x + dx, r, warna))
    hutan = "".join(
        f'<circle cx="{x:.1f}" cy="{y + r * 0.45:.1f}" r="{r:.1f}" fill="#33482a" fill-opacity=".55"/>'
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{warna}"/>'
        f'<circle cx="{x - r * 0.25:.1f}" cy="{y - r * 0.3:.1f}" r="{r * 0.5:.1f}" fill="#a9c67c" fill-opacity=".38"/>'
        for y, x, r, warna in sorted(pohon)
    )
    dangkal = "".join(
        f'<use href="#pulau" stroke="#6fb9d6" stroke-width="{lebar}" stroke-opacity="{pekat}"/>'
        for lebar, pekat in ((30, 0.1), (18, 0.14), (9, 0.25))
    )
    # Beberapa lapis garis pantai yang digeser ke bawah menjadi tebing dan bayangan pulau
    tebing = "".join(
        f'<use href="#pulau" y="{t}" fill="{warna}" fill-opacity="{pekat}"/>'
        for t, warna, pekat in ((15, "#1f3b4a", 0.55), (8, "#86745f", 1), (4, "#b59d7d", 1))
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-10 -190 970 440"><defs>'
        f'<path id="pulau" stroke-linejoin="round" d="{muat_garis_peta()["indonesia"]}"/>'
        f'<pattern id="hutan" width="{petak}" height="{petak}" patternUnits="userSpaceOnUse" '
        f'patternTransform="scale(.8 {0.8 / KEMIRINGAN:.3f})"><rect width="{petak}" height="{petak}" fill="#4a6535"/>{hutan}</pattern></defs>'
        f'<g transform="scale(1 {KEMIRINGAN})"><g fill="none">{dangkal}</g>{tebing}'
        '<use href="#pulau" fill="none" stroke="#dcc9a3" stroke-width="3"/><use href="#pulau" fill="url(#hutan)"/></g></svg>'
    )
    return base64.b64encode(svg.encode()).decode()


def peta_pembuka(df: pl.DataFrame, kpi: dict, baru_dibuka: bool) -> str:
    """Peta 3D sesuai filter: tinggi tiang adalah jumlah hari hujan lebat, tiang merah rekor hujan harian.

    Saat halaman baru dibuka, isinya muncul bertahap: pulau, lalu cahaya kota, lalu awan dan hujan.
    """
    mulai_cahaya, mulai_hujan = WAKTU_PEMBUKA if baru_dibuka else (0, 0)
    garis = muat_garis_peta()
    kota = (
        df.group_by("kota", "provinsi", "lat", "lon")
        .agg((pl.col("hujan_mm") >= HARI_LEBAT).sum().alias("hari"), pl.col("hujan_mm").mean().alias("rata"))
        .sort("hari", "kota", descending=[True, False])
    )
    terbanyak = max(kota["hari"].max(), 1)
    tiang, label, posisi_label, gradien, rekor = [], [], [], [], []
    for urutan, k in enumerate(kota.iter_rows(named=True)):
        x = (k["lon"] - garis["lon_kiri"]) * garis["skala"]
        y = (garis["lat_atas"] - k["lat"]) * garis["skala"] * KEMIRINGAN
        tinggi = 4 + (TINGGI_TIANG - 4) * k["hari"] / terbanyak
        puncak = k["kota"] == kpi["kota_hujan_maks"]
        # Warna tiang mengikuti skala radar yang sama dengan keterangan di pojok kanan
        nyala = WARNA_EKSTREM if puncak else sample_colorscale(SKALA_HUJAN, 0.3 + 0.7 * k["hari"] / terbanyak)[0]
        warna = str(urutan)
        gradien.append((warna, nyala))
        # Tiang muncul bergantian dari barat ke timur
        tunda = f"animation-delay:{mulai_cahaya + x / 950:.2f}s"
        gambar = (
            f'<ellipse class="nyala" style="{tunda}" cx="{x:.1f}" cy="{y:.1f}" rx="{22 if puncak else 15}" ry="{10 if puncak else 7}" fill="url(#alas-{warna})"/>'
            f'<rect class="tiang" style="{tunda}" x="{x - 7:.1f}" y="{y - tinggi:.1f}" width="14" height="{tinggi:.1f}" fill="url(#pendar-{warna})"/>'
            f'<rect class="tiang" style="{tunda}" x="{x - 2.2:.1f}" y="{y - tinggi:.1f}" width="4.4" height="{tinggi:.1f}" rx="2.2" fill="url(#tiang-{warna})"/>'
            f'<circle class="ujung" style="{tunda}" cx="{x:.1f}" cy="{y - tinggi:.1f}" r="{5 if puncak else 3.4}" fill="{"#f27a5a" if puncak else nyala}"/>'
        )
        if tinggi > 30:  # butir cahaya yang terus naik di sepanjang tiang
            gambar += (
                f'<g style="transform:translateY({-tinggi:.0f}px)"><circle class="butir" style="--turun:{tinggi:.0f}px;'
                f'animation-delay:{mulai_cahaya + 1.2 + urutan * 0.37 % 2.6:.2f}s" cx="{x:.1f}" cy="{y:.1f}" r="2.6"/></g>'
            )
        if puncak:
            rekor.append((x, y))
            gambar += f'<g class="nyala" style="{tunda}">' + "".join(
                f'<ellipse class="gelombang" style="animation-delay:{mulai_cahaya + d}s" cx="{x:.1f}" cy="{y:.1f}" rx="16" ry="7.5"/>'
                for d in (0, 1.2)
            ) + "</g>"
        tiang.append((k["lat"], gambar))

        # Nama tiga kota teratas dan kota rekor selalu tampak bila tidak bertabrakan; yang lain saat disorot kursor
        atas = y - tinggi
        tampak = puncak or (
            urutan < 3 and k["hari"] > 0 and all(abs(x - a) > 170 or abs(atas - b) > 26 for a, b in posisi_label)
        )
        if tampak:
            posisi_label.append((x, atas))
        if puncak:
            isi = (
                f'{k["kota"]}, {angka(kpi["hujan_harian_maks"], 1)} mm sehari'
                f'<i>rekor hujan tertinggi, {kpi["tanggal_hujan_maks"]:%d/%m/%Y}</i>'
            )
        else:
            isi = f'{k["kota"]}<i>{k["hari"]} hari hujan lebat</i>'
        kelas = f'kota{" tampak" if tampak else ""}{" puncak" if puncak else ""}{" kiri" if x > 780 else ""}'
        label.append(
            f'<div class="{kelas}" style="left:{(x + 10) / 970:.2%};top:{(atas + 190) / 440:.2%}"><span>{isi}</span></div>'
        )

    petir = ""
    for x, y in rekor:
        awan = "".join(
            f'<ellipse cx="{x + dx}" cy="{dy}" rx="{rx}" ry="{ry}" fill="url(#awan)"/>'
            for dx, dy, rx, ry in ((-130, -142, 105, 24), (-35, -146, 130, 31), (35, -138, 85, 21), (-70, -129, 80, 18))
        )
        jalur = f"M{x + 34:.0f} -132l-22 {(y + 132) * 0.32:.0f}l17 -5l-26 {(y + 132) * 0.33:.0f}l15 -5L{x:.0f} {y - 8:.0f}"
        petir = f'<g class="nyala" style="animation-delay:{mulai_hujan}s"><g class="arak">{awan}</g></g><g class="petir"><path d="{jalur}" stroke="#ffe9b0" stroke-width="7" stroke-opacity=".25"/><path d="{jalur}" stroke="#fff6dc" stroke-width="2"/></g>'

    acak = random.Random(38)  # angka tetap agar gambar tidak berubah setiap halaman dihitung ulang
    # Saat baru dibuka tetes hujan turun satu per satu; setelah itu hujan langsung merata
    tunda_hujan = [mulai_hujan + 0.5 + acak.uniform(0, 2) if baru_dibuka else -acak.uniform(0, 2) for _ in range(25)]
    hujan = "".join(
        f'<path class="hujan" style="animation-delay:{tunda:.2f}s;animation-duration:{acak.uniform(0.9, 1.7):.2f}s" '
        f'd="M{acak.uniform(0, 1040):.0f} -230l-7 26"/>'
        for tunda in tunda_hujan
    )
    burung = "".join(
        f'<path d="M{x} {y}q{u} {-1.3 * u:.1f} {2 * u} 0q{u} {-1.3 * u:.1f} {2 * u} 0"/>'
        for x, y, u in ((372, -78, 4), (401, -92, 5), (423, -72, 3.5), (445, -86, 4.5), (459, -64, 3))
    )
    warna = "".join(
        f'<linearGradient id="tiang-{n}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{a}"/>'
        f'<stop offset="1" stop-color="{a}" stop-opacity=".25"/></linearGradient>'
        f'<linearGradient id="pendar-{n}"><stop offset="0" stop-color="{a}" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="{a}" stop-opacity=".28"/><stop offset="1" stop-color="{a}" stop-opacity="0"/></linearGradient>'
        f'<radialGradient id="alas-{n}"><stop offset="0" stop-color="{a}" stop-opacity=".5"/>'
        f'<stop offset="1" stop-color="{a}" stop-opacity="0"/></radialGradient>'
        for n, a in gradien
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-10 -190 970 440"><style>'
        ".tiang{transform-box:fill-box;transform-origin:bottom;animation:naik 1.1s cubic-bezier(.2,.8,.2,1) both}"
        ".ujung{animation:muncul .9s ease-out both}.hujan{stroke:#d5e6ee;stroke-opacity:.4;animation:jatuh 1.3s linear infinite}"
        ".burung{fill:none;stroke:#ffffff;stroke-opacity:.85;stroke-width:1.3;stroke-linecap:round}"
        ".butir{fill:#ffffff;opacity:0;animation:luncur 2.6s ease-in infinite}"
        "@keyframes luncur{0%{transform:translateY(var(--turun));opacity:0}15%{opacity:1}85%{opacity:1}100%{transform:none;opacity:0}}"
        ".arak{animation:arak 26s ease-in-out infinite alternate}@keyframes arak{from{transform:translateX(-45px)}to{transform:translateX(45px)}}"
        ".gelombang{fill:none;stroke:#f27a5a;stroke-width:1.4;transform-box:fill-box;transform-origin:center;"
        "animation:sebar 2.4s ease-out infinite}"
        f".petir{{fill:none;stroke-linejoin:round;opacity:0;animation:kilat 7s linear {mulai_hujan + 1.5}s infinite}}"
        "@keyframes kilat{0%{opacity:0}1%{opacity:1}5%{opacity:.7}12%,100%{opacity:0}}"
        ".nyala{animation:pudar .9s ease-out backwards}@keyframes pudar{from{opacity:0}}"
        "@keyframes naik{from{transform:scaleY(0)}}@keyframes muncul{0%,70%{opacity:0}}"
        "@keyframes jatuh{to{transform:translate(-125px,480px)}}@keyframes sebar{from{transform:scale(.6)}to{transform:scale(3.4);opacity:0}}"
        "@media(prefers-reduced-motion:reduce){*{animation:none!important}.hujan,.petir{display:none}}"
        f"</style><defs>{warna}"
        '<radialGradient id="awan"><stop offset="0" stop-color="#f3f7f9" stop-opacity=".6"/>'
        '<stop offset="1" stop-color="#f3f7f9" stop-opacity="0"/></radialGradient></defs>'
        + f'<g class="nyala" style="animation-delay:{mulai_hujan}s"><g class="arak burung">{burung}</g></g>'
        + hujan
        + petir
        # Kota di utara digambar lebih dulu agar tiang di depannya menutupi
        + "".join(g for _, g in sorted(tiang, key=lambda t: -t[0]))
        + "</svg>"
    )
    gambar = base64.b64encode(svg.encode()).decode()
    radar = "".join(
        f'<div class="radar" style="left:{(x + 10) / 970:.2%};top:{(y + 190) / 440:.2%}"></div>' for x, y in rekor
    )
    return (
        f'<div class="peta"><img src="data:image/svg+xml;base64,{gambar_pulau()}" alt="">'
        f'<img src="data:image/svg+xml;base64,{gambar}" '
        f'alt="Peta jumlah hari hujan lebat di ibu kota provinsi">{radar}{"".join(label)}</div>'
        f'<div class="peta-ket"><b>Hari hujan lebat per kota</b><br>{HARI_LEBAT} mm/hari atau lebih, sesuai filter'
        f'<div class="peta-skala"></div><div class="peta-ujung"><span>0</span><span>{kota["hari"].max()} hari</span></div></div>'
    )


# Pembuka bertahap hanya diputar saat halaman baru dibuka, agar pengguna tidak menunggu setiap kali mengganti filter
data_peta = (filter_aktif["provinsi"], tanggal_mulai, tanggal_selesai)
if st.session_state.setdefault("data_peta_awal", data_peta) != data_peta:
    st.session_state["data_peta_awal"] = None
baru_dibuka = st.session_state["data_peta_awal"] is not None
mulai_cahaya, mulai_hujan = WAKTU_PEMBUKA if baru_dibuka else (0, 0)
wadah_pembuka.html(
    f'<div class="pembuka" style="--label:{mulai_cahaya + 1.5}s;--petir:{mulai_hujan + 1.5}s">{JUDUL}'
    f'{peta_pembuka(df_harian, kpi, baru_dibuka)}<div class="sambaran"></div></div>'
)

# --- Kartu KPI ---
def grafik_mini(nilai: list, warna: str, dasar: float = 0) -> str:
    """Batang kecil per bulan untuk kartu KPI; bulan tertinggi dibuat paling terang."""
    puncak = max(nilai)
    jangkauan = (puncak - dasar) or 1
    return '<div class="mini">' + "".join(
        f'<span class="{"atas" if n == puncak and n > dasar else ""}" style="background:{warna};height:{max((n - dasar) / jangkauan * 100, 4):.0f}%"></span>'
        for n in nilai
    ) + "</div>"


df_bulan = (
    df_harian.group_by(pl.col("tanggal").dt.truncate("1mo").alias("bulan"))
    .agg(
        pl.col("hujan_mm").max().alias("hujan"),
        pl.col("suhu_maks").max().alias("suhu"),
        (pl.col("hujan_mm") > ambang_hujan).sum().alias("ekstrem"),
    )
    .sort("bulan")
)
kpi_1, kpi_2, kpi_3, kpi_4 = (
    kol.container(key=f"angka_kpi_{i}", height="stretch") for i, kol in enumerate(st.columns(4, gap="medium"))
)
with kpi_1:
    st.metric("Hujan harian tertinggi", f"{angka(kpi['hujan_harian_maks'], 1)} mm", icon=":material/rainy:")
    st.caption(f"{kpi['kota_hujan_maks']}, {kpi['tanggal_hujan_maks']:%d/%m/%Y}")
    st.html(grafik_mini(df_bulan["hujan"].to_list(), WARNA_EKSTREM))
with kpi_2:
    st.metric("Suhu tertinggi", f"{angka(kpi['suhu_maks'], 1)} °C", icon=":material/thermostat:")
    st.caption(f"{kpi['kota_suhu_maks']}, {kpi['tanggal_suhu_maks']:%d/%m/%Y}")
    # Dasar batang dimulai sedikit di bawah bulan terdingin agar selisih suhu antarbulan terlihat
    st.html(grafik_mini(df_bulan["suhu"].to_list(), "#8cc7e2", df_bulan["suhu"].min() - 1))
with kpi_3:
    st.metric(
        "Hari hujan ekstrem",
        angka(kpi["hari_ekstrem"]),
        icon=":material/thunderstorm:",
        help="Dihitung per kota: dua kota yang melewati ambang pada tanggal yang sama dihitung dua hari.",
    )
    st.caption(f"Hujan di atas {ambang_hujan} mm/hari")
    st.html(grafik_mini(df_bulan["ekstrem"].to_list(), "#8cc7e2"))
with kpi_4:
    st.metric("Provinsi dipilih", f"{len(provinsi_terpilih)} dari 38", icon=":material/location_on:")
    st.caption(f"Dari {angka(kpi['total_baris_jam'])} data per jam")
    st.html('<div class="mini-titik">' + "".join(
        f'<span class="{"nyala" if lok["provinsi"] in filter_aktif["provinsi"] else ""}"></span>' for lok in LOKASI
    ) + "</div>")

# --- Tab utama ---
tab_tren, tab_ekstrem, tab_peta, tab_prediksi, tab_tabel = st.tabs(
    [
        ":material/show_chart: Tren",
        ":material/thunderstorm: Ekstrem & Anomali",
        ":material/map: Peta",
        ":material/thermostat: Prediksi Suhu",
        ":material/table: Tabel",
    ]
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

    kartu, sisi = kolom_grafik("tren")
    if df_tren.is_empty():
        kartu.info("Rentang tanggal terlalu pendek untuk rata-rata ini. Perpanjang rentang atau pilih tampilan Harian.")
    else:
        fig = px.line(
            df_tren,
            x="tanggal",
            y=sumbu_y,
            color="provinsi",
            color_discrete_sequence=WARNA_KATEGORI if banding else [SKALA_INDIKATOR[kolom][2]],
            category_orders={"provinsi": banding},
            title=f"{label_indikator}: {tampilan.lower()}",
            labels={"tanggal": "Tanggal", sumbu_y: label_indikator, "provinsi": "Provinsi"},
            markers=tampilan == "Rata-rata bulanan",
            render_mode="svg",  # isian gradasi hanya didukung grafik SVG
        )
        fig.update_traces(line_width=2, hovertemplate="%{y:,.1f}")
        if not banding:
            terang = SKALA_INDIKATOR[kolom][3]
            rendah, tinggi = df_tren[sumbu_y].min(), df_tren[sumbu_y].max()
            jarak = (tinggi - rendah) or 1
            fig.update_traces(
                line_color=terang, line_width=2.5, fill="tozeroy",
                fillgradient={
                    "type": "vertical", "start": rendah - 0.15 * jarak, "stop": tinggi,
                    "colorscale": [[0, "rgba(31,48,58,0)"], [1, SKALA_INDIKATOR[kolom][1]]],
                },
            )
            fig.update_yaxes(range=[rendah - 0.15 * jarak, tinggi + 0.18 * jarak])
            # Tandai titik tertinggi dan terendah pada data yang sedang ditampilkan
            for nilai, kata, geser in ((tinggi, "Tertinggi", 20), (rendah, "Terendah", -20)):
                hari_itu = df_tren.filter(pl.col(sumbu_y) == nilai)["tanggal"][0]
                fig.add_scatter(
                    x=[hari_itu], y=[nilai], mode="markers", showlegend=False, hoverinfo="skip",
                    marker={"size": 11, "color": "#8cc7e2", "line": {"color": WARNA_KARTU, "width": 2}},
                )
                fig.add_annotation(
                    x=hari_itu, y=nilai, text=f"{kata} <b>{angka(nilai, 1)}</b>", showarrow=False, yshift=geser,
                    font={"size": 13, "color": "#ffffff"},
                )
        fig.update_layout(
            hovermode="x unified",
            showlegend=bool(banding),
            legend={"orientation": "h", "y": 1, "yanchor": "bottom", "x": 0, "title": None},
        )
        fig.update_xaxes(hoverformat="%d/%m/%Y")
        tampilkan(kartu, fig, tinggi=500)

    narasi(
        sisi,
        "tren",
        "Kemarau 2023 paling kering dalam lima tahun",
        "3,1 mm/hari",
        "titik terendah hujan 30 hari, Agustus 2023",
        "Rata-rata hujan 30 hari turun sampai 3,1 mm/hari pada Agustus 2023, terendah selama 2020–2024. "
        "Pada 2022 titik terendahnya masih 6,9 mm/hari. Kondisi ini bertepatan dengan El Niño 2023. "
        "Hujan kemudian naik lagi sampai 12,0 mm/hari pada akhir Januari 2024, yang tertinggi dalam lima tahun.",
    )

    # Kalender tahun x bulan: pola musim dan tahun yang menyimpang terlihat sekaligus
    df_kalender = (
        df_harian.group_by(pl.col("tanggal").dt.year().alias("tahun"), pl.col("tanggal").dt.month().alias("bulan"))
        .agg(pl.col(kolom).mean().alias("nilai"))
        .sort("tahun", "bulan")
    )
    tahun = df_kalender["tahun"].unique().sort().to_list()
    isi = {(t, b): n for t, b, n in df_kalender.iter_rows()}
    fig = go.Figure(
        go.Heatmap(
            z=[[isi.get((t, b)) for b in range(1, 13)] for t in tahun],
            x=BULAN,
            y=[str(t) for t in tahun],
            colorscale=SKALA_INDIKATOR[kolom],
            texttemplate="%{z:.1f}",
            textfont={"size": 13},
            xgap=5,
            ygap=5,
            hovertemplate="%{x} %{y}<br>%{z:,.1f}<extra></extra>",
            colorbar={"thickness": 10, "outlinewidth": 0},
        )
    )
    fig.update_layout(title=f"Kalender {label_indikator[0].lower() + label_indikator[1:]}: rata-rata per bulan")
    fig.update_xaxes(title="Bulan", showgrid=False)
    fig.update_yaxes(title="Tahun", type="category", autorange="reversed", showgrid=False)
    tampilkan(st.container(key="panel_kalender"), fig, tinggi=170 + 52 * len(tahun))

with tab_ekstrem:
    st.subheader("Kejadian Hujan Ekstrem dan Anomali")
    df_kategori = muat_kategori_hujan(filter_aktif["provinsi"], tanggal_mulai, tanggal_selesai).filter(
        pl.col("kategori_hujan") != queries.URUTAN_KATEGORI[0]
    )
    kartu, sisi = kolom_grafik("lebat")
    if df_kategori.is_empty():
        kartu.info("Tidak ada hari dengan hujan lebat (50 mm/hari atau lebih) pada filter ini.")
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
            title="Hari hujan lebat per provinsi, kategori BMKG (mm/hari)",
            labels={"jumlah_hari": "Jumlah hari", "provinsi": "Provinsi", "kategori_hujan": "Kategori"},
        )
        fig.update_traces(marker_line={"color": WARNA_KARTU, "width": 1.5})
        fig.update_layout(legend={"orientation": "h", "y": 1, "yanchor": "bottom", "x": 0, "title": None}, bargap=0.25)
        fig.update_yaxes(title=None, dtick=1)
        tampilkan(kartu, fig, tinggi=160 + 22 * urutan.height)
        tanpa_lebat = len(filter_aktif["provinsi"]) - urutan.height
        if tanpa_lebat:
            kartu.caption(f"{tanpa_lebat} provinsi lain tidak mencatat hari hujan lebat pada filter ini.")

    narasi(
        sisi,
        "lebat",
        "Hujan lebat terpusat di beberapa kota",
        "47 hari",
        "hujan lebat di Jayapura, terbanyak dari 38 kota",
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
    kartu, sisi = kolom_grafik("musim")
    fig = px.imshow(
        df_pivot.select(kolom_bulan).to_numpy(),
        x=[BULAN[int(k) - 1] for k in kolom_bulan],
        y=df_pivot["provinsi"].to_list(),
        color_continuous_scale=SKALA_HUJAN,
        zmin=0,
        aspect="auto",
        title="Rata-rata curah hujan per bulan kalender",
        labels={"x": "Bulan", "y": "Provinsi", "color": "mm/bulan"},
    )
    fig.update_traces(xgap=2, ygap=2, hovertemplate="%{y}, %{x}<br>%{z:,.0f} mm/bulan<extra></extra>")
    fig.update_yaxes(title=None, dtick=1)
    tampilkan(kartu, fig, tinggi=max(300, 160 + 22 * df_pivot.height))
    kartu.caption(
        "Provinsi diurutkan dari barat ke timur. Bulan yang hanya sebagian masuk rentang tanggal "
        "akan terlihat lebih kering dari sebenarnya."
    )
    narasi(
        sisi,
        "musim",
        "Musim hujan tidak datang bersamaan",
        "537 mm/bulan",
        "puncak hujan Ambon, justru pada Juli",
        "Di Kupang (Nusa Tenggara Timur), curah hujan Mei–September hanya 6–21 mm/bulan, padahal Februari mencapai "
        "343 mm. Ambon (Maluku) justru sebaliknya: puncak hujannya pada Juli, 537 mm/bulan, saat Jawa dan Nusa Tenggara "
        "sedang kemarau. Karena itu kesiapsiagaan banjir tidak bisa memakai satu jadwal untuk semua daerah.",
    )

    df_kuartil, df_anomali = ringkas_suhu(filter_aktif["provinsi"], tanggal_mulai, tanggal_selesai)
    kartu, sisi = kolom_grafik("anomali")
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
        marker={"color": WARNA_EKSTREM, "size": 6, "opacity": 0.6},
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
    tampilkan(kartu, fig, tinggi=160 + 22 * df_kuartil.height)
    kartu.caption(
        f"Ditemukan {angka(df_anomali.height)} hari anomali. Hari disebut anomali bila suhunya lebih dari 1,5 kali "
        "rentang antarkuartil (IQR) di luar kotak. Batasnya dihitung per kota, jadi menyesuaikan iklim setempat."
    )
    narasi(
        sisi,
        "anomali",
        "Hari panas tidak biasa menumpuk di 2023 dan 2024",
        "615 dari 686",
        "hari anomali panas terjadi pada 2023 dan 2024",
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
    kartu, sisi = kolom_grafik("peta")
    fig = px.scatter_map(
        df_peta,
        lat="lat",
        lon="lon",
        color="nilai",
        size="ukuran",
        size_max=26,
        color_continuous_scale=SKALA_INDIKATOR[filter_aktif["indikator"]],
        custom_data=["kota", "provinsi", "nilai", "hari_ekstrem"],
        map_style=PETA_BUMI,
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
    # Lingkaran putih di belakang tiap titik agar kota tetap jelas di atas laut dan daratan
    fig.add_scattermap(
        lat=df_peta["lat"],
        lon=df_peta["lon"],
        marker={"size": (26 * (2 * df_peta["ukuran"] / df_peta["ukuran"].max()).sqrt() + 3).to_list(), "color": "#ffffff"},
        hoverinfo="skip",
        showlegend=False,
    )
    fig.data = fig.data[::-1]
    fig.update_traces(marker_opacity=1)
    fig.update_layout(
        coloraxis_colorbar={"orientation": "h", "y": -0.02, "yanchor": "top", "thickness": 12, "title_side": "top"}
    )
    tampilkan(kartu, fig, tinggi=560)
    kartu.caption(
        "Warna menunjukkan rata-rata indikator pada rentang tanggal terpilih. "
        f"Makin besar titik, makin banyak hari dengan hujan di atas {ambang_hujan} mm."
    )
    narasi(
        sisi,
        "peta",
        "Daerah kering pun bisa mengalami hujan paling ekstrem",
        "301,9 mm",
        "hujan sehari di Kupang, 4 April 2021",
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
        kol_rmse, kol_mae, kol_perbaikan = (
            kol.container(key=f"angka_model_{i}", height="stretch")
            for i, kol in enumerate(st.columns(3))
        )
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
            color_discrete_map={"Aktual": "#a9b8c0", "Prediksi": "#8cc7e2"},
            title=f"Suhu maksimum aktual dan prediksi di {provinsi_prediksi}, 2024",
            labels={"tanggal": "Tanggal", "suhu": "Suhu maksimum (°C)", "jenis": ""},
        )
        fig.update_traces(line_width=2, hovertemplate="%{y:,.1f} °C")
        fig.update_layout(
            hovermode="x unified", legend={"orientation": "h", "y": 1, "yanchor": "bottom", "x": 0, "title": None}
        )
        fig.update_xaxes(hoverformat="%d/%m/%Y")
        tampilkan(st.container(key="panel_prediksi"), fig)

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
            color_discrete_map={"Model": WARNA_KATEGORI[0], "Baseline": "#a9b8c0"},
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
        kartu, sisi = kolom_grafik("rmse")
        tampilkan(kartu, fig, tinggi=160 + 26 * df_rmse.height)

        narasi(
            sisi,
            "rmse",
            "Model lebih akurat dari baseline, tetapi meremehkan hari terpanas",
            "−19,4%",
            "kesalahan prediksi (RMSE) dibanding baseline",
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

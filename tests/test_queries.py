"""Test untuk src/queries.py memakai Parquet kecil buatan sendiri.

Data contoh ditulis terpartisi per tahun seperti dataset asli, sehingga test berjalan
di GitHub Actions tanpa internet dan tanpa mengunduh dataset.
"""

from datetime import date, datetime, timedelta

import duckdb
import polars as pl
import pytest

from src import queries as q

# Total hujan harian (mm) per kota untuk 30 Desember 2022 s.d. 2 Januari 2023
HUJAN_HARIAN = {
    "aceh": [0, 49.9, 50, 100],
    "bali": [100.1, 150, 150.1, 0],
}
KOTA = {"aceh": ("Aceh", "Banda Aceh"), "bali": ("Bali", "Denpasar")}


@pytest.fixture
def con(tmp_path):
    baris = []
    for kode, hujan_per_hari in HUJAN_HARIAN.items():
        provinsi, kota = KOTA[kode]
        for hari, hujan in enumerate(hujan_per_hari):
            for jam in range(24):
                waktu = datetime(2022, 12, 30) + timedelta(days=hari, hours=jam)
                baris.append({
                    "waktu": waktu, "kode": kode, "provinsi": provinsi, "kota": kota,
                    "lat": 1.0, "lon": 100.0, "zona_waktu": "Asia/Jakarta",
                    "suhu_c": 20.0 + jam / 2,
                    "curah_hujan_mm": float(hujan) if jam == 15 else 0.0,
                    "kelembapan_pct": 80.0, "kecepatan_angin_kmh": 10.0,
                    "tahun": waktu.year,
                })
    df = pl.DataFrame(baris)
    folder = (tmp_path / "cuaca").as_posix()
    penulis = duckdb.connect()
    penulis.register("df_contoh", df)
    penulis.execute(f"COPY (SELECT * FROM df_contoh) TO '{folder}' (FORMAT PARQUET, PARTITION_BY (tahun))")
    return q.buat_koneksi(f"{folder}/**/*.parquet")


def test_harian_menjumlahkan_hujan_per_kota_per_hari(con):
    hasil = q.query_harian(con)
    assert hasil.height == 8
    assert hasil.filter(pl.col("kode") == "aceh")["hujan_mm"].to_list() == [0, 49.9, 50, 100]
    assert hasil["suhu_maks"].unique().to_list() == [31.5]


def test_batas_kategori_hujan_bmkg(con):
    hasil = q.query_harian(con)
    kategori = dict(zip(hasil["hujan_mm"], hasil["kategori_hujan"]))
    assert kategori[49.9] == "Di bawah lebat (<50)"
    assert kategori[50] == kategori[100] == "Lebat (50–100)"
    assert kategori[100.1] == kategori[150] == "Sangat lebat (100–150)"
    assert kategori[150.1] == "Ekstrem (>150)"


def test_filter_provinsi_dan_tanggal_lintas_tahun(con):
    hasil = q.query_harian(con, ["Bali"], date(2022, 12, 31), date(2023, 1, 1))
    assert hasil["provinsi"].unique().to_list() == ["Bali"]
    assert hasil["tanggal"].to_list() == [date(2022, 12, 31), date(2023, 1, 1)]
    # Hari terakhir harus ikut utuh 24 jam, termasuk hujan pukul 15.00
    assert hasil["hujan_mm"].to_list() == [150, 150.1]


def test_provinsi_kosong_menghasilkan_tabel_kosong(con):
    assert q.query_harian(con, []).height == 0
    kpi = q.query_kpi(con, [])
    assert kpi["total_baris_jam"] == 0
    assert kpi["hujan_harian_maks"] is None


def test_nilai_filter_tidak_dijalankan_sebagai_sql(con):
    assert q.query_harian(con, ["Bali') OR 1=1 --"]).height == 0


def test_kpi_mengikuti_ambang_hujan(con):
    assert q.query_kpi(con, ambang_hujan=100)["hari_ekstrem"] == 3
    assert q.query_kpi(con, ambang_hujan=150)["hari_ekstrem"] == 1
    kpi = q.query_kpi(con)
    assert kpi["total_baris_jam"] == 192
    assert (kpi["hujan_harian_maks"], kpi["kota_hujan_maks"]) == (150.1, "Denpasar")


def test_tren_tahunan_menghitung_perubahan_persen(con):
    hasil = q.query_tren_tahunan(con)
    assert hasil["tahun"].to_list() == [2022, 2023]
    assert hasil["hari_hujan_lebat"].to_list() == [2, 3]
    assert hasil["perubahan_hujan_lebat_pct"].to_list() == [None, 50.0]


def test_moving_average_tidak_tercampur_antar_kota():
    df = pl.DataFrame({
        "kode": ["a", "a", "b", "b"],
        "tanggal": [date(2023, 1, 1), date(2023, 1, 2)] * 2,
        "suhu_rata": [10.0, 20.0, 30.0, 40.0],
    })
    hasil = q.hitung_moving_average_polars(df, window_size=2)
    assert hasil["ma_2d_suhu_rata"].to_list() == [None, 15.0, None, 35.0]

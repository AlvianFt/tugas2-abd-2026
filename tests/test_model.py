"""Test untuk src/model.py memakai data harian buatan, tanpa mengunduh dataset."""

import math
from datetime import date, timedelta

import polars as pl
import pytest

from src.model import FITUR, bagi_latih_uji, buat_fitur, hitung_metrik, latih_model, prediksi

HARI = 120
AWAL = date(2023, 11, 1)


@pytest.fixture
def df_harian():
    """Dua kota dengan suhu bergelombang; suhu kota "b" selalu 5 derajat lebih rendah dari kota "a"."""
    baris = []
    for kode, selisih in (("a", 0.0), ("b", -5.0)):
        for i in range(HARI):
            baris.append({
                "kode": kode, "provinsi": kode.upper(), "kota": f"Kota {kode}", "lat": selisih, "lon": 110.0,
                "tanggal": AWAL + timedelta(days=i),
                "suhu_maks": 30 + selisih + 3 * math.sin(i / 5), "suhu_min": 22.0 + selisih,
                "hujan_mm": float(i % 7), "kelembapan_rata": 80.0, "angin_maks": 10.0,
            })
    return pl.DataFrame(baris)


def test_lag_diambil_dari_kota_yang_sama(df_harian):
    fitur = buat_fitur(df_harian)
    tanggal = AWAL + timedelta(days=60)
    for kode in ("a", "b"):
        asli = df_harian.filter(pl.col("kode") == kode)["suhu_maks"].to_list()
        baris = fitur.filter((pl.col("kode") == kode) & (pl.col("tanggal") == tanggal)).row(0, named=True)
        assert baris["suhu_maks_lag1"] == asli[59]
        assert baris["suhu_maks_lag7"] == asli[53]
        assert baris["suhu_maks_rata7"] == pytest.approx(sum(asli[53:60]) / 7)


def test_hari_tanpa_riwayat_lengkap_dibuang(df_harian):
    fitur = buat_fitur(df_harian)
    assert fitur.height == 2 * (HARI - 30)
    assert fitur["tanggal"].min() == AWAL + timedelta(days=30)


def test_fitur_tidak_memakai_data_hari_itu_atau_sesudahnya(df_harian):
    batas = AWAL + timedelta(days=60)
    kolom_cuaca = ["suhu_maks", "suhu_min", "hujan_mm", "kelembapan_rata", "angin_maks"]
    diubah = df_harian.with_columns(
        pl.when(pl.col("tanggal") >= batas).then(999.0).otherwise(pl.col(k)).alias(k) for k in kolom_cuaca
    )
    asli = buat_fitur(df_harian).filter(pl.col("tanggal") == batas).select(FITUR)
    assert buat_fitur(diubah).filter(pl.col("tanggal") == batas).select(FITUR).equals(asli)


def test_data_latih_selalu_sebelum_data_uji(df_harian):
    fitur = buat_fitur(df_harian)
    latih, uji = bagi_latih_uji(fitur)
    assert latih["tanggal"].max() == date(2023, 12, 31)
    assert uji["tanggal"].min() == date(2024, 1, 1)
    assert latih.height + uji.height == fitur.height


def test_prediksi_lebih_baik_dari_baseline_pada_pola_teratur(df_harian):
    latih, uji = bagi_latih_uji(buat_fitur(df_harian), date(2024, 2, 1))
    hasil = prediksi(latih_model(latih), uji)
    assert hasil.height == uji.height
    metrik = hitung_metrik(hasil).row(0, named=True)
    assert metrik["rmse_model"] < metrik["rmse_baseline"]


def test_metrik_sesuai_hitungan_manual():
    df = pl.DataFrame({
        "provinsi": ["A", "A", "B"],
        "aktual": [30.0, 30.0, 25.0],
        "prediksi": [31.0, 29.0, 25.0],
        "baseline": [33.0, 26.0, 27.0],
    })
    per_provinsi = hitung_metrik(df, per="provinsi")
    a = per_provinsi.row(0, named=True)
    assert (a["provinsi"], a["jumlah_hari"]) == ("A", 2)
    assert a["rmse_model"] == 1.0
    assert a["mae_baseline"] == 3.5
    assert a["rmse_baseline"] == pytest.approx(math.sqrt((9 + 16) / 2), abs=0.001)
    assert a["perbaikan_pct"] == pytest.approx(100 * (1 - 1 / math.sqrt(12.5)), abs=0.1)

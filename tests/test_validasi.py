"""Test pemeriksaan kualitas data di src/validasi.py memakai data kecil buatan."""

from datetime import datetime

import polars as pl

from src.validasi import cari_duplikat, cek_kelengkapan, cek_rentang, hitung_null, validasi


def buat_data(jam: int = 4) -> pl.DataFrame:
    """Dua kota, masing-masing `jam` baris per jam yang lengkap dan bernilai wajar."""
    waktu = pl.datetime_range(datetime(2024, 1, 1, 0), datetime(2024, 1, 1, jam - 1), interval="1h", eager=True)
    bagian = []
    for kode in ["jakarta", "aceh"]:
        bagian.append(
            pl.DataFrame(
                {
                    "waktu": waktu,
                    "kode": [kode] * jam,
                    "suhu_c": [27.0] * jam,
                    "curah_hujan_mm": [0.5] * jam,
                    "kelembapan_pct": [80.0] * jam,
                    "kecepatan_angin_kmh": [10.0] * jam,
                }
            )
        )
    return pl.concat(bagian)


def test_data_bersih_lolos():
    assert validasi(buat_data()) == []


def test_duplikat_terdeteksi():
    df = buat_data()
    df = pl.concat([df, df.head(1)])
    assert cari_duplikat(df).height == 1
    assert any("duplikat" in m for m in validasi(df))


def test_jam_hilang_terdeteksi():
    df = buat_data().filter(~((pl.col("kode") == "aceh") & (pl.col("waktu").dt.hour() == 2)))
    kurang = cek_kelengkapan(df)
    assert kurang["kode"].to_list() == ["aceh"]
    assert kurang["baris"][0] == 3 and kurang["jam_harapan"][0] == 4


def test_nilai_di_luar_rentang_terdeteksi():
    df = buat_data().with_columns(
        pl.when(pl.col("kode") == "jakarta").then(-5.0).otherwise(pl.col("curah_hujan_mm")).alias("curah_hujan_mm")
    )
    assert cek_rentang(df) == {"curah_hujan_mm": 4}


def test_null_dihitung_tetapi_tidak_menggagalkan():
    df = buat_data().with_columns(
        pl.when(pl.col("waktu").dt.hour() == 0).then(None).otherwise(pl.col("suhu_c")).alias("suhu_c")
    )
    assert hitung_null(df) == {"suhu_c": 2}
    assert validasi(df) == []

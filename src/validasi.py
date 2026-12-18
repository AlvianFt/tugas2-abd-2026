"""Pemeriksaan kualitas data cuaca per jam sebelum disimpan sebagai Parquet.

Yang diperiksa:
  - Kelengkapan: setiap kota punya satu baris untuk setiap jam di rentang waktunya.
  - Duplikat   : tidak ada pasangan (kode, waktu) yang muncul lebih dari sekali.
  - Nilai null : dihitung per kolom dan dilaporkan.
  - Rentang    : nilai cuaca berada dalam batas fisik yang masuk akal.
"""

from typing import Dict, List, Tuple

import polars as pl

# Batas fisik yang masuk akal untuk wilayah Indonesia: (minimum, maksimum), inklusif
RENTANG_WAJAR: Dict[str, Tuple[float, float]] = {
    "suhu_c": (-10.0, 50.0),
    "curah_hujan_mm": (0.0, 500.0),
    "kelembapan_pct": (0.0, 100.0),
    "kecepatan_angin_kmh": (0.0, 250.0),
}


def hitung_null(df: pl.DataFrame) -> Dict[str, int]:
    """Jumlah nilai null per kolom, hanya kolom yang memiliki null."""
    jumlah = df.null_count().row(0, named=True)
    return {kolom: n for kolom, n in jumlah.items() if n > 0}


def cari_duplikat(df: pl.DataFrame) -> pl.DataFrame:
    """Pasangan (kode, waktu) yang muncul lebih dari sekali."""
    return df.group_by("kode", "waktu").len().filter(pl.col("len") > 1)


def cek_kelengkapan(df: pl.DataFrame) -> pl.DataFrame:
    """Kota yang jumlah barisnya tidak sama dengan jumlah jam di antara waktu awal dan akhirnya."""
    return (
        df.group_by("kode")
        .agg(
            pl.len().alias("baris"),
            ((pl.col("waktu").max() - pl.col("waktu").min()).dt.total_hours() + 1).alias("jam_harapan"),
        )
        .filter(pl.col("baris") != pl.col("jam_harapan"))
        .sort("kode")
    )


def cek_rentang(df: pl.DataFrame) -> Dict[str, int]:
    """Jumlah nilai di luar rentang wajar per kolom (null tidak dihitung)."""
    hasil = {}
    for kolom, (bawah, atas) in RENTANG_WAJAR.items():
        if kolom not in df.columns:
            continue
        n = df.filter(~pl.col(kolom).is_between(bawah, atas)).height
        if n > 0:
            hasil[kolom] = n
    return hasil


def validasi(df: pl.DataFrame) -> List[str]:
    """Menjalankan semua pemeriksaan dan mengembalikan daftar masalah (kosong berarti lolos).

    Nilai null hanya dilaporkan lewat hitung_null dan tidak dianggap gagal, karena
    data reanalisis dapat memiliki jam kosong yang wajar; dashboard akan mengabaikannya.
    """
    masalah = []

    duplikat = cari_duplikat(df)
    if duplikat.height > 0:
        masalah.append(f"{duplikat.height:,} pasangan (kode, waktu) duplikat")

    tidak_lengkap = cek_kelengkapan(df)
    for baris in tidak_lengkap.iter_rows(named=True):
        masalah.append(f"{baris['kode']}: {baris['baris']:,} baris, seharusnya {baris['jam_harapan']:,}")

    for kolom, n in cek_rentang(df).items():
        bawah, atas = RENTANG_WAJAR[kolom]
        masalah.append(f"{kolom}: {n:,} nilai di luar rentang {bawah}–{atas}")

    return masalah

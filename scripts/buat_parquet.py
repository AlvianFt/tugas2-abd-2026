"""Mengubah JSON mentah Open-Meteo menjadi Parquet terpartisi per tahun.

Masukan : data/raw/openmeteo/<kode>.json (hasil scripts/unduh_openmeteo.py)
Keluaran: data/processed/cuaca/tahun=YYYY/*.parquet

Tahap:
  1. Polars membaca setiap JSON, mengganti nama kolom ke bahasa Indonesia, memberi tipe
     (waktu -> Datetime, nilai cuaca -> Float64) dan menambahkan atribut lokasi.
  2. src/validasi.py memeriksa kelengkapan per jam, duplikat, null, dan rentang nilai;
     proses berhenti bila ada masalah.
  3. DuckDB menulis hasil gabungan ke Parquet dengan PARTITION_BY (tahun) dan kompresi ZSTD,
     sehingga kueri yang memfilter tahun hanya membaca folder tahun yang diperlukan.

Contoh:
  python scripts/buat_parquet.py
"""

import json
import shutil
import sys
from pathlib import Path

import duckdb
import polars as pl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.lokasi import LOKASI  # noqa: E402
from src.validasi import hitung_null, validasi  # noqa: E402

RAW_DIR = ROOT / "data" / "raw" / "openmeteo"
PROCESSED_DIR = ROOT / "data" / "processed" / "cuaca"

# Nama variabel API -> nama kolom di dataset
KOLOM_CUACA = {
    "temperature_2m": "suhu_c",
    "precipitation": "curah_hujan_mm",
    "relative_humidity_2m": "kelembapan_pct",
    "wind_speed_10m": "kecepatan_angin_kmh",
}

URUTAN_KOLOM = ["waktu", "kode", "provinsi", "kota", "lat", "lon", "zona_waktu", *KOLOM_CUACA.values(), "tahun"]


def json_ke_polars(lok: dict) -> pl.DataFrame:
    """Membaca JSON satu kota menjadi DataFrame per jam yang sudah bertipe."""
    data = json.loads((RAW_DIR / f"{lok['kode']}.json").read_text(encoding="utf-8"))
    hourly = data["hourly"]
    df = pl.DataFrame({"waktu": hourly["time"], **{baru: hourly[lama] for lama, baru in KOLOM_CUACA.items()}})
    return (
        df.with_columns(
            pl.col("waktu").str.to_datetime("%Y-%m-%dT%H:%M"),
            pl.col(list(KOLOM_CUACA.values())).cast(pl.Float64),
            pl.lit(lok["kode"]).alias("kode"),
            pl.lit(lok["provinsi"]).alias("provinsi"),
            pl.lit(lok["kota"]).alias("kota"),
            pl.lit(lok["lat"]).alias("lat"),
            pl.lit(lok["lon"]).alias("lon"),
            pl.lit(lok["zona_waktu"]).alias("zona_waktu"),
        )
        .with_columns(pl.col("waktu").dt.year().alias("tahun"))
        .select(URUTAN_KOLOM)
    )


def gabung_semua() -> pl.DataFrame:
    hilang = [lok["kode"] for lok in LOKASI if not (RAW_DIR / f"{lok['kode']}.json").exists()]
    if hilang:
        raise SystemExit(
            f"Data mentah belum lengkap ({len(hilang)} kota belum ada: {', '.join(hilang)}). "
            "Jalankan scripts/unduh_openmeteo.py terlebih dahulu."
        )
    return pl.concat([json_ke_polars(lok) for lok in LOKASI])


def tulis_parquet(df: pl.DataFrame) -> None:
    if PROCESSED_DIR.exists():
        shutil.rmtree(PROCESSED_DIR)
    PROCESSED_DIR.parent.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect()
    con.register("df_cuaca", df)
    con.execute(
        f"COPY (SELECT * FROM df_cuaca ORDER BY kode, waktu) TO '{PROCESSED_DIR.as_posix()}' "
        "(FORMAT PARQUET, PARTITION_BY (tahun), COMPRESSION ZSTD)"
    )

    baris, kota, awal, akhir = con.execute(
        f"""
        SELECT COUNT(*), COUNT(DISTINCT kode), MIN(waktu), MAX(waktu)
        FROM read_parquet('{PROCESSED_DIR.as_posix()}/**/*.parquet', hive_partitioning = true)
        """
    ).fetchone()
    ukuran_mb = sum(f.stat().st_size for f in PROCESSED_DIR.rglob("*.parquet")) / 1e6
    print("Parquet selesai ditulis ke", PROCESSED_DIR)
    print(f"  baris        : {baris:,}")
    print(f"  kota         : {kota}")
    print(f"  rentang waktu: {awal} s.d. {akhir}")
    print(f"  ukuran       : {ukuran_mb:.1f} MB")


def periksa_kualitas(df: pl.DataFrame) -> None:
    """Menghentikan proses bila data gagal validasi, agar Parquet rusak tidak pernah ditulis."""
    null = hitung_null(df)
    print("Nilai null per kolom:", null if null else "tidak ada")
    masalah = validasi(df)
    if masalah:
        raise SystemExit("Validasi gagal:\n  - " + "\n  - ".join(masalah))
    print("Validasi lolos: lengkap per jam, tanpa duplikat, nilai dalam rentang wajar")


def main() -> None:
    df = gabung_semua()
    periksa_kualitas(df)
    tulis_parquet(df)


if __name__ == "__main__":
    main()

"""Model prediksi suhu maksimum harian H+1 untuk 38 ibu kota provinsi.

Setiap baris mewakili satu kota pada satu tanggal. Targetnya suhu maksimum tanggal itu, sedangkan
fiturnya hanya berasal dari hari-hari sebelumnya, sehingga prediksi bisa dibuat sehari sebelumnya.
Input berupa agregat harian dari DuckDB (sekitar 69 ribu baris), bukan 1,67 juta baris per jam,
agar pelatihan hemat memori.
"""

import math
from datetime import date
from typing import Optional, Tuple

import polars as pl
from sklearn.ensemble import HistGradientBoostingRegressor

# Data sebelum tanggal ini untuk latih, mulai tanggal ini untuk uji
AWAL_UJI = date(2024, 1, 1)

LAG_SUHU = (1, 2, 3, 7)
JENDELA_RATA = (7, 30)
TARGET = "suhu_maks"
FITUR = [
    *(f"suhu_maks_lag{n}" for n in LAG_SUHU),
    *(f"suhu_maks_rata{n}" for n in JENDELA_RATA),
    "suhu_min_lag1",
    "hujan_mm_lag1",
    "kelembapan_rata_lag1",
    "angin_maks_lag1",
    "musim_sin",
    "musim_cos",
    "lat",
    "lon",
]


def buat_fitur(df_harian: pl.DataFrame) -> pl.DataFrame:
    """Menambah fitur lag, rata-rata bergerak, dan musim dari hasil `queries.query_harian`.

    Tanggal tiap kota harus berurutan tanpa celah (dijamin oleh src/validasi.py), karena lag
    dihitung per baris. Hari-hari awal yang belum punya riwayat lengkap dibuang.
    """
    kemarin = pl.col(TARGET).shift(1)
    # Posisi hari dalam setahun sebagai lingkaran, agar 31 Desember berdekatan dengan 1 Januari
    sudut = pl.col("tanggal").dt.ordinal_day() * (2 * math.pi / 365.25)
    return (
        df_harian.sort("kode", "tanggal")
        .with_columns(
            *(pl.col(TARGET).shift(n).over("kode").alias(f"suhu_maks_lag{n}") for n in LAG_SUHU),
            *(kemarin.rolling_mean(n).over("kode").alias(f"suhu_maks_rata{n}") for n in JENDELA_RATA),
            *(
                pl.col(kolom).shift(1).over("kode").alias(f"{kolom}_lag1")
                for kolom in ("suhu_min", "hujan_mm", "kelembapan_rata", "angin_maks")
            ),
            sudut.sin().alias("musim_sin"),
            sudut.cos().alias("musim_cos"),
        )
        .drop_nulls([*FITUR, TARGET])
    )


def bagi_latih_uji(df_fitur: pl.DataFrame, awal_uji: date = AWAL_UJI) -> Tuple[pl.DataFrame, pl.DataFrame]:
    """Membagi data berdasarkan waktu, bukan acak, agar model tidak dilatih dengan data masa depan."""
    return df_fitur.filter(pl.col("tanggal") < awal_uji), df_fitur.filter(pl.col("tanggal") >= awal_uji)


def latih_model(df_latih: pl.DataFrame) -> HistGradientBoostingRegressor:
    """Melatih satu model gradient boosting untuk semua kota; lokasi dikenali lewat lat dan lon."""
    # Pengaturan dipilih dengan latih 2020-2022 dan validasi 2023, tanpa melihat data uji 2024
    model = HistGradientBoostingRegressor(
        learning_rate=0.03, max_iter=300, max_leaf_nodes=15, early_stopping=False, random_state=42
    )
    return model.fit(df_latih.select(FITUR).to_numpy(), df_latih[TARGET].to_numpy())


def prediksi(model: HistGradientBoostingRegressor, df_fitur: pl.DataFrame) -> pl.DataFrame:
    """Tabel aktual, prediksi model, dan baseline persistensi (suhu besok = suhu hari ini)."""
    hasil = model.predict(df_fitur.select(FITUR).to_numpy())
    return df_fitur.select(
        "tanggal",
        "kode",
        "provinsi",
        "kota",
        pl.col(TARGET).alias("aktual"),
        pl.Series("prediksi", hasil).round(2),
        pl.col("suhu_maks_lag1").alias("baseline"),
    )


def hitung_metrik(df_prediksi: pl.DataFrame, per: Optional[str] = None) -> pl.DataFrame:
    """RMSE dan MAE model serta baseline, keseluruhan atau per nilai kolom `per` (misal "provinsi").

    `perbaikan_pct` adalah penurunan RMSE terhadap baseline; nilai negatif berarti model lebih buruk.
    """
    galat_model = pl.col("prediksi") - pl.col("aktual")
    galat_baseline = pl.col("baseline") - pl.col("aktual")
    metrik = [
        pl.len().alias("jumlah_hari"),
        (galat_model**2).mean().sqrt().alias("rmse_model"),
        (galat_baseline**2).mean().sqrt().alias("rmse_baseline"),
        galat_model.abs().mean().alias("mae_model"),
        galat_baseline.abs().mean().alias("mae_baseline"),
    ]
    hasil = df_prediksi.group_by(per).agg(metrik).sort(per) if per else df_prediksi.select(metrik)
    return hasil.with_columns(
        (100 * (1 - pl.col("rmse_model") / pl.col("rmse_baseline"))).round(1).alias("perbaikan_pct"),
        pl.col("rmse_model", "rmse_baseline", "mae_model", "mae_baseline").round(3),
    )

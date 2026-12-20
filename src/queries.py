"""Kueri analitik DuckDB dan transformasi Polars untuk dashboard cuaca ekstrem Indonesia.

Alur: DuckDB membaca Parquet per jam (~1,67 juta baris) dan mengagregasinya,
lalu hanya hasil ringkas yang dikembalikan sebagai Polars DataFrame.
Semua kueri memakai parameter (?) sehingga nilai filter tidak disisipkan langsung ke SQL.
"""

import os
from datetime import date
from typing import List, Optional, Sequence, Tuple, Union

import duckdb
import polars as pl

# Dataset publik di HuggingFace Datasets, dibaca langsung oleh DuckDB tanpa diunduh utuh.
# Untuk memakai data lokal, isi environment variable: CUACA_PARQUET=data/processed/cuaca/**/*.parquet
SUMBER_HF = "hf://datasets/Alv5/cuaca-ekstrem-indonesia/cuaca/**/*.parquet"
SUMBER_DEFAULT = os.environ.get("CUACA_PARQUET", SUMBER_HF)

# Prediksi suhu maksimum 2024 hasil scripts/latih_model.py; data lokal lewat PREDIKSI_PARQUET
SUMBER_PREDIKSI = os.environ.get(
    "PREDIKSI_PARQUET",
    "hf://datasets/Alv5/cuaca-ekstrem-indonesia/prediksi/prediksi_suhu.parquet",
)

# Ambang bawaan hari hujan ekstrem (mm/hari); pengguna dapat mengubahnya lewat slider dashboard
AMBANG_HUJAN = 100

Tanggal = Optional[Union[str, date]]

# Kategori intensitas hujan harian (mm/hari), mengikuti BMKG; lihat docs/architecture.md bagian 4.1
SQL_KATEGORI_HUJAN = """
    CASE
        WHEN hujan_mm > 150 THEN 'Ekstrem (>150)'
        WHEN hujan_mm > 100 THEN 'Sangat lebat (100–150)'
        WHEN hujan_mm >= 50 THEN 'Lebat (50–100)'
        ELSE 'Di bawah lebat (<50)'
    END
"""
URUTAN_KATEGORI = ["Di bawah lebat (<50)", "Lebat (50–100)", "Sangat lebat (100–150)", "Ekstrem (>150)"]


# ---------------------------------------------------------------------------
# Koneksi & helper
# ---------------------------------------------------------------------------

def buat_koneksi(sumber: str = SUMBER_DEFAULT) -> duckdb.DuckDBPyConnection:
    """Membuat koneksi DuckDB in-memory dengan view `cuaca` di atas file Parquet.

    View tidak memuat data ke memori; DuckDB hanya membaca kolom dan partisi
    tahun yang dibutuhkan setiap kueri.
    """
    con = duckdb.connect()
    if sumber.startswith(("hf://", "http://", "https://", "s3://")):
        con.execute("INSTALL httpfs; LOAD httpfs;")
    sumber_sql = sumber.replace("'", "''")
    con.execute(
        f"CREATE OR REPLACE VIEW cuaca AS "
        f"SELECT * FROM read_parquet('{sumber_sql}', hive_partitioning = true)"
    )
    return con


def _ke_polars(con: duckdb.DuckDBPyConnection, sql: str, params: Optional[list] = None) -> pl.DataFrame:
    """Menjalankan SQL berparameter dan mengembalikan Polars DataFrame."""
    # con.sql(...).pl() tersedia di DuckDB 1.x maupun 2.x
    return con.sql(sql, params=params or None).pl()


def _filter(
    provinsi: Optional[Sequence[str]] = None,
    mulai: Tanggal = None,
    akhir: Tanggal = None,
) -> Tuple[str, list]:
    """Menyusun klausa WHERE dan parameternya dari filter dashboard.

    provinsi=None berarti semua provinsi, sedangkan daftar kosong berarti tidak ada
    provinsi yang dipilih sehingga hasilnya kosong.
    Filter `tahun` ditambahkan agar DuckDB melewati partisi tahun yang tidak relevan.
    """
    kondisi: List[str] = []
    params: list = []
    if provinsi is not None:
        kondisi.append("list_contains(CAST(? AS VARCHAR[]), provinsi)")
        params.append(list(provinsi))
    if mulai:
        kondisi.append("tahun >= ?")
        params.append(int(str(mulai)[:4]))
        kondisi.append("waktu >= CAST(? AS TIMESTAMP)")
        params.append(str(mulai))
    if akhir:
        kondisi.append("tahun <= ?")
        params.append(int(str(akhir)[:4]))
        kondisi.append("waktu < CAST(? AS DATE) + INTERVAL 1 DAY")
        params.append(str(akhir))
    where = ("WHERE " + " AND ".join(kondisi)) if kondisi else ""
    return where, params


def _cte_harian(where: str) -> str:
    """CTE agregasi per jam → harian per kota, dipakai ulang oleh beberapa kueri."""
    return f"""
        harian AS (
            SELECT
                kode, provinsi, kota, lat, lon,
                CAST(waktu AS DATE)            AS tanggal,
                SUM(curah_hujan_mm)            AS hujan_mm,
                AVG(suhu_c)                    AS suhu_rata,
                MAX(suhu_c)                    AS suhu_maks,
                MIN(suhu_c)                    AS suhu_min,
                AVG(kelembapan_pct)            AS kelembapan_rata,
                MAX(kecepatan_angin_kmh)       AS angin_maks
            FROM cuaca
            {where}
            GROUP BY ALL
        )
    """


# ---------------------------------------------------------------------------
# Kueri DuckDB
# ---------------------------------------------------------------------------

def daftar_provinsi(con: duckdb.DuckDBPyConnection) -> List[str]:
    """Daftar provinsi yang tersedia di data, untuk pilihan filter."""
    return [r[0] for r in con.execute("SELECT DISTINCT provinsi FROM cuaca ORDER BY 1").fetchall()]


def rentang_tanggal(con: duckdb.DuckDBPyConnection) -> Tuple[date, date]:
    """Tanggal awal dan akhir data, untuk batas slider tanggal."""
    awal, akhir = con.execute("SELECT MIN(waktu)::DATE, MAX(waktu)::DATE FROM cuaca").fetchall()[0]
    return awal, akhir


def query_harian(con, provinsi=None, mulai: Tanggal = None, akhir: Tanggal = None) -> pl.DataFrame:
    """Agregasi harian per kota beserta kategori intensitas hujan BMKG."""
    where, params = _filter(provinsi, mulai, akhir)
    sql = f"""
        WITH {_cte_harian(where)}
        SELECT
            *,
            {SQL_KATEGORI_HUJAN} AS kategori_hujan
        FROM harian
        ORDER BY kode, tanggal
    """
    return _ke_polars(con, sql, params).with_columns(
        pl.col("hujan_mm", "suhu_rata", "suhu_maks", "suhu_min", "kelembapan_rata", "angin_maks").round(2)
    )


def query_bulanan(con, provinsi=None, mulai: Tanggal = None, akhir: Tanggal = None) -> pl.DataFrame:
    """Agregasi bulanan per provinsi: total hujan, suhu rata-rata, dan jumlah hari hujan lebat ke atas."""
    where, params = _filter(provinsi, mulai, akhir)
    sql = f"""
        WITH {_cte_harian(where)}
        SELECT
            provinsi, kota,
            date_trunc('month', tanggal)::DATE       AS bulan,
            ROUND(SUM(hujan_mm), 1)                  AS hujan_mm,
            ROUND(AVG(suhu_rata), 2)                 AS suhu_rata,
            ROUND(MAX(suhu_maks), 2)                 AS suhu_maks,
            COUNT(*) FILTER (WHERE hujan_mm >= 50)   AS hari_hujan_lebat
        FROM harian
        GROUP BY ALL
        ORDER BY provinsi, bulan
    """
    return _ke_polars(con, sql, params)


def query_kategori_hujan(con, provinsi=None, mulai: Tanggal = None, akhir: Tanggal = None) -> pl.DataFrame:
    """Jumlah hari per kategori intensitas hujan untuk tiap provinsi."""
    where, params = _filter(provinsi, mulai, akhir)
    sql = f"""
        WITH {_cte_harian(where)}
        SELECT provinsi, {SQL_KATEGORI_HUJAN} AS kategori_hujan, COUNT(*) AS jumlah_hari
        FROM harian
        GROUP BY ALL
        ORDER BY provinsi, kategori_hujan
    """
    return _ke_polars(con, sql, params)


def query_peringkat_ekstrem(con, provinsi=None, mulai: Tanggal = None, akhir: Tanggal = None) -> pl.DataFrame:
    """Peringkat provinsi berdasarkan jumlah hari hujan ekstrem (window function RANK)."""
    where, params = _filter(provinsi, mulai, akhir)
    sql = f"""
        WITH {_cte_harian(where)},
        per_provinsi AS (
            SELECT
                provinsi, kota, lat, lon,
                COUNT(*) FILTER (WHERE hujan_mm >= 50 AND hujan_mm <= 100) AS hari_lebat,
                COUNT(*) FILTER (WHERE hujan_mm > 100 AND hujan_mm <= 150) AS hari_sangat_lebat,
                COUNT(*) FILTER (WHERE hujan_mm > 150)                     AS hari_ekstrem,
                ROUND(MAX(hujan_mm), 1)                                     AS hujan_harian_maks,
                ROUND(MAX(suhu_maks), 1)                                    AS suhu_tertinggi
            FROM harian
            GROUP BY ALL
        )
        SELECT
            RANK() OVER (ORDER BY hari_ekstrem DESC, hari_sangat_lebat DESC, hari_lebat DESC) AS peringkat,
            *
        FROM per_provinsi
        ORDER BY peringkat, provinsi
    """
    return _ke_polars(con, sql, params)


def query_pola_diurnal(con, provinsi=None, mulai: Tanggal = None, akhir: Tanggal = None) -> pl.DataFrame:
    """Pola per jam dalam sehari (waktu lokal): rata-rata hujan, suhu, dan peluang hujan."""
    where, params = _filter(provinsi, mulai, akhir)
    sql = f"""
        SELECT
            EXTRACT(hour FROM waktu)                                    AS jam,
            ROUND(AVG(curah_hujan_mm), 3)                               AS hujan_rata_mm,
            ROUND(AVG(suhu_c), 2)                                       AS suhu_rata,
            ROUND(100.0 * AVG(CASE WHEN curah_hujan_mm >= 0.1 THEN 1 ELSE 0 END), 1) AS peluang_hujan_pct
        FROM cuaca
        {where}
        GROUP BY 1
        ORDER BY 1
    """
    return _ke_polars(con, sql, params)


def query_kpi(
    con, provinsi=None, mulai: Tanggal = None, akhir: Tanggal = None, ambang_hujan: float = AMBANG_HUJAN
) -> dict:
    """Angka ringkasan untuk kartu KPI dashboard.

    `hari_ekstrem` menghitung pasangan kota-hari dengan hujan di atas `ambang_hujan`.
    """
    where, params = _filter(provinsi, mulai, akhir)
    sql = f"""
        WITH {_cte_harian(where)}
        SELECT
            (SELECT COUNT(*) FROM cuaca {where})            AS total_baris_jam,
            COUNT(*) FILTER (WHERE hujan_mm > ?)            AS hari_ekstrem,
            COUNT(*) FILTER (WHERE hujan_mm >= 50)          AS hari_hujan_lebat_ke_atas,
            ROUND(MAX(hujan_mm), 1)                         AS hujan_harian_maks,
            arg_max(kota, hujan_mm)                         AS kota_hujan_maks,
            arg_max(tanggal, hujan_mm)                      AS tanggal_hujan_maks,
            ROUND(MAX(suhu_maks), 1)                        AS suhu_maks,
            arg_max(kota, suhu_maks)                        AS kota_suhu_maks,
            arg_max(tanggal, suhu_maks)                     AS tanggal_suhu_maks
        FROM harian
    """
    # Urutan parameter mengikuti urutan ? di SQL: CTE harian, subquery total baris, lalu ambang
    return _ke_polars(con, sql, params + params + [ambang_hujan]).to_dicts()[0]


def query_tren_tahunan(
    con, provinsi=None, mulai: Tanggal = None, akhir: Tanggal = None, ambang_hujan: float = AMBANG_HUJAN
) -> pl.DataFrame:
    """Jumlah hari hujan lebat ke atas dan hari ekstrem per tahun, beserta perubahan persen dari tahun sebelumnya."""
    where, params = _filter(provinsi, mulai, akhir)
    sql = f"""
        WITH {_cte_harian(where)},
        per_tahun AS (
            SELECT
                YEAR(tanggal)                           AS tahun,
                COUNT(*) FILTER (WHERE hujan_mm >= 50)  AS hari_hujan_lebat,
                COUNT(*) FILTER (WHERE hujan_mm > ?)    AS hari_ekstrem,
                ROUND(AVG(suhu_rata), 2)                AS suhu_rata
            FROM harian
            GROUP BY 1
        )
        SELECT
            *,
            ROUND(100.0 * (hari_hujan_lebat - LAG(hari_hujan_lebat) OVER w)
                  / NULLIF(LAG(hari_hujan_lebat) OVER w, 0), 1) AS perubahan_hujan_lebat_pct
        FROM per_tahun
        WINDOW w AS (ORDER BY tahun)
        ORDER BY tahun
    """
    return _ke_polars(con, sql, params + [ambang_hujan])


def query_prediksi(
    con,
    provinsi: Optional[Sequence[str]] = None,
    sumber: str = SUMBER_PREDIKSI,
) -> pl.DataFrame:
    """Suhu maksimum aktual, prediksi model, dan baseline per kota per hari pada data uji 2024."""
    where, params = _filter(provinsi)
    sql = f"SELECT * FROM read_parquet(?) {where} ORDER BY kode, tanggal"
    return _ke_polars(con, sql, [sumber] + params)


# ---------------------------------------------------------------------------
# Transformasi Polars
# ---------------------------------------------------------------------------

def hitung_moving_average_polars(
    df: pl.DataFrame,
    col_name: str = "suhu_rata",
    window_size: int = 7,
    by: str = "kode",
    urut: str = "tanggal",
) -> pl.DataFrame:
    """Rata-rata bergerak per kota (dihitung terpisah untuk tiap nilai kolom `by`)."""
    return df.sort(by, urut).with_columns(
        pl.col(col_name)
        .rolling_mean(window_size=window_size)
        .over(by)
        .round(2)
        .alias(f"ma_{window_size}d_{col_name}")
    )


def deteksi_anomali_iqr_polars(
    df: pl.DataFrame,
    col_name: str = "suhu_maks",
    multiplier: float = 1.5,
    by: str = "kode",
) -> pl.DataFrame:
    """Menandai pencilan dengan metode IQR, ambang dihitung per kota agar sesuai iklim lokal."""
    q1 = pl.col(col_name).quantile(0.25).over(by)
    q3 = pl.col(col_name).quantile(0.75).over(by)
    iqr = q3 - q1
    return df.with_columns(
        ((pl.col(col_name) < q1 - multiplier * iqr) | (pl.col(col_name) > q3 + multiplier * iqr)).alias("is_outlier")
    )


def tandai_hari_panas_polars(
    df: pl.DataFrame,
    col_name: str = "suhu_maks",
    persentil: float = 0.95,
    by: str = "kode",
) -> pl.DataFrame:
    """Menandai hari panas ekstrem: suhu maksimum di atas persentil ke-95 kota tersebut."""
    return df.with_columns(
        (pl.col(col_name) > pl.col(col_name).quantile(persentil).over(by)).alias("hari_panas_ekstrem")
    )


def pivot_bulan_provinsi_polars(df_bulanan: pl.DataFrame, nilai: str = "hujan_mm") -> pl.DataFrame:
    """Pivot rata-rata per bulan kalender (Jan–Des) × provinsi, untuk heatmap musim."""
    return (
        df_bulanan.with_columns(pl.col("bulan").dt.month().alias("no_bulan"))
        .group_by("provinsi", "no_bulan")
        .agg(pl.col(nilai).mean().round(1))
        .sort("no_bulan")
        .pivot(on="no_bulan", index="provinsi", values=nilai)
        .sort("provinsi")
    )

"""Melatih model suhu maksimum H+1, mengevaluasinya, dan menyimpan prediksi 2024 sebagai Parquet.

Masukan : data/processed/cuaca/ (hasil scripts/buat_parquet.py)
Keluaran: data/processed/prediksi/prediksi_suhu.parquet

Data 2020-2023 dipakai untuk latih dan 2024 untuk uji. Hasilnya dibandingkan dengan baseline
persistensi (suhu besok = suhu hari ini) memakai RMSE dan MAE.

Contoh:
  python scripts/latih_model.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import queries  # noqa: E402
from src.model import bagi_latih_uji, buat_fitur, hitung_metrik, latih_model, prediksi  # noqa: E402

SUMBER = ROOT / "data" / "processed" / "cuaca"
KELUARAN = ROOT / "data" / "processed" / "prediksi" / "prediksi_suhu.parquet"


def main() -> None:
    if not SUMBER.exists():
        raise SystemExit("Parquet cuaca belum ada. Jalankan scripts/buat_parquet.py terlebih dahulu.")

    df_harian = queries.query_harian(queries.buat_koneksi(f"{SUMBER.as_posix()}/**/*.parquet"))
    latih, uji = bagi_latih_uji(buat_fitur(df_harian))
    print(f"Data latih: {latih.height:,} baris ({latih['tanggal'].min()} s.d. {latih['tanggal'].max()})")
    print(f"Data uji  : {uji.height:,} baris ({uji['tanggal'].min()} s.d. {uji['tanggal'].max()})")

    hasil = prediksi(latih_model(latih), uji)
    KELUARAN.parent.mkdir(parents=True, exist_ok=True)
    hasil.write_parquet(KELUARAN, compression="zstd")

    total = hitung_metrik(hasil).row(0, named=True)
    print(f"RMSE model {total['rmse_model']:.3f} °C, baseline {total['rmse_baseline']:.3f} °C")
    print(f"MAE  model {total['mae_model']:.3f} °C, baseline {total['mae_baseline']:.3f} °C")
    print(f"RMSE turun {total['perbaikan_pct']}% dari baseline")

    print("\nRMSE per provinsi:")
    for baris in hitung_metrik(hasil, per="provinsi").sort("rmse_model").iter_rows(named=True):
        print(
            f"  {baris['provinsi']:<28} model {baris['rmse_model']:.3f}  "
            f"baseline {baris['rmse_baseline']:.3f}  ({baris['perbaikan_pct']:+.1f}%)"
        )
    print("\nPrediksi disimpan ke", KELUARAN)


if __name__ == "__main__":
    main()

import json
import math
import os

import numpy as np
import pandas as pd

from utils.cflp import run_cflp
from utils.vrp import run_vrptw


def muat_asumsi():
    """Membaca file asumsi dan mengembalikan dictionary."""
    df_asumsi = pd.read_csv("inputs/assumptions.csv")
    # Mengubah format df menjadi dictionary: {Variabel: Nilai}
    asumsi_dict = df_asumsi.set_index("Variabel")["Nilai"].to_dict()
    return asumsi_dict


def kalkulasi_waktu_masak(total_porsi, asumsi):
    """Menghitung jam berapa dapur harus mulai memasak."""
    kec_masak = asumsi["KECEPATAN_MASAK_PER_JAM"]
    jam_dibutuhkan = total_porsi / kec_masak

    # Asumsi pengiriman dimulai jam 10:30 (10.5 dalam desimal)
    waktu_mulai = 10.5 - jam_dibutuhkan

    jam = int(waktu_mulai)
    menit = int((waktu_mulai - jam) * 60)

    # Jika hasil perhitungan negatif (harus masak hari sebelumnya)
    if jam < 0:
        jam += 24
        return f"{jam:02d}:{menit:02d} (Hari Sebelumnya)"
    return f"{jam:02d}:{menit:02d} WIB"


def main():
    print("=== MEMULAI SIMULASI MBG ===")

    # [SAFETY FIX]: Pastikan direktori output tersedia sebelum menyimpan file apapun
    os.makedirs("outputs/or", exist_ok=True)

    # 1. Muat Asumsi dan Data
    asumsi = muat_asumsi()
    df_sekolah = pd.read_csv("outputs/data/schools_with_coords.csv")

    # --- TOGGLE PoC ---
    # Karena utils/cflp.py baru sudah menggunakan vektor Haversine dan KMeans-Lloyd's init,
    # algoritma kini jauh lebih efisien. Kita matikan batas sampel agar bisa tes full dataset.
    MODE_POC_CEPAT = False
    if MODE_POC_CEPAT:
        print("\n[INFO] Mode PoC Aktif: Mengambil sampel 40 sekolah pertama.")
        df_sekolah = df_sekolah.head(40).copy()
    else:
        print(f"\n[INFO] Menjalankan full dataset: {len(df_sekolah)} sekolah.")
    # --------------------------

    # 2. Randomisasi Jumlah Siswa (Peserta Didik / pd) antara 350 - 450
    # Menggunakan seed agar hasilnya konsisten saat di-debug, hapus seed jika ingin full random
    np.random.seed(42)
    df_sekolah["pd"] = np.random.randint(350, 451, df_sekolah.shape[0])

    # 3. Jalankan STAGE 1 (CFLP)
    kapasitas_hub = int(asumsi["KAPASITAS_HUB_MAKS"])

    # Menambahkan buffer_hubs=0.10 (10% extra hubs) agar optimizer tidak terjebak di penalti kapasitas ekstrem
    # Mengirim parameter opsional baru ke cflp.py (gwo_refine)
    lokasi_hubs, df_sekolah_assigned = run_cflp(
        df_sekolah,
        kapasitas_hub,
        buffer_hubs=0.10,
        gwo_refine=True,
        gwo_epoch=500,  # Bisa diturunkan ke 50 karena KMeans sudah memberi awalan yang sangat baik
    )

    # Simpan hasil pemetaan ke CSV
    df_sekolah_assigned.to_csv("outputs/or/cflp_assigned_schools.csv", index=False)

    # 4. Jalankan STAGE 2 (VRP) per Hub
    print("\n=== MEMULAI ROUTING KENDARAAN (VRP-TW) ===")

    # Penampung semua data untuk disimpan
    semua_hasil_vrp = []

    for hub_id, hub_coords in enumerate(lokasi_hubs):
        print(f"\n--- Memproses Dapur Sentral (Hub) {hub_id} ---")
        print(f"Koordinat Hub: {hub_coords}")

        # Filter sekolah yang di-assign ke Hub ini
        df_sekolah_hub = df_sekolah_assigned[
            df_sekolah_assigned["hub_id"] == hub_id
        ].copy()
        total_porsi = df_sekolah_hub["pd"].sum()

        print(
            f"Melayani {len(df_sekolah_hub)} sekolah dengan total {total_porsi} porsi."
        )

        # Kalkulasi Operasional Dapur
        waktu_mulai_masak = kalkulasi_waktu_masak(total_porsi, asumsi)

        # Simpan struktur dasar hub
        hub_data = {
            "hub_id": int(hub_id),
            "lat": float(hub_coords[0]),
            "lon": float(hub_coords[1]),
            "total_sekolah": int(len(df_sekolah_hub)),
            "total_porsi": int(total_porsi),
            "waktu_mulai_masak": waktu_mulai_masak,
            "rute_kendaraan": [],
        }

        # Jalankan Routing
        hasil_rute = run_vrptw(hub_id, hub_coords, df_sekolah_hub, asumsi)

        if not hasil_rute:
            print(
                "PERINGATAN: Tidak ditemukan solusi rute. Kemungkinan Time Window terlalu ketat atau kendaraan kurang."
            )
        else:
            total_van = len(hasil_rute)
            print(f"Dibutuhkan {total_van} Blind Van.")
            for rute in hasil_rute:
                print(
                    f"  [Van {rute['vehicle_id']}] Muatan: {rute['muatan_porsi']} porsi | Waktu: {rute['waktu_tempuh_menit']} menit"
                )
                print(f"  Jalur: {rute['rute']}")

                # Tambahkan rute ke data hub untuk disimpan
                hub_data["rute_kendaraan"].append(
                    {
                        "vehicle_id": int(rute["vehicle_id"]),
                        "rute": rute["rute"],
                        "muatan_porsi": int(rute["muatan_porsi"]),
                        "waktu_tempuh_menit": int(rute["waktu_tempuh_menit"]),
                    }
                )

        print(f"[*] Jadwal Mulai Masak: {waktu_mulai_masak}")

        # Kumpulkan ke array utama
        semua_hasil_vrp.append(hub_data)

    # 5. Ekspor JSON untuk visualisasi
    with open("outputs/or/vrp_results.json", "w") as f:
        json.dump(semua_hasil_vrp, f, indent=4)
    print(
        "\n[SUCCESS] Semua hasil routing dan metrik operasional disimpan di 'outputs/or/vrp_results.json'"
    )


if __name__ == "__main__":
    main()

import math

import numpy as np
import pandas as pd
from mealpy import FloatVar
from mealpy.swarm_based import GWO

try:
    from sklearn.cluster import KMeans

    _HAS_SKLEARN = True
except ImportError:
    _HAS_SKLEARN = False


def hitung_jarak_haversine(lat1, lon1, lat2, lon2):
    """Haversine scalar (dipertahankan untuk kompatibilitas/pemakaian satuan)."""
    R = 6371.0
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.asin(math.sqrt(a))
    return R * c


def haversine_matrix(lat1, lon1, lat2, lon2):
    """
    Versi vektor dari Haversine.
    lat1/lon1: array sekolah (n,) | lat2/lon2: array hub (m,)
    Return: matriks jarak (n, m) km. Menggantikan loop python di fitness
    function, yang sebelumnya jadi bottleneck terbesar (dipanggil tiap
    wolf x tiap epoch x tiap sekolah x tiap hub).
    """
    lat1 = np.radians(np.asarray(lat1))[:, None]
    lon1 = np.radians(np.asarray(lon1))[:, None]
    lat2 = np.radians(np.asarray(lat2))[None, :]
    lon2 = np.radians(np.asarray(lon2))[None, :]

    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    c = 2 * np.arcsin(np.sqrt(a))
    return 6371.0 * c


def assign_capacitated(df_sorted, hubs, kapasitas_hub):
    """
    Tugaskan tiap sekolah (urut pd terbesar -> terkecil) ke hub terdekat
    yang masih muat kapasitasnya. Dipakai baik di fitness function GWO
    maupun di assignment final, supaya logikanya konsisten satu sumber.
    """
    n_hub = len(hubs)
    lat_sekolah = df_sorted["latitude"].to_numpy()
    lon_sekolah = df_sorted["longitude"].to_numpy()
    pd_sekolah = df_sorted["pd"].to_numpy()

    jarak_matrix = haversine_matrix(lat_sekolah, lon_sekolah, hubs[:, 0], hubs[:, 1])

    kapasitas_terpakai = np.zeros(n_hub)
    hub_id = np.full(len(df_sorted), -1, dtype=int)
    total_jarak = 0.0
    penalti = 0.0

    for i in range(len(df_sorted)):
        muatan = pd_sekolah[i]
        sisa = kapasitas_hub - kapasitas_terpakai
        tersedia_idx = np.where(sisa >= muatan)[0]

        if len(tersedia_idx) > 0:
            terpilih = tersedia_idx[np.argmin(jarak_matrix[i, tersedia_idx])]
        else:
            # Semua hub penuh (kondisi ekstrem) -> paksa ke hub terdekat absolut
            terpilih = np.argmin(jarak_matrix[i])
            penalti += (kapasitas_terpakai[terpilih] + muatan - kapasitas_hub) * 5000

        hub_id[i] = terpilih
        kapasitas_terpakai[terpilih] += muatan
        total_jarak += jarak_matrix[i, terpilih] * muatan

    return hub_id, total_jarak, penalti, kapasitas_terpakai


def kmeans_weighted_init(df_sekolah, n_hub, random_state=42):
    """
    Inisialisasi lokasi hub dengan weighted K-Means (bobot = jumlah siswa).
    Titik awal jadi dekat dengan kepadatan sekolah sungguhan, bukan acak
    di seluruh bounding box -- ini kunci utama menghindari fitness landscape
    yang datar/plateu di awal pencarian.
    """
    coords = df_sekolah[["latitude", "longitude"]].to_numpy()
    weights = df_sekolah["pd"].to_numpy()

    if _HAS_SKLEARN:
        km = KMeans(n_clusters=n_hub, n_init=10, random_state=random_state)
        km.fit(coords, sample_weight=weights)
        return km.cluster_centers_

    # Fallback tanpa scikit-learn: sampling terbobot pd sebagai seed awal
    print(
        "[CFLP] scikit-learn tidak ditemukan, pakai fallback sampling terbobot. "
        "Disarankan: pip install scikit-learn"
    )
    rng = np.random.default_rng(random_state)
    idx = rng.choice(
        len(df_sekolah), size=n_hub, replace=False, p=weights / weights.sum()
    )
    return coords[idx].copy()


def lloyd_refine(df_sorted, hubs_init, kapasitas_hub, max_iter=30, tol=1e-4):
    """
    Location-Allocation alternation (mirip Lloyd's algorithm tapi capacitated):
      1) Assign sekolah ke hub terdekat yang masih muat.
      2) Update lokasi tiap hub = centroid berbobot pd dari sekolah yang
         ditugaskan padanya.
      3) Ulangi sampai konvergen.

    Ini lebih efektif dibanding swarm search murni untuk CFLP karena tiap
    langkah adalah perbaikan langsung terhadap assignment saat itu --
    tidak bergantung pada GWO "menebak" arah perbaikan di ruang pencarian
    yang sebagian besar datar.
    """
    hubs = hubs_init.copy()
    prev_cost = np.inf

    for it in range(max_iter):
        hub_id, total_jarak, penalti, _ = assign_capacitated(
            df_sorted, hubs, kapasitas_hub
        )
        cost = total_jarak + penalti

        new_hubs = hubs.copy()
        lat_arr = df_sorted["latitude"].to_numpy()
        lon_arr = df_sorted["longitude"].to_numpy()
        pd_arr = df_sorted["pd"].to_numpy()

        for h in range(len(hubs)):
            mask = hub_id == h
            if mask.sum() == 0:
                continue  # hub tanpa sekolah, biarkan di posisi lama
            bobot = pd_arr[mask]
            new_hubs[h, 0] = np.average(lat_arr[mask], weights=bobot)
            new_hubs[h, 1] = np.average(lon_arr[mask], weights=bobot)

        shift = np.abs(new_hubs - hubs).max()
        hubs = new_hubs

        print(
            f"[Lloyd] Iter {it + 1}: Cost={cost:,.2f} | Pergeseran hub maks={shift:.6f}"
        )

        if abs(prev_cost - cost) < tol and shift < 1e-5:
            print("[Lloyd] Konvergen, berhenti lebih awal.")
            break
        prev_cost = cost

    return hubs


def run_cflp(
    df_sekolah,
    kapasitas_hub,
    buffer_hubs=0.0,
    gwo_refine=True,
    gwo_epoch=80,
    gwo_pop=40,
    gwo_radius_deg=0.05,
):
    """
    Pipeline penentuan lokasi Hub Sentral:
      1) Hitung jumlah hub dibutuhkan (+ buffer).
      2) Inisialisasi lokasi hub dengan weighted K-Means.
      3) Refine dengan Lloyd-style capacitated location-allocation.
      4) (Opsional) Fine-tuning lokal dengan GWO di sekitar hasil Lloyd's,
         pakai bounds yang dipersempit (gwo_radius_deg), bukan seluruh
         bounding box -- supaya GWO mencari perbaikan lokal, bukan random
         search buta di ruang 84 dimensi yang sangat luas (penyebab utama
         "no improvement" di versi sebelumnya).
    """
    total_siswa = df_sekolah["pd"].sum()
    jumlah_hub_dibutuhkan = math.ceil((total_siswa / kapasitas_hub) * (1 + buffer_hubs))

    print(f"\n[CFLP] Total Siswa: {total_siswa}")
    print(
        f"[CFLP] Estimasi Dapur Sentral (Hub) Dibutuhkan: {jumlah_hub_dibutuhkan} (Termasuk Buffer)"
    )

    df_sekolah_sorted = df_sekolah.sort_values(by="pd", ascending=False).reset_index(
        drop=True
    )

    # --- Tahap 1: Inisialisasi cerdas ---
    print("[CFLP] Inisialisasi lokasi hub dengan weighted K-Means...")
    hubs_init = kmeans_weighted_init(df_sekolah_sorted, jumlah_hub_dibutuhkan)

    # --- Tahap 2: Refinement Lloyd's (capacitated location-allocation) ---
    print("[CFLP] Refinement lokasi hub dengan capacitated location-allocation...")
    hubs_lloyd = lloyd_refine(df_sekolah_sorted, hubs_init, kapasitas_hub)

    lokasi_hubs = hubs_lloyd

    # --- Tahap 3 (opsional): Fine-tuning lokal dengan GWO ---
    if gwo_refine:
        print("[CFLP] Fine-tuning lokal dengan Grey Wolf Optimizer...")

        def fitness_function(solusi):
            hubs = np.reshape(solusi, (jumlah_hub_dibutuhkan, 2))
            _, total_jarak, penalti, _ = assign_capacitated(
                df_sekolah_sorted, hubs, kapasitas_hub
            )
            return total_jarak + penalti

        # Bounds dipersempit di sekitar hasil Lloyd's
        lb = (hubs_lloyd - gwo_radius_deg).flatten().tolist()
        ub = (hubs_lloyd + gwo_radius_deg).flatten().tolist()

        problem = {
            "bounds": FloatVar(lb=lb, ub=ub),
            "obj_func": fitness_function,
            "minmax": "min",
            "log_to": "console",
        }

        model = GWO.OriginalGWO(epoch=gwo_epoch, pop_size=gwo_pop)
        g_best = model.solve(problem)

        hubs_gwo = np.reshape(g_best.solution, (jumlah_hub_dibutuhkan, 2))

        # Bandingkan hasil GWO vs Lloyd's murni, pakai yang lebih baik
        _, jarak_lloyd, pen_lloyd, _ = assign_capacitated(
            df_sekolah_sorted, hubs_lloyd, kapasitas_hub
        )
        _, jarak_gwo, pen_gwo, _ = assign_capacitated(
            df_sekolah_sorted, hubs_gwo, kapasitas_hub
        )

        cost_lloyd = jarak_lloyd + pen_lloyd
        cost_gwo = jarak_gwo + pen_gwo

        print(
            f"[CFLP] Cost Lloyd's: {cost_lloyd:,.2f} | Cost GWO fine-tune: {cost_gwo:,.2f}"
        )

        lokasi_hubs = hubs_gwo if cost_gwo < cost_lloyd else hubs_lloyd

    # --- Assignment final (sumber tunggal: assign_capacitated) ---
    hub_id_final, total_jarak_final, penalti_final, _ = assign_capacitated(
        df_sekolah_sorted, lokasi_hubs, kapasitas_hub
    )
    df_sekolah_sorted["hub_id"] = hub_id_final

    print(
        f"[CFLP] Pencarian selesai. Total jarak berbobot akhir: {total_jarak_final:,.2f} km*siswa"
    )
    print("[CFLP] Sekolah telah dipetakan ke Hub masing-masing.")

    return lokasi_hubs, df_sekolah_sorted

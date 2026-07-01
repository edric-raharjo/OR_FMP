import json
import math
import os

import pandas as pd


def format_rupiah(angka):
    """Fungsi helper untuk format mata uang."""
    return f"Rp {angka:,.0f}".replace(",", ".")


def generate_dashboard():
    print("[Stats] Membaca data hasil simulasi...")

    # Pastikan direktori output tersedia
    os.makedirs("outputs/visualization", exist_ok=True)

    # 1. Load Data Asumsi & Hasil OR
    try:
        df_asumsi = (
            pd.read_csv("inputs/assumptions.csv")
            .set_index("Variabel")["Nilai"]
            .to_dict()
        )
        with open("outputs/or/vrp_results.json", "r") as f:
            vrp_data = json.load(f)
    except FileNotFoundError:
        print(
            "[Error] Data tidak ditemukan. Pastikan Anda sudah menjalankan 'python main.py' terlebih dahulu."
        )
        return

    # 2. Inisialisasi Variabel Agregat
    total_hubs = len(vrp_data)
    total_sekolah = sum(hub["total_sekolah"] for hub in vrp_data)
    total_porsi = sum(hub["total_porsi"] for hub in vrp_data)
    total_vans = 0
    total_jarak_km = 0
    total_waktu_rute = 0

    waktu_bongkar_muat = int(df_asumsi.get("WAKTU_BONGKAR_MUAT", 20))
    kecepatan_kmj = int(df_asumsi.get("KECEPATAN_KENDARAAN", 30))

    # Pengelompokan Jadwal Masak untuk Grafik
    jadwal_masak_distribusi = {}

    # 3. Proses Perhitungan Mendetail
    for hub in vrp_data:
        total_vans += len(hub["rute_kendaraan"])

        # Ekstrak Jam Masak (Ambil 2 digit pertama)
        jam_masak_str = str(hub["waktu_mulai_masak"]).split(":")[0]
        if "(Hari Sebelumnya)" in hub["waktu_mulai_masak"]:
            jam_masak_str = f"H-1 {jam_masak_str}:00"
        else:
            jam_masak_str = f"{jam_masak_str}:00 WIB"

        jadwal_masak_distribusi[jam_masak_str] = (
            jadwal_masak_distribusi.get(jam_masak_str, 0) + 1
        )

        for rute in hub["rute_kendaraan"]:
            total_waktu_rute += rute["waktu_tempuh_menit"]

            # Hitung Jarak Tempuh Berdasarkan Waktu
            # node dihitung dari separator ' -> ', kurangi 2 (Depot awal & akhir) untuk dapat jumlah sekolah
            jumlah_stop = len(rute["rute"].split(" -> ")) - 2

            # Waktu berkendara murni = Total waktu - (jumlah stop * waktu bongkar muat)
            waktu_berkendara_murni = max(
                0, rute["waktu_tempuh_menit"] - (jumlah_stop * waktu_bongkar_muat)
            )
            jarak_km = (waktu_berkendara_murni / 60.0) * kecepatan_kmj
            total_jarak_km += jarak_km

    # 4. Kalkulasi Biaya (Daily)
    biaya_makanan = total_porsi * int(
        df_asumsi.get("BIAYA_BAHAN_BAKU_PER_PORSI", 15000)
    )
    biaya_sewa_armada = total_vans * int(
        df_asumsi.get("BIAYA_SEWA_VAN_PER_HARI", 300000)
    )
    biaya_supir = total_vans * int(df_asumsi.get("GAJI_SUPIR_PER_HARI", 150000))
    biaya_bbm = total_jarak_km * int(df_asumsi.get("BIAYA_BBM_PER_KM", 1500))

    total_biaya_harian = biaya_makanan + biaya_sewa_armada + biaya_supir + biaya_bbm

    # 5. Persiapan Data untuk Chart.js
    jadwal_labels = list(jadwal_masak_distribusi.keys())
    jadwal_data = list(jadwal_masak_distribusi.values())

    biaya_labels = ["Bahan Baku Makanan", "Sewa Armada", "Gaji Supir", "BBM"]
    biaya_data = [biaya_makanan, biaya_sewa_armada, biaya_supir, biaya_bbm]

    # 6. Pembuatan Template HTML (Dashboard)
    html_content = f"""
    <!DOCTYPE html>
    <html lang="id">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Dashboard Operasional MBG</title>
        <!-- Bootstrap CSS -->
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <!-- Chart.js -->
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            body {{ background-color: #f8f9fc; padding-top: 20px; }}
            .card-kpi {{ border-left: 4px solid #4e73df; box-shadow: 0 0.15rem 1.75rem 0 rgba(58, 59, 69, 0.15); }}
            .card-kpi-success {{ border-left: 4px solid #1cc88a; }}
            .card-kpi-warning {{ border-left: 4px solid #f6c23e; }}
            .card-kpi-danger {{ border-left: 4px solid #e74a3b; }}
            .icon-kpi {{ font-size: 2rem; color: #dddfeb; }}
        </style>
    </head>
    <body>
    <div class="container mb-5">
        <h2 class="mb-4 text-gray-800">📊 Laporan Eksekutif: Simulasi Operasional MBG</h2>

        <!-- ROW 1: KPI Cards -->
        <div class="row mb-4">
            <div class="col-xl-3 col-md-6 mb-4">
                <div class="card card-kpi h-100 py-2">
                    <div class="card-body">
                        <div class="text-xs font-weight-bold text-primary text-uppercase mb-1">Total Porsi Tersalurkan</div>
                        <div class="h3 mb-0 font-weight-bold text-gray-800">{total_porsi:,}</div>
                        <small class="text-muted">Ke {total_sekolah} Sekolah</small>
                    </div>
                </div>
            </div>
            <div class="col-xl-3 col-md-6 mb-4">
                <div class="card card-kpi-success h-100 py-2">
                    <div class="card-body">
                        <div class="text-xs font-weight-bold text-success text-uppercase mb-1">Dapur Sentral Aktif</div>
                        <div class="h3 mb-0 font-weight-bold text-gray-800">{total_hubs} Hubs</div>
                        <small class="text-muted">SLA Kapasitas Terjaga</small>
                    </div>
                </div>
            </div>
            <div class="col-xl-3 col-md-6 mb-4">
                <div class="card card-kpi-warning h-100 py-2">
                    <div class="card-body">
                        <div class="text-xs font-weight-bold text-warning text-uppercase mb-1">Total Armada Kendaraan</div>
                        <div class="h3 mb-0 font-weight-bold text-gray-800">{total_vans} Blind Van</div>
                        <small class="text-muted">Jarak Est: {total_jarak_km:,.1f} Km/hari</small>
                    </div>
                </div>
            </div>
            <div class="col-xl-3 col-md-6 mb-4">
                <div class="card card-kpi-danger h-100 py-2">
                    <div class="card-body">
                        <div class="text-xs font-weight-bold text-danger text-uppercase mb-1">Estimasi Biaya Harian</div>
                        <div class="h4 mb-0 font-weight-bold text-gray-800">{format_rupiah(total_biaya_harian)}</div>
                        <small class="text-muted">Termasuk BBM & Gaji</small>
                    </div>
                </div>
            </div>
        </div>

        <!-- ROW 2: Charts -->
        <div class="row">
            <!-- Pie Chart Biaya -->
            <div class="col-lg-6 mb-4">
                <div class="card shadow mb-4">
                    <div class="card-header py-3">
                        <h6 class="m-0 font-weight-bold text-primary">Komposisi Biaya Operasional</h6>
                    </div>
                    <div class="card-body">
                        <canvas id="costChart"></canvas>
                    </div>
                </div>
            </div>

            <!-- Bar Chart Jadwal Masak -->
            <div class="col-lg-6 mb-4">
                <div class="card shadow mb-4">
                    <div class="card-header py-3">
                        <h6 class="m-0 font-weight-bold text-primary">Distribusi Jadwal Mulai Masak (Kitchen Shift)</h6>
                    </div>
                    <div class="card-body">
                        <canvas id="cookChart"></canvas>
                        <p class="mt-3 text-sm text-muted">Berdasarkan SLA pengiriman pukul 10:30 dengan kecepatan masak {df_asumsi.get("KECEPATAN_MASAK_PER_JAM")} porsi/jam.</p>
                    </div>
                </div>
            </div>
        </div>

        <!-- ROW 3: SLA Info -->
        <div class="row">
            <div class="col-lg-12">
                <div class="card shadow mb-4">
                    <div class="card-header py-3">
                        <h6 class="m-0 font-weight-bold text-primary">Metrik SLA (Service Level Agreement)</h6>
                    </div>
                    <div class="card-body">
                        <ul class="list-group list-group-flush">
                            <li class="list-group-item d-flex justify-content-between align-items-center">
                                Rata-rata Beban per Dapur Sentral
                                <span class="badge bg-primary rounded-pill">{int(total_porsi / total_hubs)} Porsi</span>
                            </li>
                            <li class="list-group-item d-flex justify-content-between align-items-center">
                                Rata-rata Waktu Pengiriman per Kendaraan (Termasuk Loading)
                                <span class="badge bg-info rounded-pill">{int(total_waktu_rute / total_vans)} Menit</span>
                            </li>
                            <li class="list-group-item d-flex justify-content-between align-items-center">
                                Batas Waktu Maksimal Pengiriman (Target SLA)
                                <span class="badge bg-success rounded-pill">{df_asumsi.get("TIME_WINDOW_DELIVERY")} Menit</span>
                            </li>
                            <li class="list-group-item d-flex justify-content-between align-items-center">
                                Utilisasi Biaya per Porsi (Unit Economics)
                                <span class="badge bg-dark rounded-pill">{format_rupiah(total_biaya_harian / total_porsi)} / Porsi</span>
                            </li>
                        </ul>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script>
        // Data for Cost Pie Chart
        const costCtx = document.getElementById('costChart').getContext('2d');
        new Chart(costCtx, {{
            type: 'doughnut',
            data: {{
                labels: {json.dumps(biaya_labels)},
                datasets: [{{
                    data: {json.dumps(biaya_data)},
                    backgroundColor: ['#4e73df', '#1cc88a', '#36b9cc', '#f6c23e'],
                    hoverOffset: 4
                }}]
            }},
            options: {{ responsive: true, plugins: {{ tooltip: {{ callbacks: {{
                label: function(context) {{
                    let label = context.label || '';
                    if (label) label += ': Rp ';
                    label += context.raw.toLocaleString('id-ID');
                    return label;
                }}
            }} }} }} }}
        }});

        // Data for Cooking Schedule Bar Chart
        const cookCtx = document.getElementById('cookChart').getContext('2d');
        new Chart(cookCtx, {{
            type: 'bar',
            data: {{
                labels: {json.dumps(jadwal_labels)},
                datasets: [{{
                    label: 'Jumlah Dapur Sentral',
                    data: {json.dumps(jadwal_data)},
                    backgroundColor: '#e74a3b',
                }}]
            }},
            options: {{ responsive: true, scales: {{ y: {{ beginAtZero: true, ticks: {{ stepSize: 1 }} }} }} }}
        }});
    </script>
    </body>
    </html>
    """

    output_path = "outputs/visualization/dashboard.html"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"[SUCCESS] Dashboard Statistik berhasil digenerate di '{output_path}'")
    print(
        "Buka file tersebut di browser untuk melihat ringkasan performa dan estimasi biaya!"
    )


if __name__ == "__main__":
    generate_dashboard()

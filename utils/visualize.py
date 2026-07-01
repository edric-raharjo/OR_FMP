import json
import os

import folium
import pandas as pd
from folium import plugins


def create_map():
    print("Membaca data keluaran OR...")
    # Pastikan direktori output tersedia
    os.makedirs("outputs/visualization", exist_ok=True)

    # Muat Data
    df_sekolah = pd.read_csv("outputs/or/cflp_assigned_schools.csv")
    with open("outputs/or/vrp_results.json", "r") as f:
        vrp_data = json.load(f)

    # Inisialisasi Peta (Berpusat di Surabaya)
    avg_lat = df_sekolah["latitude"].mean()
    avg_lon = df_sekolah["longitude"].mean()
    m = folium.Map(location=[avg_lat, avg_lon], zoom_start=12, tiles="CartoDB positron")

    # ==========================================
    # LAYER 1: Topline Map (Sekolah & Hub Saja)
    # ==========================================
    layer_topline = folium.FeatureGroup(name="Topline: Fasilitas & Sekolah", show=True)

    # Plot Sekolah
    for _, sekolah in df_sekolah.iterrows():
        folium.CircleMarker(
            location=[sekolah["latitude"], sekolah["longitude"]],
            radius=3,
            color="blue",
            fill=True,
            fill_color="blue",
            fill_opacity=0.6,
            tooltip=f"{sekolah['Nama Satuan Pendidikan']} ({sekolah['pd']} siswa)",
        ).add_to(layer_topline)

    # Plot Hub (Hanya marker dasar)
    for hub in vrp_data:
        folium.Marker(
            location=[hub["lat"], hub["lon"]],
            icon=folium.Icon(color="red", icon="fire", prefix="fa"),
            tooltip=f"Dapur Sentral {hub['hub_id']}",
        ).add_to(layer_topline)

    layer_topline.add_to(m)

    # ==========================================
    # LAYER 2: Zoom in Hub (Routing & Info Operasional)
    # ==========================================
    layer_routing = folium.FeatureGroup(
        name="Mode Operasional: Rute & Info VRP", show=False
    )
    colors = ["green", "purple", "orange", "darkred", "cadetblue", "darkgreen", "black"]

    for hub in vrp_data:
        # 1. Buat Popup HTML yang rapi
        html_popup = f"""
        <div style="width: 300px; font-family: Arial, sans-serif;">
            <h4 style="margin-bottom: 5px; color: #d9534f;">Dapur Sentral (Hub) {hub["hub_id"]}</h4>
            <b>Fasilitas:</b> Melayani {hub["total_sekolah"]} sekolah<br>
            <b>Total Muatan:</b> {hub["total_porsi"]} porsi<br>
            <b>Armada:</b> {len(hub["rute_kendaraan"])} Blind Van<br>
            <b>[*] Jadwal Mulai Masak: {hub["waktu_mulai_masak"]}</b>
            <hr style="margin: 10px 0;">
        """

        # Tambahkan detail tiap rute ke dalam popup
        for i, rute in enumerate(hub["rute_kendaraan"]):
            warna_rute = colors[i % len(colors)]
            html_popup += f"""
            <div style="font-size: 11px; margin-bottom: 8px; border-left: 3px solid {warna_rute}; padding-left: 5px;">
                <b>Van {rute["vehicle_id"]}</b> ({rute["muatan_porsi"]} porsi | {rute["waktu_tempuh_menit"]} mnt)<br>
                <i>Jalur: {rute["rute"]}</i>
            </div>
            """
        html_popup += "</div>"

        # Taruh Marker berukuran besar beserta popup-nya
        folium.Marker(
            location=[hub["lat"], hub["lon"]],
            icon=folium.Icon(color="darkred", icon="info-sign"),
            popup=folium.Popup(html_popup, max_width=350),
            tooltip=f"Klik untuk Info Operasional Dapur {hub['hub_id']}",
        ).add_to(layer_routing)

        # 2. Gambar Garis Rute (PolyLine)
        for i, rute in enumerate(hub["rute_kendaraan"]):
            warna_rute = colors[i % len(colors)]
            nodes = rute["rute"].split(" -> ")
            koordinat_rute = []

            for node in nodes:
                if node.startswith("Dapur Sentral"):
                    koordinat_rute.append([hub["lat"], hub["lon"]])
                else:
                    # Lookup koordinat sekolah dari dataframe
                    sekolah_match = df_sekolah[
                        df_sekolah["Nama Satuan Pendidikan"] == node
                    ]
                    if not sekolah_match.empty:
                        lat_s = sekolah_match.iloc[0]["latitude"]
                        lon_s = sekolah_match.iloc[0]["longitude"]
                        koordinat_rute.append([lat_s, lon_s])

            # Gambar garisnya jika koordinat valid
            if len(koordinat_rute) > 1:
                folium.PolyLine(
                    locations=koordinat_rute,
                    color=warna_rute,
                    weight=3,
                    opacity=0.8,
                    tooltip=f"Rute Van {rute['vehicle_id']} (Hub {hub['hub_id']})",
                ).add_to(layer_routing)

    layer_routing.add_to(m)

    # Tambahkan kontrol layer agar pengguna bisa toggle antara Topline dan Routing
    folium.LayerControl(collapsed=False).add_to(m)

    # Ekspor Peta
    output_path = "outputs/visualization/map_mbg.html"
    m.save(output_path)
    print(f"[SUCCESS] Peta interaktif berhasil digenerate di '{output_path}'")
    print(
        "Buka file tersebut di browser (Chrome/Firefox/Edge) untuk melihat visualisasi!"
    )


if __name__ == "__main__":
    create_map()

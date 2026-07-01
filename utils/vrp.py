import math

import numpy as np
from geopy.distance import geodesic
from ortools.constraint_solver import pywrapcp, routing_enums_pb2


def hitung_jarak(lat1, lon1, lat2, lon2):
    return geodesic((lat1, lon1), (lat2, lon2)).kilometers


def run_vrptw(hub_id, hub_coords, df_sekolah_hub, asumsi):
    """
    Menjalankan Capacitated Vehicle Routing Problem with Time Windows (CVRPTW)
    untuk satu Hub tertentu menggunakan Google OR-Tools.
    """
    # Ekstrak Asumsi
    kapasitas_van = int(asumsi["KAPASITAS_KENDARAAN"])
    waktu_bongkar = int(asumsi["WAKTU_BONGKAR_MUAT"])
    kecepatan_kmj = int(asumsi["KECEPATAN_KENDARAAN"])
    max_time_window = int(asumsi["TIME_WINDOW_DELIVERY"])

    # Pembuatan Node (Index 0 adalah Depot/Hub)
    nodes = [
        {
            "nama": f"Dapur Sentral {hub_id}",
            "lat": hub_coords[0],
            "lon": hub_coords[1],
            "pd": 0,
        }
    ]
    for _, s in df_sekolah_hub.iterrows():
        nodes.append(
            {
                "nama": s["Nama Satuan Pendidikan"],
                "lat": s["latitude"],
                "lon": s["longitude"],
                "pd": s["pd"],
            }
        )

    num_nodes = len(nodes)
    demands = [n["pd"] for n in nodes]

    total_demand = sum(demands)
    num_vehicles = (
        math.ceil(total_demand / kapasitas_van) + 2
    )  # +2 sebagai buffer kendaraan

    # Buat Time Matrix (Waktu Tempuh)
    time_matrix = np.zeros((num_nodes, num_nodes), dtype=int)
    for i in range(num_nodes):
        for j in range(num_nodes):
            if i != j:
                jarak_km = hitung_jarak(
                    nodes[i]["lat"], nodes[i]["lon"], nodes[j]["lat"], nodes[j]["lon"]
                )
                waktu_tempuh = (jarak_km / kecepatan_kmj) * 60  # dikonversi ke menit
                time_matrix[i][j] = math.ceil(waktu_tempuh)

    # Inisialisasi OR-Tools
    manager = pywrapcp.RoutingIndexManager(num_nodes, num_vehicles, 0)
    routing = pywrapcp.RoutingModel(manager)

    # 1. Callback Waktu
    def time_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        waktu = time_matrix[from_node][to_node]
        if to_node != 0:  # Jika menuju sekolah, tambah waktu bongkar muat
            waktu += waktu_bongkar
        return int(waktu)

    transit_callback_index = routing.RegisterTransitCallback(time_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    # 2. Callback Kapasitas Muatan
    def demand_callback(from_index):
        from_node = manager.IndexToNode(from_index)
        return int(demands[from_node])

    demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)

    # Tambah Constraint Kapasitas
    routing.AddDimensionWithVehicleCapacity(
        demand_callback_index, 0, [kapasitas_van] * num_vehicles, True, "Capacity"
    )

    # Tambah Constraint Waktu
    routing.AddDimension(
        transit_callback_index,
        30,  # Waktu tunggu yang diizinkan (menit)
        max_time_window,  # Maksimal batas waktu delivery
        False,
        "Time",
    )

    # Solusi Pencarian
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_parameters.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    search_parameters.time_limit.seconds = (
        5  # Beri waktu 5 detik untuk mencari rute optimum
    )

    solution = routing.SolveWithParameters(search_parameters)

    # Ekstraksi Hasil
    hasil_rute = []
    if solution:
        for vehicle_id in range(num_vehicles):
            index = routing.Start(vehicle_id)
            if routing.IsEnd(solution.Value(routing.NextVar(index))):
                continue  # Kendaraan nganggur

            rute_detail = []
            route_load = 0
            waktu_rute = 0

            while not routing.IsEnd(index):
                node_index = manager.IndexToNode(index)
                route_load += demands[node_index]
                rute_detail.append(nodes[node_index]["nama"])

                previous_index = index
                index = solution.Value(routing.NextVar(index))
                waktu_rute += routing.GetArcCostForVehicle(
                    previous_index, index, vehicle_id
                )

            rute_detail.append(
                nodes[manager.IndexToNode(index)]["nama"]
            )  # Kembali ke Depot
            hasil_rute.append(
                {
                    "vehicle_id": vehicle_id + 1,
                    "rute": " -> ".join(rute_detail),
                    "muatan_porsi": route_load,
                    "waktu_tempuh_menit": waktu_rute,
                }
            )

    return hasil_rute

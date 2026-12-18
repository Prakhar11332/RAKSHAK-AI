"""
Multi-Objective A* Ambulance Trauma Router for NH-16 Bhubaneswar, Odisha.
Uses OSMnx + NetworkX (with deterministic offline NH-16 MultiDiGraph fallback)
to balance ambulance travel time against Hospital Trauma Readiness
(ICU beds, CT scan, blood bank, neurosurgeon on-call).
"""

from __future__ import annotations

import heapq
import json
import math
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import networkx as nx  # type: ignore
    HAS_NX = True
except Exception:
    HAS_NX = False

try:
    import osmnx as ox  # type: ignore
    HAS_OSMNX = True
except Exception:
    HAS_OSMNX = False


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
HOSPITALS_PATH = DATA_DIR / "hospitals_nh16.json"
GRAPHML_CACHE_PATH = DATA_DIR / "nh16_bhubaneswar.graphml"

WEATHER_SPEED_FACTOR: Dict[str, float] = {
    "clear": 1.0,
    "light_rain": 0.85,
    "fog": 0.76,
    "heavy_rain": 0.68,
}

TRAFFIC_CORRIDOR_FACTOR: Dict[str, Dict[str, float]] = {
    "free_flow": {},
    "peak_monsoon_bottleneck": {
        "N_RASULGARH": 0.58,
        "N_JAYDEV": 0.60,
        "N_BARAMUNDA": 0.65,
        "N_VANI_VIHAR": 0.65,
    },
    "rasulgarh_flyover_jam": {
        "N_RASULGARH": 0.28,
        "N_PALASUNI": 0.35,
        "N_VANI_VIHAR": 0.45,
    },
}

# Real coordinates along NH-16 Bhubaneswar & major hospital feeder corridors
NH16_NODES: Dict[str, Tuple[float, float, str]] = {
    "N_PATRAPADA": (20.2368, 85.7640, "NH-16 Patrapada"),
    "N_AIIMS_JCT": (20.2321, 85.7753, "AIIMS Bhubaneswar Gate"),
    "N_AIIMS_FLY": (20.2425, 85.7715, "NH-16 AIIMS/Dumduma Junction"),
    "N_KHANDAGIRI": (20.2569, 85.7792, "NH-16 Khandagiri Square"),
    "N_GHATIKIA": (20.2740, 85.7748, "Ghatikia Arterial"),
    "N_SUM_HOSP": (20.2856, 85.7712, "IMS & SUM Hospital"),
    "N_BARAMUNDA": (20.2776, 85.7988, "NH-16 Baramunda ISBT"),
    "N_FIRE_STN": (20.2812, 85.8045, "NH-16 Fire Station Square"),
    "N_NAYAPALLI": (20.2895, 85.8115, "NH-16 Nayapalli / CRP"),
    "N_CAPITAL_RD": (20.2680, 85.8165, "Unit-8 / Rajmahal Link"),
    "N_CAPITAL_HOSP": (20.2588, 85.8256, "Capital Hospital Unit-6"),
    "N_JAYDEV": (20.2998, 85.8245, "NH-16 Jaydev Vihar Square"),
    "N_XAVIER": (20.3125, 85.8205, "Nandankanan Rd / Xavier Sq"),
    "N_CARE_HOSP": (20.3204, 85.8168, "CARE Hospitals Chandrasekharpur"),
    "N_PATIA_SQ": (20.3410, 85.8185, "Patia Square"),
    "N_KIMS_HOSP": (20.3547, 85.8147, "KIMS Bhubaneswar"),
    "N_ACHARYA": (20.2974, 85.8336, "NH-16 Acharya Vihar"),
    "N_SAINIK": (20.3056, 85.8315, "Apollo Hospitals / Sainik School"),
    "N_VANI_VIHAR": (20.2942, 85.8452, "NH-16 Vani Vihar Square"),
    "N_RASULGARH": (20.2896, 85.8624, "NH-16 Rasulgarh Square"),
    "N_PALASUNI": (20.3012, 85.8685, "NH-16 Palasuni"),
    "N_HANSPAL": (20.3190, 85.8748, "NH-16 Hanspal"),
    "N_PAHALA": (20.3418, 85.8812, "NH-16 Pahala"),
}

# Bidirectional arterial edges (u, v, speed_kmh, road_type)
NH16_EDGES: List[Tuple[str, str, float, str]] = [
    ("N_PATRAPADA", "N_AIIMS_JCT", 50.0, "primary"),
    ("N_PATRAPADA", "N_AIIMS_FLY", 65.0, "trunk"),
    ("N_AIIMS_JCT", "N_AIIMS_FLY", 48.0, "primary"),
    ("N_AIIMS_FLY", "N_KHANDAGIRI", 68.0, "trunk"),
    ("N_KHANDAGIRI", "N_GHATIKIA", 48.0, "secondary"),
    ("N_GHATIKIA", "N_SUM_HOSP", 45.0, "secondary"),
    ("N_SUM_HOSP", "N_BARAMUNDA", 42.0, "secondary"),
    ("N_KHANDAGIRI", "N_BARAMUNDA", 68.0, "trunk"),
    ("N_BARAMUNDA", "N_FIRE_STN", 65.0, "trunk"),
    ("N_BARAMUNDA", "N_CAPITAL_RD", 45.0, "primary"),
    ("N_CAPITAL_RD", "N_CAPITAL_HOSP", 42.0, "primary"),
    ("N_FIRE_STN", "N_NAYAPALLI", 65.0, "trunk"),
    ("N_NAYAPALLI", "N_CAPITAL_HOSP", 40.0, "secondary"),
    ("N_NAYAPALLI", "N_JAYDEV", 65.0, "trunk"),
    ("N_JAYDEV", "N_XAVIER", 52.0, "primary"),
    ("N_XAVIER", "N_CARE_HOSP", 48.0, "primary"),
    ("N_CARE_HOSP", "N_PATIA_SQ", 50.0, "primary"),
    ("N_PATIA_SQ", "N_KIMS_HOSP", 46.0, "primary"),
    ("N_JAYDEV", "N_ACHARYA", 65.0, "trunk"),
    ("N_ACHARYA", "N_SAINIK", 46.0, "primary"),
    ("N_SAINIK", "N_CARE_HOSP", 42.0, "secondary"),
    ("N_SAINIK", "N_VANI_VIHAR", 46.0, "primary"),
    ("N_ACHARYA", "N_VANI_VIHAR", 66.0, "trunk"),
    ("N_VANI_VIHAR", "N_CAPITAL_HOSP", 40.0, "secondary"),
    ("N_VANI_VIHAR", "N_RASULGARH", 66.0, "trunk"),
    ("N_RASULGARH", "N_PALASUNI", 68.0, "trunk"),
    ("N_PALASUNI", "N_HANSPAL", 70.0, "trunk"),
    ("N_HANSPAL", "N_PAHALA", 72.0, "trunk"),
    ("N_HANSPAL", "N_PATIA_SQ", 44.0, "secondary"),
    ("N_PAHALA", "N_KIMS_HOSP", 44.0, "secondary"),
]


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in meters."""
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def load_hospitals(overrides: Optional[Dict[str, Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Load the 6 NH-16 Bhubaneswar hospitals and apply optional live status overrides."""
    with open(HOSPITALS_PATH, "r", encoding="utf-8") as f:
        hospitals: List[Dict[str, Any]] = json.load(f)
    if overrides:
        for hosp in hospitals:
            hid = hosp["hospital_id"]
            if hid in overrides:
                hosp.update(overrides[hid])
    return hospitals


def _build_offline_nh16_graph(
    weather: str = "clear",
    traffic_mode: str = "free_flow",
) -> Tuple[Any, Dict[str, Dict[str, Any]]]:
    """
    Build an OSMnx-compatible NetworkX MultiDiGraph (or lightweight dict graph if NX is absent)
    representing the NH-16 Bhubaneswar corridor with weather & congestion penalties.
    """
    speed_factor = WEATHER_SPEED_FACTOR.get(weather, 1.0)
    jam_map = TRAFFIC_CORRIDOR_FACTOR.get(traffic_mode, {})
    nodes_meta: Dict[str, Dict[str, Any]] = {}
    adj: Dict[str, List[Tuple[str, float, float, str]]] = {nid: [] for nid in NH16_NODES}

    for nid, (lat, lon, label) in NH16_NODES.items():
        nodes_meta[nid] = {"y": lat, "x": lon, "label": label}

    G = nx.MultiDiGraph(crs="EPSG:4326", name="NH16_Bhubaneswar_Offline") if HAS_NX else None
    if G is not None:
        for nid, meta in nodes_meta.items():
            G.add_node(nid, **meta)

    for u, v, maxspeed, hw in NH16_EDGES:
        lat1, lon1, _ = NH16_NODES[u]
        lat2, lon2, _ = NH16_NODES[v]
        dist_m = haversine_m(lat1, lon1, lat2, lon2)
        node_congestion = min(jam_map.get(u, 1.0), jam_map.get(v, 1.0))
        eff_mps = max(3.0, (maxspeed * speed_factor * node_congestion) / 3.6)
        travel_s = dist_m / eff_mps

        adj[u].append((v, dist_m, travel_s, hw))
        adj[v].append((u, dist_m, travel_s, hw))
        if G is not None:
            G.add_edge(u, v, length=dist_m, maxspeed=maxspeed, highway=hw, travel_time=travel_s)
            G.add_edge(v, u, length=dist_m, maxspeed=maxspeed, highway=hw, travel_time=travel_s)

    return (G if G is not None else adj), nodes_meta


def _nearest_node(nodes_meta: Dict[str, Dict[str, Any]], lat: float, lon: float) -> str:
    best_id = ""
    best_d = float("inf")
    for nid, meta in nodes_meta.items():
        d = haversine_m(lat, lon, float(meta["y"]), float(meta["x"]))
        if d < best_d:
            best_d = d
            best_id = nid
    return best_id


def _astar_route(
    graph: Any,
    nodes_meta: Dict[str, Dict[str, Any]],
    start_node: str,
    goal_node: str,
    weather: str,
) -> Tuple[List[str], float, float]:
    """Compute shortest travel-time route using NetworkX A* or pure-Python heapq A*."""
    max_mps = (72.0 * WEATHER_SPEED_FACTOR.get(weather, 1.0)) / 3.6

    def heuristic(u: str, v: str) -> float:
        d = haversine_m(nodes_meta[u]["y"], nodes_meta[u]["x"], nodes_meta[v]["y"], nodes_meta[v]["x"])
        return d / max_mps

    if HAS_NX and isinstance(graph, nx.MultiDiGraph):
        path = nx.astar_path(graph, start_node, goal_node, heuristic=heuristic, weight="travel_time")
        total_dist_m = 0.0
        total_time_s = 0.0
        for a, b in zip(path[:-1], path[1:]):
            edge_data = min(graph.get_edge_data(a, b).values(), key=lambda d: d["travel_time"])
            total_dist_m += float(edge_data["length"])
            total_time_s += float(edge_data["travel_time"])
        return path, total_dist_m, total_time_s

    # Pure-Python A* fallback matching NetworkX output identically
    pq: List[Tuple[float, float, str]] = [(heuristic(start_node, goal_node), 0.0, start_node)]
    g_score: Dict[str, float] = {start_node: 0.0}
    came_from: Dict[str, str] = {}
    dist_map: Dict[str, float] = {start_node: 0.0}

    while pq:
        _, cur_g, cur = heapq.heappop(pq)
        if cur == goal_node:
            path = [cur]
            while cur in came_from:
                cur = came_from[cur]
                path.append(cur)
            path.reverse()
            return path, dist_map[goal_node], g_score[goal_node]

        if cur_g > g_score.get(cur, float("inf")):
            continue

        for nbr, d_m, t_s, _ in graph[cur]:
            cand_g = cur_g + t_s
            if cand_g < g_score.get(nbr, float("inf")):
                g_score[nbr] = cand_g
                dist_map[nbr] = dist_map[cur] + d_m
                came_from[nbr] = cur
                heapq.heappush(pq, (cand_g + heuristic(nbr, goal_node), cand_g, nbr))

    return [start_node, goal_node], 0.0, 9999.0


def compute_hospital_readiness(
    hospital: Dict[str, Any],
    requires_neurosurgeon: bool,
    requires_ct_scan: bool,
    requires_blood_bank: bool,
) -> Tuple[float, List[str]]:
    """
    Score a hospital's Trauma Readiness (0-100) tailored to the patient's trauma profile.
    """
    score = 0.0
    notes: List[str] = []

    if hospital.get("trauma_level") == "Level 1":
        score += 30.0
    else:
        score += 14.0
        notes.append("Level 2 center")

    icu_avail = int(hospital.get("icu_beds_available", 0))
    if icu_avail >= 6:
        score += 25.0
    elif icu_avail >= 2:
        score += 17.0
    elif icu_avail == 1:
        score += 8.0
        notes.append("Only 1 ICU bed left")
    else:
        score -= 35.0
        notes.append("ICU FULL (0 beds)")

    if hospital.get("ct_scan_available", False):
        score += 15.0
    elif requires_ct_scan:
        score -= 28.0
        notes.append("No CT scan available for head/polytrauma")

    if hospital.get("neurosurgeon_on_call", False):
        score += 20.0
    elif requires_neurosurgeon:
        score -= 32.0
        notes.append("No neurosurgeon on call")

    if hospital.get("blood_bank_available", False):
        score += 10.0
    elif requires_blood_bank:
        score -= 20.0
        notes.append("No blood bank stocked")

    return max(0.0, min(100.0, score)), notes


def _load_or_fetch_osmnx_graph(weather: str, use_live_osm: bool) -> Optional[Tuple[Any, Dict[str, Dict[str, Any]]]]:
    """
    Save the OSMnx graph to data/nh16_bhubaneswar.graphml on first Overpass success,
    and load from that cache whenever Overpass fails or is offline.
    """
    if not (HAS_OSMNX and HAS_NX):
        return None

    live_g = None
    if use_live_osm:
        try:
            # Fetch arterial NH-16 & hospital feeder corridor (fast & avoids Overpass 20x20km timeouts)
            arterial_filter = '["highway"~"motorway|trunk|trunk_link|primary|primary_link|secondary|secondary_link"]'
            live_g = ox.graph_from_point((20.2961, 85.8245), dist=8500, custom_filter=arterial_filter)
            GRAPHML_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            ox.save_graphml(live_g, GRAPHML_CACHE_PATH)
        except Exception as exc:
            warnings.warn(f"Live OSMnx Overpass fetch failed ({exc}); using offline NH-16 graph fallback.")
            live_g = None

    if live_g is None and GRAPHML_CACHE_PATH.exists():
        try:
            live_g = ox.load_graphml(GRAPHML_CACHE_PATH)
        except Exception:
            live_g = None

    if live_g is None:
        return None

    speed_factor = WEATHER_SPEED_FACTOR.get(weather, 1.0)
    nodes_meta: Dict[str, Dict[str, Any]] = {}
    for nid, data in live_g.nodes(data=True):
        nodes_meta[nid] = {
            "y": float(data.get("y", 20.2961)),
            "x": float(data.get("x", 85.8245)),
            "label": str(data.get("name", f"OSM Node {nid}")),
        }

    for _, _, _, edata in live_g.edges(keys=True, data=True):
        length_m = float(edata.get("length", 50.0))
        raw_spd = edata.get("maxspeed", 50.0)
        if isinstance(raw_spd, list):
            raw_spd = raw_spd[0]
        try:
            maxspeed = float(str(raw_spd).split()[0])
        except Exception:
            maxspeed = 50.0
        eff_mps = max(4.0, (maxspeed * speed_factor) / 3.6)
        edata["length"] = length_m
        edata["travel_time"] = length_m / eff_mps

    return live_g, nodes_meta


def route_ambulance_to_hospital(
    crash_lat: float,
    crash_lon: float,
    iss_score: int = 16,
    requires_neurosurgeon: bool = False,
    requires_ct_scan: bool = True,
    requires_blood_bank: bool = False,
    weather: str = "clear",
    traffic_mode: str = "free_flow",
    hospital_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
    use_live_osm: bool = False,
) -> Dict[str, Any]:
    """
    Rank all NH-16 Bhubaneswar hospitals using Multi-Objective A* combining
    ambulance ETA (with weather & traffic bottleneck penalties) and Trauma Readiness Score.
    """
    osm_loaded = _load_or_fetch_osmnx_graph(weather=weather, use_live_osm=use_live_osm)
    if osm_loaded is not None:
        graph, nodes_meta = osm_loaded
        routing_backend = "osmnx_cached_graphml_astar" if GRAPHML_CACHE_PATH.exists() else "osmnx_live_astar"
    else:
        graph, nodes_meta = _build_offline_nh16_graph(weather=weather, traffic_mode=traffic_mode)
        routing_backend = "networkx_astar_nh16_graph" if HAS_NX else "offline_astar_nh16_graph"

    start_node = _nearest_node(nodes_meta, crash_lat, crash_lon)
    hospitals = load_hospitals(overrides=hospital_overrides)

    # Severity weighting: critical neuro/polytrauma penalizes unready hospitals heavily
    severity_weight = 0.38 if (iss_score >= 20 or requires_neurosurgeon) else 0.18

    ranked: List[Dict[str, Any]] = []
    for hosp in hospitals:
        hosp_node = _nearest_node(nodes_meta, float(hosp["lat"]), float(hosp["lon"]))
        try:
            path_nodes, dist_m, travel_s = _astar_route(graph, nodes_meta, start_node, hosp_node, weather)
        except Exception:
            # Graceful fallback to built-in NH-16 corridor graph if cached OSMnx component is disconnected
            fb_graph, fb_meta = _build_offline_nh16_graph(weather=weather, traffic_mode=traffic_mode)
            fb_start = _nearest_node(fb_meta, crash_lat, crash_lon)
            fb_hosp = _nearest_node(fb_meta, float(hosp["lat"]), float(hosp["lon"]))
            path_nodes, dist_m, travel_s = _astar_route(fb_graph, fb_meta, fb_start, fb_hosp, weather)
            nodes_meta_use = fb_meta
            start_node_use = fb_start
        else:
            nodes_meta_use = nodes_meta
            start_node_use = start_node

        # Add last-mile connector from crash GPS to nearest graph node
        access_m = haversine_m(crash_lat, crash_lon, nodes_meta_use[start_node_use]["y"], nodes_meta_use[start_node_use]["x"])
        total_dist_km = (dist_m + access_m) / 1000.0
        eta_min = (travel_s / 60.0) + (access_m / 600.0) + 1.2  # +1.2 min 108 scene loading buffer

        readiness, flags = compute_hospital_readiness(
            hosp,
            requires_neurosurgeon=requires_neurosurgeon,
            requires_ct_scan=requires_ct_scan,
            requires_blood_bank=requires_blood_bank,
        )

        # Multi-Objective Cost J (lower is better)
        # Hard penalty if ICU is 0 beds
        icu_penalty = 35.0 if int(hosp.get("icu_beds_available", 0)) == 0 else 0.0
        objective_cost = eta_min + severity_weight * (100.0 - readiness) + icu_penalty

        route_coords: List[List[float]] = [[crash_lat, crash_lon]]
        checkpoints: List[str] = []
        for nid in path_nodes:
            route_coords.append([nodes_meta_use[nid]["y"], nodes_meta_use[nid]["x"]])
            checkpoints.append(nodes_meta_use[nid]["label"])
        route_coords.append([float(hosp["lat"]), float(hosp["lon"])])

        ranked.append(
            {
                "hospital_id": hosp["hospital_id"],
                "hospital_name": hosp["name"],
                "short_name": hosp["short_name"],
                "area": hosp["area"],
                "lat": hosp["lat"],
                "lon": hosp["lon"],
                "trauma_level": hosp["trauma_level"],
                "icu_beds_available": hosp["icu_beds_available"],
                "ct_scan_available": hosp["ct_scan_available"],
                "neurosurgeon_on_call": hosp["neurosurgeon_on_call"],
                "blood_bank_available": hosp["blood_bank_available"],
                "er_phone": hosp["er_phone"],
                "distance_km": round(total_dist_km, 2),
                "eta_minutes": round(eta_min, 1),
                "readiness_score": round(readiness, 1),
                "multi_objective_cost": round(objective_cost, 2),
                "readiness_flags": flags if flags else ["All required trauma capabilities ready"],
                "route_coords": route_coords,
                "checkpoints": checkpoints,
            }
        )

    ranked.sort(key=lambda item: item["multi_objective_cost"])
    recommended = ranked[0]

    # Compare against pure-nearest hospital to demonstrate multi-objective value
    nearest_by_eta = min(ranked, key=lambda item: item["eta_minutes"])
    selection_rationale = (
        f"Selected {recommended['short_name']} (ETA {recommended['eta_minutes']} min, "
        f"Trauma Readiness {recommended['readiness_score']}/100)."
    )
    if recommended["hospital_id"] != nearest_by_eta["hospital_id"]:
        selection_rationale += (
            f" Bypassed closer {nearest_by_eta['short_name']} ({nearest_by_eta['eta_minutes']} min) "
            f"due to readiness gaps: {', '.join(nearest_by_eta['readiness_flags'])}."
        )

    return {
        "routing_backend": routing_backend,
        "weather": weather,
        "traffic_mode": traffic_mode,
        "crash_coordinates": {"lat": crash_lat, "lon": crash_lon},
        "nearest_highway_node": nodes_meta[start_node]["label"],
        "recommended_hospital": recommended,
        "ranked_hospitals": ranked,
        "selection_rationale": selection_rationale,
    }

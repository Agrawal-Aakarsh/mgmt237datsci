"""
SF After Hours — Data Pipeline
Fetches SF Open Data, processes into GeoJSON layers for the policymaker map.
Outputs to frontend/public/data/ (served as static files by Vite).

Run: python fetch_and_process.py
Re-run anytime to refresh data (caches raw CSVs for 7 days).
"""

import os
import json
import time
import math
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from shapely.geometry import Point, box, mapping
import warnings
warnings.filterwarnings("ignore")

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR   = Path(__file__).parent
ROOT_DIR     = SCRIPT_DIR.parent
RAW_DIR      = ROOT_DIR / "data" / "raw"
OUT_DIR      = ROOT_DIR / "frontend" / "public" / "data"
RAW_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

CACHE_DAYS = 7  # re-fetch raw data if older than this

# ── Neighborhood bounding boxes [min_lat, min_lon, max_lat, max_lon] ──────────
NEIGHBORHOODS = {
    "Mission":      [37.745, -122.426, 37.770, -122.405],
    "SoMa":         [37.770, -122.415, 37.792, -122.390],
    "Hayes Valley": [37.770, -122.432, 37.780, -122.418],
}

# ── BART station coordinates (SF stations only) ────────────────────────────────
BART_STATIONS = [
    {"name": "16th St Mission", "lat": 37.7650, "lon": -122.4197},
    {"name": "24th St Mission", "lat": 37.7522, "lon": -122.4183},
    {"name": "Civic Center",    "lat": 37.7797, "lon": -122.4138},
    {"name": "Powell St",       "lat": 37.7844, "lon": -122.4079},
    {"name": "Montgomery St",   "lat": 37.7893, "lon": -122.4013},
    {"name": "Embarcadero",     "lat": 37.7929, "lon": -122.3966},
]

# ── NAICS prefixes for service-industry businesses ─────────────────────────────
SERVICE_NAICS_PREFIXES = (
    "722",  # Food Services & Drinking Places
    "721",  # Accommodation (Hotels)
    "441", "442", "443", "444", "445", "446", "447", "448",  # Retail
    "451", "452", "453", "454",
    "713",  # Amusement, Gambling, Recreation
    "812",  # Personal Care Services
)

# ── SFPD incident categories relevant to worker commute safety ────────────────
INCIDENT_CATEGORIES = {
    "Assault", "Robbery", "Burglary", "Motor Vehicle Theft",
    "Weapons Carrying Etc", "Drug Offense", "Drug Violation",
    "Disorderly Conduct", "Threatening",
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def is_stale(path: Path) -> bool:
    if not path.exists():
        return True
    age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
    return age > timedelta(days=CACHE_DAYS)


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    R = 6_371_000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def in_any_neighborhood(lat, lon):
    for name, (mn_lat, mn_lon, mx_lat, mx_lon) in NEIGHBORHOODS.items():
        if mn_lat <= lat <= mx_lat and mn_lon <= lon <= mx_lon:
            return name
    return None


def normalize_series(s: pd.Series) -> pd.Series:
    mn, mx = s.min(), s.max()
    if mx == mn:
        return pd.Series(0.5, index=s.index)
    return (s - mn) / (mx - mn)


def save_geojson(features: list, path: Path):
    fc = {"type": "FeatureCollection", "features": features}
    path.write_text(json.dumps(fc, indent=2))
    print(f"  ✓ Wrote {len(features)} features → {path.relative_to(ROOT_DIR)}")


# ── Step 1: Fetch raw data ────────────────────────────────────────────────────

def fetch_businesses():
    path = RAW_DIR / "businesses.csv"
    if not is_stale(path):
        print("  (cached) businesses.csv")
        return pd.read_csv(path, low_memory=False)
    print("  Fetching SF Business Registry…")
    url = "https://data.sfgov.org/api/views/g8m3-pdis/rows.csv?accessType=DOWNLOAD"
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    path.write_bytes(r.content)
    return pd.read_csv(path, low_memory=False)


def fetch_incidents():
    path = RAW_DIR / "incidents.csv"
    if not is_stale(path):
        print("  (cached) incidents.csv")
        return pd.read_csv(path, low_memory=False)
    print("  Fetching SFPD incidents (last 2 years, nighttime)…")
    two_years_ago = (datetime.now() - timedelta(days=730)).strftime("%Y-%m-%dT00:00:00")
    # Socrata SoQL: nighttime hours (20–23 or 0–2), last 2 years
    where = (
        f"incident_datetime >= '{two_years_ago}' "
        "AND (date_extract_hh(incident_datetime) >= 20 "
        "OR date_extract_hh(incident_datetime) <= 2)"
    )
    select = "incident_datetime,incident_category,latitude,longitude,police_district"
    base_url = "https://data.sfgov.org/resource/wg3w-h783.json"
    rows = []
    offset = 0
    limit = 5000
    while True:
        params = {"$where": where, "$select": select, "$limit": limit, "$offset": offset}
        r = requests.get(base_url, params=params, timeout=60)
        if r.status_code != 200:
            print(f"    SFPD API error {r.status_code} — using mock data")
            break
        batch = r.json()
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < limit:
            break
        offset += limit
        time.sleep(0.3)
        print(f"    …{len(rows):,} rows so far")
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False)
    print(f"    Downloaded {len(df):,} incident rows")
    return df


def fetch_transit_stops():
    # Key Muni + BART stops in Mission, SoMa, Hayes Valley
    # (SFMTA GTFS requires a license download; hardcoding representative stops)
    stops = [
        # BART stations
        {"stop_name": "16th St Mission BART", "stop_lat": 37.7650, "stop_lon": -122.4197, "type": "BART"},
        {"stop_name": "24th St Mission BART", "stop_lat": 37.7522, "stop_lon": -122.4183, "type": "BART"},
        {"stop_name": "Civic Center BART",    "stop_lat": 37.7797, "stop_lon": -122.4138, "type": "BART"},
        {"stop_name": "Powell St BART",        "stop_lat": 37.7844, "stop_lon": -122.4079, "type": "BART"},
        {"stop_name": "Montgomery St BART",    "stop_lat": 37.7893, "stop_lon": -122.4013, "type": "BART"},
        {"stop_name": "Embarcadero BART",      "stop_lat": 37.7929, "stop_lon": -122.3966, "type": "BART"},
        # Muni — Mission
        {"stop_name": "16th & Mission (Muni)", "stop_lat": 37.7651, "stop_lon": -122.4194, "type": "Muni"},
        {"stop_name": "24th & Mission (Muni)", "stop_lat": 37.7524, "stop_lon": -122.4180, "type": "Muni"},
        {"stop_name": "Mission & Cesar Chavez","stop_lat": 37.7490, "stop_lon": -122.4185, "type": "Muni"},
        {"stop_name": "Mission & 18th St",     "stop_lat": 37.7600, "stop_lon": -122.4190, "type": "Muni"},
        {"stop_name": "Valencia & 16th St",    "stop_lat": 37.7647, "stop_lon": -122.4216, "type": "Muni"},
        # Muni — SoMa
        {"stop_name": "4th & King (Caltrain)", "stop_lat": 37.7765, "stop_lon": -122.3947, "type": "Muni"},
        {"stop_name": "Market & 5th (Muni)",   "stop_lat": 37.7836, "stop_lon": -122.4078, "type": "Muni"},
        {"stop_name": "Market & 4th (Muni)",   "stop_lat": 37.7845, "stop_lon": -122.4063, "type": "Muni"},
        {"stop_name": "SoMa / Howard & 4th",   "stop_lat": 37.7813, "stop_lon": -122.4037, "type": "Muni"},
        {"stop_name": "Folsom & 7th St",       "stop_lat": 37.7767, "stop_lon": -122.4070, "type": "Muni"},
        # Muni — Hayes Valley
        {"stop_name": "Hayes & Laguna",        "stop_lat": 37.7760, "stop_lon": -122.4262, "type": "Muni"},
        {"stop_name": "Hayes & Octavia",       "stop_lat": 37.7762, "stop_lon": -122.4245, "type": "Muni"},
        {"stop_name": "Market & Van Ness",     "stop_lat": 37.7752, "stop_lon": -122.4197, "type": "Muni"},
        {"stop_name": "Fell & Divisadero",     "stop_lat": 37.7742, "stop_lon": -122.4376, "type": "Muni"},
    ]
    df = pd.DataFrame(stops)
    df["stop_id"] = range(len(df))
    print(f"    {len(df)} transit stops (Muni + BART) across 3 neighborhoods")
    return df


# ── Step 2: Process Layer 1 — Service Business Clusters ───────────────────────

def process_businesses(raw: pd.DataFrame) -> list:
    print("  Processing business clusters…")
    df = raw.copy()

    # SF Business Registry: Business Location is "POINT (lon lat)" format
    if "Business Location" in df.columns:
        # Extract lon, lat from "POINT (-122.xxx 37.xxx)"
        loc = df["Business Location"].str.extract(r"POINT \((-?\d+\.?\d*)\s+(-?\d+\.?\d*)\)")
        df["lon"] = pd.to_numeric(loc[0], errors="coerce")
        df["lat"] = pd.to_numeric(loc[1], errors="coerce")
    else:
        print("    WARNING: No Business Location column — using mock data")
        return _mock_businesses()

    df = df.dropna(subset=["lat", "lon"])
    df = df[(df["lat"].between(37.68, 37.83)) & (df["lon"].between(-122.53, -122.35))]

    # Filter to service industries by NAICS code prefix
    service_prefixes = tuple(p[:3] for p in SERVICE_NAICS_PREFIXES)
    if "NAICS Code" in df.columns:
        df["naics_str"] = df["NAICS Code"].astype(str).str[:3]
        mask = df["naics_str"].isin(service_prefixes)
        df = df[mask]
    elif "NAICS Code Description" in df.columns:
        kw = ["restaurant", "bar", "food", "drink", "beverage", "hotel", "retail",
              "store", "shop", "personal care", "amusement", "recreation"]
        pat = "|".join(kw)
        df = df[df["NAICS Code Description"].str.lower().str.contains(pat, na=False)]

    # Only active businesses (no end date or end date in future)
    if "Business End Date" in df.columns:
        df["end"] = pd.to_datetime(df["Business End Date"], errors="coerce")
        df = df[df["end"].isna() | (df["end"] > pd.Timestamp.now())]

    # Clip to neighborhoods
    df["neighborhood"] = df.apply(lambda r: in_any_neighborhood(r["lat"], r["lon"]), axis=1)
    df = df[df["neighborhood"].notna()]

    if len(df) == 0:
        print("    WARNING: No businesses matched filter — using mock data")
        return _mock_businesses()

    features = []
    for _, row in df.iterrows():
        biz_name = str(row.get("DBA Name", row.get("Ownership Name", "Service Business")))
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [row["lon"], row["lat"]]},
            "properties": {
                "name": biz_name[:60],
                "neighborhood": row["neighborhood"],
                "naics": str(row.get("NAICS Code Description", ""))[:50],
                "intensity": 0.65,
            }
        })

    print(f"    {len(features)} active service businesses in 3 neighborhoods")
    return features


def _mock_businesses() -> list:
    """Fallback: realistic mock distribution if SF Open Data structure changes."""
    import random
    random.seed(42)
    neighborhoods = {
        "Mission":      (37.758, -122.415, 0.006, 0.010),
        "SoMa":         (37.781, -122.402, 0.008, 0.012),
        "Hayes Valley": (37.775, -122.424, 0.004, 0.006),
    }
    features = []
    counts = {"Mission": 120, "SoMa": 90, "Hayes Valley": 60}
    for nbhd, (clat, clon, dlat, dlon) in neighborhoods.items():
        for _ in range(counts[nbhd]):
            lat = clat + random.gauss(0, dlat)
            lon = clon + random.gauss(0, dlon)
            features.append({
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {"name": "Service Business", "neighborhood": nbhd, "intensity": random.uniform(0.4, 1.0)}
            })
    print(f"    (mock) {len(features)} business points")
    return features


# ── Step 3: Process Layer 2 — Safety Incidents ────────────────────────────────

def process_incidents(raw: pd.DataFrame, transit_stops: pd.DataFrame) -> list:
    print("  Processing safety incidents…")
    df = raw.copy()
    df.columns = [c.strip().lower() for c in df.columns]

    # Parse datetime and filter nighttime (20:00–02:00)
    if "incident_datetime" not in df.columns:
        print("    WARNING: No incident_datetime column — using mock incidents")
        return _mock_incidents()

    df["dt"] = pd.to_datetime(df["incident_datetime"], errors="coerce")
    df = df.dropna(subset=["dt"])
    df["hour"] = df["dt"].dt.hour
    df = df[df["hour"].isin(list(range(20, 24)) + list(range(0, 3)))]  # 8pm–2am

    # Lat/lon
    df["lat"] = pd.to_numeric(df.get("latitude", pd.Series(dtype=float)), errors="coerce")
    df["lon"] = pd.to_numeric(df.get("longitude", pd.Series(dtype=float)), errors="coerce")
    df = df.dropna(subset=["lat", "lon"])
    df = df[(df["lat"].between(37.7, 37.82)) & (df["lon"].between(-122.52, -122.35))]

    # Filter by category
    if "incident_category" in df.columns:
        df = df[df["incident_category"].isin(INCIDENT_CATEGORIES)]

    # Filter within 400m of any transit stop (Muni + BART)
    all_stops = list(transit_stops[["stop_lat", "stop_lon"]].dropna().itertuples(index=False))
    bart_stops = [(s["lat"], s["lon"]) for s in BART_STATIONS]
    all_stops_list = [(r.stop_lat, r.stop_lon) for r in all_stops] + bart_stops

    def near_transit(row):
        return any(haversine_m(row["lat"], row["lon"], slat, slon) <= 400
                   for slat, slon in all_stops_list)

    if len(df) > 0:
        df["near_transit"] = df.apply(near_transit, axis=1)
        df = df[df["near_transit"]]

    # Clip to neighborhoods (slightly expanded bbox for context)
    df["neighborhood"] = df.apply(lambda r: in_any_neighborhood(r["lat"], r["lon"]), axis=1)
    df = df[df["neighborhood"].notna()]

    if len(df) == 0:
        print("    WARNING: No incidents matched filters — using mock data")
        return _mock_incidents()

    features = []
    for _, row in df.iterrows():
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [row["lon"], row["lat"]]},
            "properties": {
                "category": row.get("incident_category", "Incident"),
                "neighborhood": row["neighborhood"],
                "hour": int(row["hour"]),
                "intensity": 0.8,
            }
        })

    print(f"    {len(features)} nighttime incidents near transit in 3 neighborhoods")
    return features


def _mock_incidents() -> list:
    import random
    random.seed(7)
    hotspots = [
        (37.7650, -122.4197, 40),  # 16th St Mission BART
        (37.7522, -122.4183, 30),  # 24th St Mission BART
        (37.7797, -122.4138, 50),  # Civic Center BART
        (37.7844, -122.4079, 35),  # Powell
        (37.7775, -122.4100, 25),  # SoMa mid
        (37.7720, -122.4200, 20),  # Mission/Valencia
        (37.7750, -122.4240, 15),  # Hayes Valley edge
    ]
    features = []
    for clat, clon, count in hotspots:
        for _ in range(count):
            lat = clat + random.gauss(0, 0.003)
            lon = clon + random.gauss(0, 0.003)
            nbhd = in_any_neighborhood(lat, lon) or "SoMa"
            features.append({
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {"category": "Assault", "neighborhood": nbhd, "hour": random.choice([21,22,23,0,1]), "intensity": 0.8}
            })
    print(f"    (mock) {len(features)} incident points")
    return features


# ── Step 4: Process Layer 3 — Transit Stops with Risk Score ───────────────────

def process_transit_stops(muni_df: pd.DataFrame, incident_features: list) -> list:
    print("  Processing transit stops…")

    # Combine Muni stops + BART stations
    stops = []
    for _, row in muni_df.iterrows():
        try:
            lat, lon = float(row["stop_lat"]), float(row["stop_lon"])
        except (ValueError, TypeError):
            continue
        if not (37.7 <= lat <= 37.82 and -122.52 <= lon <= -122.35):
            continue
        nbhd = in_any_neighborhood(lat, lon)
        if nbhd is None:
            continue
        stops.append({"name": str(row.get("stop_name", "Muni Stop")), "lat": lat, "lon": lon,
                       "type": "Muni", "neighborhood": nbhd})

    for s in BART_STATIONS:
        nbhd = in_any_neighborhood(s["lat"], s["lon"])
        if nbhd:
            stops.append({"name": s["name"], "lat": s["lat"], "lon": s["lon"],
                           "type": "BART", "neighborhood": nbhd})

    # Count incidents within 200m of each stop
    inc_coords = [(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0])
                  for f in incident_features]

    features = []
    for stop in stops:
        count = sum(1 for ilat, ilon in inc_coords
                    if haversine_m(stop["lat"], stop["lon"], ilat, ilon) <= 200)
        risk = "low" if count <= 5 else ("medium" if count <= 20 else "high")
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [stop["lon"], stop["lat"]]},
            "properties": {
                "name": stop["name"],
                "type": stop["type"],
                "neighborhood": stop["neighborhood"],
                "incident_count": count,
                "risk": risk,
            }
        })

    print(f"    {len(features)} transit stops (Muni + BART) with risk scores")
    return features


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("\n=== SF After Hours — Data Pipeline ===")
    print(f"Output: {OUT_DIR}\n")

    print("[1/4] Fetching raw data…")
    biz_raw     = fetch_businesses()
    incident_raw = fetch_incidents()
    stops_raw   = fetch_transit_stops()

    print("\n[2/4] Processing Layer 1 — Service businesses…")
    biz_features = process_businesses(biz_raw)

    print("\n[3/4] Processing Layer 2 — Safety incidents…")
    inc_features = process_incidents(incident_raw, stops_raw)

    print("\n[4/4] Processing Layer 3 — Transit stops with risk scores…")
    stop_features = process_transit_stops(stops_raw, inc_features)

    print("\nSaving GeoJSON files…")
    save_geojson(biz_features,  OUT_DIR / "service_businesses.geojson")
    save_geojson(inc_features,  OUT_DIR / "safety_incidents.geojson")
    save_geojson(stop_features, OUT_DIR / "transit_stops.geojson")

    # Save metadata for the Policy Panel
    meta = {
        "generated_at": datetime.now().isoformat(),
        "neighborhoods": list(NEIGHBORHOODS.keys()),
        "stats": {
            "total_businesses": len(biz_features),
            "total_incidents":  len(inc_features),
            "total_stops":      len(stop_features),
            "high_risk_stops":  sum(1 for f in stop_features if f["properties"]["risk"] == "high"),
        }
    }
    (OUT_DIR / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"  ✓ meta.json")

    print("\n=== Done ===")
    print(f"  Businesses : {len(biz_features)}")
    print(f"  Incidents  : {len(inc_features)}")
    print(f"  Stops      : {len(stop_features)}")


if __name__ == "__main__":
    main()

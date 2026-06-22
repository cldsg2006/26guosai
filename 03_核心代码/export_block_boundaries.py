#!/usr/bin/env python3
"""
Convert block_data_for_cesium.json geometry_wkt from EPSG:3857 → EPSG:4326 (WGS-84).
Outputs compact block_boundaries_wgs84.json for Cesium polygon rendering.
"""
import json
import os
import math
import re

try:
    from pyproj import Transformer
    transformer = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
    print("  [OK] pyproj Transformer EPSG:3857 -> EPSG:4326")
except ImportError:
    print("[WARN] pyproj not available, using manual Web Mercator conversion")
    def transformer(x, y):
        lon = x / 111319.49079327358
        lat_rad = math.atan(math.exp(y / 6378137.0)) * 2 - math.pi / 2
        lat = math.degrees(lat_rad)
        return lon, lat

BASE = os.path.dirname(os.path.abspath(__file__))
INPUT = os.path.join(BASE, "block_data_for_cesium.json")
OUTPUT = os.path.join(BASE, "block_boundaries_wgs84.json")


def parse_wkt_first_ring(wkt_str):
    """
    Extract the first coordinate ring from a WKT POLYGON or MULTIPOLYGON string.
    Returns list of (x, y) float tuples, or empty list on failure.

    Handles:
      POLYGON ((x1 y1, x2 y2, ...))
      POLYGON ((outer), (hole1), ...)
      MULTIPOLYGON (((ring1)), ((ring2)), ...)
    """
    wkt_str = wkt_str.strip()
    if not wkt_str:
        return []

    # Determine type
    upper = wkt_str.upper()
    is_multi = upper.startswith("MULTIPOLYGON")

    # Extract everything inside the outermost parentheses after the type keyword
    if is_multi:
        # Remove "MULTIPOLYGON" prefix
        inner = wkt_str[len("MULTIPOLYGON"):].strip()
    else:
        # Remove "POLYGON" prefix
        inner = wkt_str[len("POLYGON"):].strip()

    # Now inner looks like "((coord_pairs))" or "(((ring1)), ((ring2)))" for multi
    # Find the first "((...))" by tracking parenthesis depth
    depth = 0
    start = -1
    for i, ch in enumerate(inner):
        if ch == '(':
            if depth == 0:
                start = i
            depth += 1
        elif ch == ')':
            depth -= 1
            if depth == 0 and start >= 0:
                # Found first balanced "(...)"
                ring_text = inner[start + 1:i]
                # Parse coordinate pairs
                coords = []
                for pair in ring_text.split(","):
                    parts = pair.strip().split()
                    if len(parts) >= 2:
                        try:
                            coords.append((float(parts[0]), float(parts[1])))
                        except ValueError:
                            continue
                return coords
            if depth < 0:
                break
    return []


def compute_center(coords):
    """Average of all coordinates (simple centroid)."""
    if not coords:
        return 0, 0
    sx = sum(p[0] for p in coords)
    sy = sum(p[1] for p in coords)
    n = len(coords)
    return sx / n, sy / n


with open(INPUT, "r", encoding="utf-8") as f:
    data = json.load(f)

blocks_in = data.get("block_data", [])
print(f"  Total blocks: {len(blocks_in)}")

boundaries = []
failed = 0
no_geom = 0
empty_ring = 0

for blk in blocks_in:
    uid = blk.get("UID")
    wkt = blk.get("geometry_wkt", "")

    if not wkt:
        no_geom += 1
        continue

    coords_3857 = parse_wkt_first_ring(wkt)
    if not coords_3857:
        empty_ring += 1
        continue

    # Convert to WGS84
    coords_wgs84 = []
    sum_lon, sum_lat = 0.0, 0.0
    try:
        for x, y in coords_3857:
            lon, lat = transformer.transform(x, y)
            coords_wgs84.append([round(lon, 6), round(lat, 6)])
            sum_lon += lon
            sum_lat += lat
    except Exception:
        failed += 1
        continue

    # Subsample polygon vertices: cap at MAX_VERTICES, keep first/last (closure point)
    MAX_VERTICES = 25
    if len(coords_wgs84) > MAX_VERTICES:
        step = max(1, (len(coords_wgs84) - 1) // (MAX_VERTICES - 1))
        subsampled = coords_wgs84[::step]
        # Ensure last point is included (closes the ring)
        if subsampled[-1] != coords_wgs84[-1]:
            subsampled.append(coords_wgs84[-1])
        else:
            subsampled[-1] = coords_wgs84[-1]  # keep exact closure
        coords_wgs84 = subsampled[:MAX_VERTICES]

    cx = sum_lon / len(coords_wgs84)
    cy = sum_lat / len(coords_wgs84)

    boundaries.append({
        "uid": uid,
        "coords": coords_wgs84,
        "center": [round(cx, 6), round(cy, 6)]
    })

output = {
    "crs": "EPSG:4326",
    "total_blocks": len(boundaries),
    "boundaries": boundaries
}

with open(OUTPUT, "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

size_mb = os.path.getsize(OUTPUT) / (1024 * 1024)
print(f"  [OK] {len(boundaries)} boundaries -> {OUTPUT}")
print(f"  Size: {size_mb:.1f} MB")
if no_geom:
    print(f"  [INFO] {no_geom} blocks had no geometry_wkt")
if empty_ring:
    print(f"  [INFO] {empty_ring} blocks had empty ring after parse")
if failed:
    print(f"  [WARN] {failed} blocks failed coordinate conversion")

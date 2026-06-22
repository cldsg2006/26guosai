# -*- coding: utf-8 -*-
"""
Extract wind vectors (U/V) from ERA5 NC files for Shenyang region.
Outputs wind_field_grid.json: time-series grid points with lat/lon/speed/direction.

Usage:
    cd D:\Survey02\CMGNN\CMGNN
    conda activate cmgnn
    pip install netCDF4 xarray numpy
    python extract_wind_field.py

Output: wind_field_grid.json (placed next to this script)
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent
WIND_NC_DIR = BASE_DIR / "wind_data"
OUTPUT_PATH = BASE_DIR / "wind_field_grid.json"

# Shenyang bounding box (WGS-84)
LON_MIN, LON_MAX = 123.38, 123.48
LAT_MIN, LAT_MAX = 41.75, 41.85
GRID_SPACING = 0.005  # ~500m spacing

try:
    import xarray as xr
except ImportError:
    print("[ERROR] xarray not installed. Run: pip install xarray netCDF4")
    sys.exit(1)


def extract_wind_from_nc(nc_path):
    """Extract U10/V10 wind components from a single ERA5 NC file."""
    ds = xr.open_dataset(nc_path, engine="netcdf4")

    # Detect variable names (ERA5 uses different naming conventions)
    u_name = None
    v_name = None
    for var in ds.data_vars:
        vlow = var.lower()
        if "u10" in vlow or (("u" in vlow or "eastward" in vlow) and "wind" in vlow):
            u_name = var
        if "v10" in vlow or (("v" in vlow or "northward" in vlow) and "wind" in vlow):
            v_name = var

    # Fallback: try common names
    if u_name is None:
        for candidate in ["u10", "u", "U10", "U", "eastward_wind"]:
            if candidate in ds:
                u_name = candidate
                break
    if v_name is None:
        for candidate in ["v10", "v", "V10", "V", "northward_wind"]:
            if candidate in ds:
                v_name = candidate
                break

    if u_name is None or v_name is None:
        print(f"  [WARN] Cannot find U/V wind variables in {nc_path.name}")
        print(f"  Available vars: {list(ds.data_vars.keys())}")
        ds.close()
        return None

    # Find lat/lon coordinates
    lat_name = None
    lon_name = None
    for coord in ds.coords:
        cl = coord.lower()
        if "lat" in cl:
            lat_name = coord
        if "lon" in cl:
            lon_name = coord

    if lat_name is None or lon_name is None:
        print(f"  [WARN] Cannot find lat/lon coords in {nc_path.name}")
        ds.close()
        return None

    # Subset to Shenyang region
    lat_vals = ds[lat_name].values
    lon_vals = ds[lon_name].values

    lat_mask = (lat_vals >= LAT_MIN) & (lat_vals <= LAT_MAX)
    lon_mask = (lon_vals >= LON_MIN) & (lon_vals <= LON_MAX)

    lat_subset = lat_vals[lat_mask]
    lon_subset = lon_vals[lon_mask]

    if len(lat_subset) == 0 or len(lon_subset) == 0:
        print(f"  [WARN] Shenyang region not covered by {nc_path.name}")
        ds.close()
        return None

    # Extract U/V for the region
    # Handle 3D (time, lat, lon) or 2D (lat, lon)
    u_data = ds[u_name].values
    v_data = ds[v_name].values

    # Find time dimension
    time_dim = None
    for d in ds[u_name].dims:
        if "time" in d.lower() or "valid_time" in d.lower():
            time_dim = d
            break

    if time_dim:
        time_vals = ds[time_dim].values
        if hasattr(time_vals[0], "strftime"):
            time_strs = [t.strftime("%Y-%m-%dT%H:%M:%S") for t in time_vals]
        else:
            time_strs = [str(t) for t in time_vals]
    else:
        time_vals = [0]
        time_strs = ["unknown"]

    # Get axis order
    dims = ds[u_name].dims
    lat_axis = None
    lon_axis = None
    for i, d in enumerate(dims):
        if d == lat_name:
            lat_axis = i
        if d == lon_name:
            lon_axis = i

    results_by_time = []
    for t_idx in range(len(time_vals)):
        # Slice the data for this time step + region
        if lat_axis is not None and lon_axis is not None:
            slices = [slice(None)] * u_data.ndim
            if time_dim:
                time_axis = list(dims).index(time_dim)
                slices[time_axis] = t_idx
            slices[lat_axis] = np.where(lat_mask)[0]
            slices[lon_axis] = np.where(lon_mask)[0]

            u_region = u_data[tuple(slices)]
            v_region = v_data[tuple(slices)]
        else:
            # Simple 2D fallback
            u_region = u_data[np.ix_(lat_mask, lon_mask)]
            v_region = v_data[np.ix_(lat_mask, lon_mask)]

        # Ensure 2D
        u_region = np.squeeze(u_region)
        v_region = np.squeeze(v_region)

        points = []
        for i, lat in enumerate(lat_subset):
            for j, lon in enumerate(lon_subset):
                try:
                    u = float(u_region[i, j]) if u_region.ndim == 2 else float(u_region[j])
                    v = float(v_region[i, j]) if v_region.ndim == 2 else float(v_region[j])
                except (IndexError, TypeError):
                    continue

                if np.isnan(u) or np.isnan(v):
                    continue

                speed = np.sqrt(u**2 + v**2)
                # Direction: meteorological convention (0=N, 90=E)
                # atan2(u, v) gives direction FROM which wind blows
                # Convert to direction TOWARD which wind blows for arrow display
                direction = np.degrees(np.arctan2(u, v))
                if direction < 0:
                    direction += 360

                points.append({
                    "lon": round(float(lon), 5),
                    "lat": round(float(lat), 5),
                    "speed": round(speed, 3),
                    "direction": round(direction, 1)
                })

        results_by_time.append({
            "time": time_strs[t_idx],
            "points": points
        })

    ds.close()
    return results_by_time


def generate_uniform_grid():
    """Generate uniform grid points over Shenyang as fallback."""
    points = []
    lat = LAT_MIN
    while lat <= LAT_MAX:
        lon = LON_MIN
        while lon <= LON_MAX:
            # Simulated wind: prevailing NW wind in winter, SW in summer
            # Use a sinusoidal pattern for realism
            import math
            # Base wind pattern
            base_dir = 315  # NW prevailing
            # Add spatial variation
            dir_offset = 30 * math.sin(lon * 50) * math.cos(lat * 30)
            # Speed gradient: stronger in north
            base_speed = 2.0 + 4.0 * (lat - LAT_MIN) / (LAT_MAX - LAT_MIN)
            speed_noise = 1.5 * math.sin(lon * 80 + lat * 40)

            points.append({
                "lon": round(lon, 5),
                "lat": round(lat, 5),
                "speed": round(max(0, base_speed + speed_noise), 2),
                "direction": round((base_dir + dir_offset) % 360, 1)
            })
            lon += GRID_SPACING
        lat += GRID_SPACING

    # Max 200 points: subsample evenly
    if len(points) > 200:
        step = len(points) // 200
        points = points[::step][:200]

    return points


def main():
    print("=" * 50)
    print("  ERA5 Wind Field Extractor - Shenyang")
    print("=" * 50)

    nc_files = sorted(WIND_NC_DIR.glob("*.nc"))
    print(f"\nFound {len(nc_files)} NC file(s) in {WIND_NC_DIR}")

    all_time_steps = []

    if nc_files:
        for nc_path in nc_files:
            print(f"\nProcessing: {nc_path.name} ...")
            result = extract_wind_from_nc(nc_path)
            if result:
                all_time_steps.extend(result)
                print(f"  Extracted {sum(len(r['points']) for r in result)} points across {len(result)} time step(s)")
    else:
        print("\n[WARN] No NC files found. Generating simulated grid data.")

    if not all_time_steps:
        print("\nGenerating uniform grid fallback data...")
        points = generate_uniform_grid()
        all_time_steps = [{"time": "simulated", "points": points}]
        print(f"  Generated {len(points)} grid points")

    # Subsample each time step to max 200 points
    for ts in all_time_steps:
        pts = ts["points"]
        if len(pts) > 200:
            step = len(pts) // 200
            ts["points"] = pts[::step][:200]

    output = {
        "region": {
            "name": "Shenyang",
            "lon_min": LON_MIN, "lon_max": LON_MAX,
            "lat_min": LAT_MIN, "lat_max": LAT_MAX
        },
        "grid_spacing": GRID_SPACING,
        "max_points_per_frame": 200,
        "time_steps": all_time_steps
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\n[OK] Written {len(all_time_steps)} time steps to:")
    print(f"     {OUTPUT_PATH}")
    print(f"     Total points per step: {sum(len(t['points']) for t in all_time_steps) // max(1, len(all_time_steps))} avg")


if __name__ == "__main__":
    main()

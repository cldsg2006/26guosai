#!/usr/bin/env python3
"""
Post-process wind_field_grid.json: subsample each time step to max 200 points.
Also pretty-prints for readability and reduces file size drastically.
"""
import json, sys, os

INPUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wind_field_grid.json")
MAX_POINTS = 200

with open(INPUT, "r", encoding="utf-8") as f:
    data = json.load(f)

steps = data.get("time_steps", [])
new_steps = []

for i, step in enumerate(steps):
    pts = step.get("points", [])
    total = len(pts)
    if total <= MAX_POINTS:
        new_steps.append(step)
        print(f"  Step {i}: {total} points (no subsampling needed)")
        continue

    # Evenly subsample
    step_size = max(1, total // MAX_POINTS)
    subsampled = pts[::step_size][:MAX_POINTS]
    new_steps.append({"time": step.get("time", f"T{i:02d}"), "points": subsampled})
    print(f"  Step {i}: {total} -> {len(subsampled)} points")

# Also check U/V direction convention
# ERA5 data typically has "u10"/"v10" — check if extract_wind_field computed direction correctly
sample_pts = new_steps[0]["points"] if new_steps else []
if sample_pts:
    print(f"\n  Sample point: lon={sample_pts[0].get('lon')}, lat={sample_pts[0].get('lat')}, speed={sample_pts[0].get('speed')}, dir={sample_pts[0].get('direction')}")
    print(f"  Total time steps: {len(new_steps)}")

data["time_steps"] = new_steps
data["max_points_per_frame"] = MAX_POINTS

with open(INPUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

# Report new file size
size_mb = os.path.getsize(INPUT) / (1024*1024)
print(f"\n  Output: {INPUT}")
print(f"  Size: {size_mb:.1f} MB")
print(f"  Done.")

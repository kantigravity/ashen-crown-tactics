"""Doc 2 Step 2: Segment 3-view turnaround sheet and measure height/shoulder/baseline consistency."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from PIL import Image


def measure_turnaround(image_path: Path, out_json: Path) -> dict:
    img = Image.open(image_path).convert("RGB")
    w, h = img.size
    pixels = img.load()

    # Estimate background color from 4 corners
    corners = [pixels[5, 5], pixels[w - 6, 5], pixels[5, h - 6], pixels[w - 6, h - 6]]
    bg = tuple(sum(c[i] for c in corners) // 4 for i in range(3))

    def is_fg(px) -> bool:
        return sum(abs(px[i] - bg[i]) for i in range(3)) > 45

    third = w // 3
    views = [("front", 0, third), ("side", third, 2 * third), ("back", 2 * third, w)]
    metrics = {}

    for name, x0, x1 in views:
        min_x, max_x = x1, x0
        min_y, max_y = h, 0
        fg_count = 0
        for y in range(0, h, 2):
            for x in range(x0, x1, 2):
                if is_fg(pixels[x, y]):
                    fg_count += 1
                    if x < min_x:
                        min_x = x
                    if x > max_x:
                        max_x = x
                    if y < min_y:
                        min_y = y
                    if y > max_y:
                        max_y = y

        bbox_h = max(0, max_y - min_y)
        bbox_w = max(0, max_x - min_x)
        # Estimate shoulder width at ~25% down from head top
        shoulder_y = min_y + int(bbox_h * 0.25) if bbox_h > 0 else 0
        sh_min, sh_max = x1, x0
        if bbox_h > 0:
            for x in range(x0, x1):
                if is_fg(pixels[x, min(h - 1, shoulder_y)]):
                    sh_min = min(sh_min, x)
                    sh_max = max(sh_max, x)
        shoulder_w = max(0, sh_max - sh_min) if sh_max >= sh_min else 0
        metrics[name] = {
            "bbox": [min_x, min_y, max_x, max_y],
            "height_px": bbox_h,
            "width_px": bbox_w,
            "shoulder_width_px": shoulder_w,
            "foot_baseline_y": max_y,
            "fg_samples": fg_count,
        }

    heights = [m["height_px"] for m in metrics.values() if m["height_px"] > 0]
    baselines = [m["foot_baseline_y"] for m in metrics.values() if m["height_px"] > 0]
    max_h_diff_pct = (
        round((max(heights) - min(heights)) / max(1, max(heights)) * 100.0, 2) if len(heights) == 3 else 100.0
    )
    baseline_drift_px = (max(baselines) - min(baselines)) if len(baselines) == 3 else h
    consistent = len(heights) == 3 and max_h_diff_pct <= 8.0 and baseline_drift_px <= int(h * 0.05)

    report = {
        "image": str(image_path),
        "dimensions_px": [w, h],
        "background_rgb": list(bg),
        "views": metrics,
        "height_variance_pct": max_h_diff_pct,
        "baseline_drift_px": baseline_drift_px,
        "passed": consistent,
        "recommendation": "ACCEPT_FOR_3D" if consistent else "REGENERATE_CANDIDATE",
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    img_p = Path(sys.argv[1])
    out_p = Path(sys.argv[2])
    rep = measure_turnaround(img_p, out_p)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    sys.exit(0 if rep["passed"] else 1)

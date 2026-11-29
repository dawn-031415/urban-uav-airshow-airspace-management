"""B2-08 可复现基准：大量多边形 GeoJSON MultiPolygon 的预审耗时与判定摘要。

纯函数基准，不依赖 Django / GDAL；从仓库根目录或任意目录运行均可：

    python3 output/四人开发/b2_08_benchmark.py --runs 20 --label before

可选 --output 指定 JSON 结果文件；不传则只打印到 stdout。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from compliance import geometry as geo  # noqa: E402
from compliance import rules  # noqa: E402

SEED = 20261129
SIZES = (100, 500, 1000)
COLS = 20
STEP = 0.004
SIDE = 0.0008


def make_multipolygon(n: int) -> dict:
    rng = random.Random(SEED)
    polygons = []
    for i in range(n):
        col, row = i % COLS, i // COLS
        # 抖动保持可复现，同时避免所有部件完全重合
        cx = 120.10 + col * STEP + rng.uniform(-0.0003, 0.0003)
        cy = 30.18 + row * STEP + rng.uniform(-0.0003, 0.0003)
        half = SIDE / 2
        ring = [
            [cx - half, cy - half], [cx + half, cy - half],
            [cx + half, cy + half], [cx - half, cy + half],
            [cx - half, cy - half],
        ]
        polygons.append([ring])
    return {"type": "MultiPolygon", "coordinates": polygons}


def make_payload(n: int) -> dict:
    return {
        "activityName": "多边形性能基准表演",
        "organizer": "演示文化传媒有限公司",
        "activityType": "performance",
        "geom": make_multipolygon(n),
        "centerLng": 120.15, "centerLat": 30.25,
        "takeoffLng": 120.15, "takeoffLat": 30.25,
        "altLower": 50, "altUpper": 95,
        "startTime": "2026-12-20T12:00:00Z",
        "endTime": "2026-12-20T13:00:00Z",
        "formationCount": 320, "expectedAudience": 6500,
        "isNight": True,
        "maxTakeoffWeightKg": 15, "maxSpeedMs": 15,
        "materials": ["M01", "M02", "M03", "M04", "M05", "M07", "M09"],
    }


ZONE = {
    "id": 1,
    "zone_code": "BENCH-ZONE",
    "name": "基准适飞空域",
    "zone_type": "SUITABLE",
    "strictness": geo.STRICTNESS["SUITABLE"],
    "geometry": geo.rectangle(120.15, 30.25, 0.4, 0.4),
    "alt_lower": 0, "alt_upper": 120, "capacity": 6,
    "effective_from": None, "effective_to": None,
}
CONTEXT = {"zones": [ZONE], "now": "2026-12-01T00:00:00Z"}


def digest(result: dict) -> str:
    """只取稳定字段，避免 checkedAt / 耗时等动态值干扰逐条一致性对比。"""
    summary = {
        "overallLevel": result["overallLevel"],
        "hasBlock": result["hasBlock"],
        "hasWarn": result["hasWarn"],
        "risk": {"score": result["risk"]["score"],
                 "level": result["risk"]["level"]},
        "areaM2": round(result["computed"]["areaM2"], 3),
        "findings": [[f["ruleId"], f["level"]] for f in result["findings"]],
        "zoneCodes": [z.get("zone_code") for z in
                      [r.get("zone") for r in [result.get("computed", {})]]
                      if z],
    }
    payload = json.dumps(summary, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--label", default="run")
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    report = {
        "label": args.label,
        "seed": SEED,
        "runs": args.runs,
        "python": sys.version.split()[0],
        "method": "nearest-rank P95 over wall-clock precheck() seconds",
        "cases": [],
    }
    for n in SIZES:
        payload = make_payload(n)
        elapsed, digests = [], set()
        for _ in range(args.runs):
            started = time.perf_counter()
            result = rules.precheck(payload, CONTEXT)
            elapsed.append(time.perf_counter() - started)
            digests.add(digest(result))
        case = {
            "polygons": n,
            "p95_seconds": round(p95(elapsed), 6),
            "median_seconds": round(statistics.median(elapsed), 6),
            "min_seconds": round(min(elapsed), 6),
            "max_seconds": round(max(elapsed), 6),
            "result_digests": sorted(digests),
        }
        report["cases"].append(case)
        print(f"[{args.label}] n={n} p95={case['p95_seconds']:.6f}s "
              f"median={case['median_seconds']:.6f}s digest={case['result_digests']}",
              flush=True)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()

"""Parser, bicubic interpolator, and flatness/tilt analytics for 3D printer bed mesh data."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any


FLOAT_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
SECTION_RE = re.compile(r"^\[\s*bed_mesh(?:\s+([^\]]+))?\s*\]$", re.IGNORECASE)
ANY_SECTION_RE = re.compile(r"^\[[^\]]+\]$")
KV_RE = re.compile(r"^([a-zA-Z0-9_]+)\s*[:=]\s*(.*)$")


def _fit_plane_and_metrics(
    points: list[list[float]], xs: list[float], ys: list[float]
) -> dict[str, Any]:
    """Fit z = a*x + b*y + c via least squares and compute tilt & warpage metrics."""
    rows = len(points)
    cols = len(points[0]) if rows else 0
    n = rows * cols
    if n == 0:
        return {
            "mean_z": 0.0,
            "rms": 0.0,
            "tilt_x": 0.0,
            "tilt_y": 0.0,
            "plane_rms": 0.0,
            "min_pos": {"x": 0.0, "y": 0.0, "z": 0.0},
            "max_pos": {"x": 0.0, "y": 0.0, "z": 0.0},
        }

    sum_x = sum_y = sum_z = 0.0
    min_z = float("inf")
    max_z = float("-inf")
    min_pos = {"x": xs[0], "y": ys[0], "z": points[0][0]}
    max_pos = {"x": xs[0], "y": ys[0], "z": points[0][0]}

    for r in range(rows):
        y = ys[r]
        for c in range(cols):
            x = xs[c]
            z = points[r][c]
            sum_x += x
            sum_y += y
            sum_z += z
            if z < min_z:
                min_z = z
                min_pos = {"x": x, "y": y, "z": z}
            if z > max_z:
                max_z = z
                max_pos = {"x": x, "y": y, "z": z}

    mx = sum_x / n
    my = sum_y / n
    mz = sum_z / n

    sxx = syy = sxy = sxz = syz = szz = 0.0
    for r in range(rows):
        dy = ys[r] - my
        for c in range(cols):
            dx = xs[c] - mx
            dz = points[r][c] - mz
            sxx += dx * dx
            syy += dy * dy
            sxy += dx * dy
            sxz += dx * dz
            syz += dy * dz
            szz += dz * dz

    rms = math.sqrt(szz / n)

    # Solve 2x2 normal equations for plane slopes (a, b)
    det = sxx * syy - sxy * sxy
    if abs(det) > 1e-12:
        a = (syy * sxz - sxy * syz) / det
        b = (sxx * syz - sxy * sxz) / det
    else:
        a = 0.0
        b = 0.0

    # Residual RMS after removing linear tilt (measures pure bed warpage/bowing)
    res_sq = 0.0
    for r in range(rows):
        dy = ys[r] - my
        for c in range(cols):
            dx = xs[c] - mx
            pred = mz + a * dx + b * dy
            err = points[r][c] - pred
            res_sq += err * err
    plane_rms = math.sqrt(res_sq / n)

    span_x = (xs[-1] - xs[0]) if cols > 1 else 0.0
    span_y = (ys[-1] - ys[0]) if rows > 1 else 0.0

    return {
        "mean_z": mz,
        "rms": rms,
        "tilt_x": a * span_x,  # total height rise from left (min_x) to right (max_x)
        "tilt_y": b * span_y,  # total height rise from front (min_y) to back (max_y)
        "plane_rms": plane_rms,
        "min_pos": min_pos,
        "max_pos": max_pos,
    }


def _rate_flatness(delta: float) -> str:
    if delta <= 0.15:
        return "excellent"
    if delta <= 0.30:
        return "good"
    if delta <= 0.50:
        return "fair"
    return "poor"


@dataclass
class BedMeshProfile:
    name: str
    points: list[list[float]]  # shape [y_count][x_count], row 0 = min_y, col 0 = min_x
    min_x: float = -105.0
    max_x: float = 105.0
    min_y: float = -105.0
    max_y: float = 105.0
    algo: str = ""
    version: str = ""
    meta: dict[str, str] = field(default_factory=dict)

    @property
    def y_count(self) -> int:
        return len(self.points)

    @property
    def x_count(self) -> int:
        return len(self.points[0]) if self.points else 0

    @property
    def min_z(self) -> float:
        return min(v for row in self.points for v in row)

    @property
    def max_z(self) -> float:
        return max(v for row in self.points for v in row)

    @property
    def delta(self) -> float:
        return self.max_z - self.min_z

    @property
    def mean_z(self) -> float:
        vals = [v for row in self.points for v in row]
        return sum(vals) / len(vals) if vals else 0.0

    def to_dict(self) -> dict[str, Any]:
        xs = linspace(self.min_x, self.max_x, self.x_count)
        ys = linspace(self.min_y, self.max_y, self.y_count)
        metrics = _fit_plane_and_metrics(self.points, xs, ys)

        interp_points, interp_xs, interp_ys = interpolate_mesh(
            self.points, self.min_x, self.max_x, self.min_y, self.max_y
        )

        # Corner values (row 0 = front/min_y, row -1 = back/max_y)
        fl = self.points[0][0]
        fr = self.points[0][-1]
        bl = self.points[-1][0]
        br = self.points[-1][-1]
        center_r = self.y_count // 2
        center_c = self.x_count // 2
        center_z = self.points[center_r][center_c]

        return {
            "name": self.name,
            "x_count": self.x_count,
            "y_count": self.y_count,
            "min_x": self.min_x,
            "max_x": self.max_x,
            "min_y": self.min_y,
            "max_y": self.max_y,
            "min_z": self.min_z,
            "max_z": self.max_z,
            "delta": self.delta,
            "mean_z": metrics["mean_z"],
            "rms": metrics["rms"],
            "tilt_x": metrics["tilt_x"],
            "tilt_y": metrics["tilt_y"],
            "plane_rms": metrics["plane_rms"],
            "rating": _rate_flatness(self.delta),
            "min_pos": metrics["min_pos"],
            "max_pos": metrics["max_pos"],
            "corners": {
                "front_left": fl,
                "front_right": fr,
                "back_left": bl,
                "back_right": br,
                "center": center_z,
            },
            "algo": self.algo,
            "xs": xs,
            "ys": ys,
            "points": self.points,
            "interpolated": {
                "x_count": len(interp_xs),
                "y_count": len(interp_ys),
                "xs": interp_xs,
                "ys": interp_ys,
                "points": interp_points,
            },
        }


def compute_mesh_diff(
    current: dict[str, Any], baseline: dict[str, Any]
) -> dict[str, Any] | None:
    """Compute point-by-point difference (current - baseline) when grid shapes match."""
    if (
        current.get("x_count") != baseline.get("x_count")
        or current.get("y_count") != baseline.get("y_count")
    ):
        return None

    cur_pts = current["points"]
    base_pts = baseline["points"]
    diff_pts = [
        [cur_pts[r][c] - base_pts[r][c] for c in range(len(cur_pts[0]))]
        for r in range(len(cur_pts))
    ]
    flat = [v for row in diff_pts for v in row]
    min_d = min(flat)
    max_d = max(flat)
    max_abs = max(abs(min_d), abs(max_d))
    return {
        "x_count": current["x_count"],
        "y_count": current["y_count"],
        "xs": current["xs"],
        "ys": current["ys"],
        "points": diff_pts,
        "min_diff": min_d,
        "max_diff": max_d,
        "max_abs": max_abs,
        "delta_change": current["delta"] - baseline["delta"],
    }


def linspace(start: float, stop: float, num: int) -> list[float]:
    if num <= 1:
        return [float(start)]
    step = (stop - start) / (num - 1)
    return [start + step * i for i in range(num)]


def _catmull_rom_1d(p0: float, p1: float, p2: float, p3: float, t: float) -> float:
    """Standard Catmull-Rom cubic interpolation between p1 and p2 for t in [0, 1]."""
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def _sample_1d_cubic(arr: list[float], pos: float) -> float:
    n = len(arr)
    if n == 1:
        return arr[0]
    if pos <= 0:
        return arr[0]
    if pos >= n - 1:
        return arr[-1]
    i = int(math.floor(pos))
    if i >= n - 1:
        return arr[-1]
    t = pos - i
    p0 = arr[max(0, i - 1)]
    p1 = arr[i]
    p2 = arr[min(n - 1, i + 1)]
    p3 = arr[min(n - 1, i + 2)]
    return _catmull_rom_1d(p0, p1, p2, p3, t)


def interpolate_mesh(
    points: list[list[float]],
    min_x: float,
    max_x: float,
    min_y: float,
    max_y: float,
) -> tuple[list[list[float]], list[float], list[float]]:
    """Subdivide mesh using separable bicubic Catmull-Rom interpolation."""
    rows = len(points)
    cols = len(points[0]) if rows else 0
    if rows < 2 or cols < 2:
        return points, linspace(min_x, max_x, cols), linspace(min_y, max_y, rows)

    max_dim = max(rows, cols)
    if max_dim <= 6:
        sub = 4
    elif max_dim <= 10:
        sub = 2
    else:
        sub = 1

    if sub == 1:
        return (
            [list(r) for r in points],
            linspace(min_x, max_x, cols),
            linspace(min_y, max_y, rows),
        )

    out_rows = (rows - 1) * sub + 1
    out_cols = (cols - 1) * sub + 1

    x_interp: list[list[float]] = []
    for r in range(rows):
        row_vals = points[r]
        new_row = [_sample_1d_cubic(row_vals, c / sub) for c in range(out_cols)]
        x_interp.append(new_row)

    out_points: list[list[float]] = [[0.0] * out_cols for _ in range(out_rows)]
    for c in range(out_cols):
        col_vals = [x_interp[r][c] for r in range(rows)]
        for r in range(out_rows):
            out_points[r][c] = _sample_1d_cubic(col_vals, r / sub)

    return (
        out_points,
        linspace(min_x, max_x, out_cols),
        linspace(min_y, max_y, out_rows),
    )


def _strip_prefix(line: str) -> tuple[str, bool]:
    stripped = line.strip()
    if stripped.startswith("#*#"):
        return stripped[3:].strip(), True
    if stripped.startswith("//"):
        return stripped[2:].strip(), False
    return stripped, False


def _parse_numeric_row(text: str) -> list[float] | None:
    cleaned = text.strip()
    if not cleaned:
        return None
    for sep in ("#", ";"):
        if sep in cleaned:
            cleaned = cleaned.split(sep, 1)[0].strip()
    if not cleaned:
        return None

    tokens = [tok for tok in re.split(r"[\s,]+", cleaned) if tok]
    if len(tokens) < 2:
        return None

    values: list[float] = []
    for tok in tokens:
        if not FLOAT_RE.match(tok):
            return None
        val = float(tok)
        if not math.isfinite(val):
            return None
        values.append(val)
    return values


def _parse_pair(value: str) -> tuple[float, float] | None:
    parts = [p.strip() for p in value.split(",")]
    if len(parts) != 2:
        return None
    try:
        return float(parts[0]), float(parts[1])
    except ValueError:
        return None


def _extract_bed_mesh_defaults(lines: list[str]) -> dict[str, float]:
    defaults: dict[str, float] = {}
    in_bed_mesh = False
    for raw in lines:
        cleaned, had_save = _strip_prefix(raw)
        if had_save or not cleaned or cleaned.startswith("#") or cleaned.startswith(";"):
            continue
        if cleaned.startswith("["):
            in_bed_mesh = cleaned.lower() == "[bed_mesh]"
            continue
        if in_bed_mesh:
            m = KV_RE.match(cleaned)
            if not m:
                continue
            key, val = m.group(1).lower(), m.group(2).strip()
            if key == "mesh_min":
                pair = _parse_pair(val)
                if pair:
                    defaults["min_x"], defaults["min_y"] = pair
            elif key == "mesh_max":
                pair = _parse_pair(val)
                if pair:
                    defaults["max_x"], defaults["max_y"] = pair
    return defaults


def parse_bed_mesh_text(text: str) -> list[BedMeshProfile]:
    """Parse one or more bed_mesh profiles or raw numeric matrices."""
    if not text or not text.strip():
        raise ValueError("Пустой ввод")

    lines = text.splitlines()
    config_defaults = _extract_bed_mesh_defaults(lines)

    profiles: list[BedMeshProfile] = []
    current_name: str | None = None
    current_points: list[list[float]] = []
    current_meta: dict[str, str] = {}
    reading_points = False

    def flush_current() -> None:
        nonlocal current_name, current_points, current_meta, reading_points
        if current_name is not None and current_points:
            col_len = len(current_points[0])
            if col_len >= 2 and len(current_points) >= 2 and all(
                len(r) == col_len for r in current_points
            ):
                def _get_float(key: str, fallback: float) -> float:
                    if key in current_meta:
                        try:
                            return float(current_meta[key])
                        except ValueError:
                            pass
                    return config_defaults.get(key, fallback)

                profiles.append(
                    BedMeshProfile(
                        name=current_name,
                        points=current_points,
                        min_x=_get_float("min_x", -105.0),
                        max_x=_get_float("max_x", 105.0),
                        min_y=_get_float("min_y", -105.0),
                        max_y=_get_float("max_y", 105.0),
                        algo=current_meta.get("algo", ""),
                        version=current_meta.get("version", ""),
                        meta=dict(current_meta),
                    )
                )
        current_name = None
        current_points = []
        current_meta = {}
        reading_points = False

    for raw in lines:
        cleaned, _ = _strip_prefix(raw)
        if not cleaned:
            continue
        if cleaned.startswith("#") or cleaned.startswith(";"):
            continue

        sec_match = SECTION_RE.match(cleaned)
        if sec_match:
            flush_current()
            name = (sec_match.group(1) or "default").strip()
            current_name = name
            continue

        if ANY_SECTION_RE.match(cleaned):
            flush_current()
            continue

        if current_name is not None:
            kv = KV_RE.match(cleaned)
            if kv:
                key = kv.group(1).lower()
                val = kv.group(2).strip()
                if key == "points":
                    reading_points = True
                    if val:
                        row = _parse_numeric_row(val)
                        if row:
                            current_points.append(row)
                else:
                    reading_points = False
                    current_meta[key] = val
                continue

            if reading_points:
                row = _parse_numeric_row(cleaned)
                if row:
                    current_points.append(row)
                else:
                    reading_points = False

    flush_current()

    if profiles:
        return profiles

    # Fallback: bare numeric matrix (`#*#`, `//`, Prusa G81, or Marlin M420 V / G29 T)
    raw_rows: list[list[float]] = []
    for raw in lines:
        cleaned, _ = _strip_prefix(raw)
        if not cleaned or cleaned.startswith("#") or cleaned.startswith(";"):
            continue
        if cleaned.lower().startswith("recv:"):
            cleaned = cleaned[5:].strip()
        row = _parse_numeric_row(cleaned)
        if row:
            raw_rows.append(row)

    # Handle Marlin indexed grid (header row "0 1 2 ..." + rows "0 -0.05 +0.01 ...")
    if len(raw_rows) >= 3:
        first = raw_rows[0]
        rest = raw_rows[1:]
        is_header = all(abs(v - idx) < 1e-9 for idx, v in enumerate(first))
        if (
            is_header
            and all(len(r) == len(first) + 1 for r in rest)
            and all(abs(r[0] - idx) < 1e-9 for idx, r in enumerate(rest))
        ):
            raw_rows = [r[1:] for r in rest]

    if len(raw_rows) >= 2:
        col_len = len(raw_rows[0])
        if col_len >= 2 and all(len(r) == col_len for r in raw_rows):
            return [
                BedMeshProfile(
                    name="default",
                    points=raw_rows,
                    min_x=config_defaults.get("min_x", -105.0),
                    max_x=config_defaults.get("max_x", 105.0),
                    min_y=config_defaults.get("min_y", -105.0),
                    max_y=config_defaults.get("max_y", 105.0),
                )
            ]

    raise ValueError(
        "Неверный формат данных. Проверьте, что файл содержит секцию [bed_mesh ...] "
        "или корректную матрицу значений."
    )

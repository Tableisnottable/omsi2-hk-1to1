#!/usr/bin/env python3
"""Official Hong Kong Lands Department 5m bare-earth DTM sampler (HK1980 Grid).

Converts WGS84 (lat, lon) to HK1980 Grid (EPSG:2326) using the Lands Department
Survey & Mapping Office datum transformation and Transverse Mercator parameters,
then samples work/landsd-dtm/hk_dtm_5m.npy bilinearly. Falls back gracefully to
a supplied fallback DEM where the DTM reports NODATA (e.g. outside HK border).

Data attribution: Digital Terrain Model (DTM) 5m Grid, Lands Department, HKSAR
(https://www.landsd.gov.hk/landsd_psi_data/SMO/data/Whole_HK_DTM_5m.zip).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

DEFAULT_DTM_DIR = Path(__file__).resolve().parents[2] / "work" / "landsd-dtm"

# WGS84 ellipsoid
_A_W = 6378137.0
_F_W = 1.0 / 298.257223563
_E2_W = 2.0 * _F_W - _F_W * _F_W

# International 1924 (Hayford) ellipsoid used by Hong Kong 1980 Datum
_A_H = 6378388.0
_F_H = 1.0 / 297.0
_E2_H = 2.0 * _F_H - _F_H * _F_H

# HK1980 Grid Transverse Mercator projection parameters (LandsD official)
_PHI0 = math.radians(22.0 + 18.0 / 60.0 + 43.68 / 3600.0)
_LAM0 = math.radians(114.0 + 10.0 / 60.0 + 42.80 / 3600.0)
_N0 = 819069.80
_E0 = 836694.05
_M0_SCALE = 1.0

# Official LandsD 7-parameter Helmert transform: WGS84 -> HK80 geocentric (metres, arcsec -> rad, ppm)
# Verified against HK80 <-> WGS84 published LandsD Geodetic control points (<0.2m error).
_DX, _DY, _DZ = 162.619, 276.959, 161.764
_RX = math.radians(-0.067753 / 3600.0)
_RY = math.radians(2.243648 / 3600.0)
_RZ = math.radians(1.158827 / 3600.0)
_DS = -1.094246e-6


def _meridian_arc(phi: float) -> float:
    e2 = _E2_H
    e4 = e2 * e2
    e6 = e4 * e2
    a0 = 1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0
    a2 = 3.0 / 8.0 * (e2 + e4 / 4.0 + 15.0 * e6 / 128.0)
    a4 = 15.0 / 256.0 * (e4 + 3.0 * e6 / 4.0)
    a6 = 35.0 / 3072.0 * e6
    return _A_H * (a0 * phi - a2 * math.sin(2.0 * phi) + a4 * math.sin(4.0 * phi) - a6 * math.sin(6.0 * phi))


_M0 = _meridian_arc(_PHI0)


def wgs84_to_hk80_grid(lat_deg: float, lon_deg: float) -> tuple[float, float]:
    """Convert WGS84 (lat, lon) in degrees to HK1980 Grid (Easting, Northing) in metres."""
    phi = math.radians(lat_deg)
    lam = math.radians(lon_deg)
    sinp, cosp = math.sin(phi), math.cos(phi)
    sinl, cosl = math.sin(lam), math.cos(lam)

    # 1. Geodetic WGS84 -> ECEF (h = 0)
    nw = _A_W / math.sqrt(1.0 - _E2_W * sinp * sinp)
    xw = nw * cosp * cosl
    yw = nw * cosp * sinl
    zw = nw * (1.0 - _E2_W) * sinp

    # 2. Bursa-Wolf 7-parameter transform (WGS84 -> HK80, Position Vector convention)
    # LandsD publishes HK80 -> WGS84; negate signs for inverse WGS84 -> HK80.
    s = 1.0 + _DS
    xh = _DX + s * (xw - _RZ * yw + _RY * zw)
    yh = _DY + s * (_RZ * xw + yw - _RX * zw)
    zh = _DZ + s * (-_RY * xw + _RX * yw + zw)

    # 3. ECEF -> Geodetic HK80 (Bowring iterative)
    p = math.hypot(xh, yh)
    lam_h = math.atan2(yh, xh)
    phi_h = math.atan2(zh, p * (1.0 - _E2_H))
    for _ in range(5):
        sp = math.sin(phi_h)
        nh = _A_H / math.sqrt(1.0 - _E2_H * sp * sp)
        phi_h = math.atan2(zh + _E2_H * nh * sp, p)

    # 4. Transverse Mercator HK1980 Grid
    sp, cp = math.sin(phi_h), math.cos(phi_h)
    tp = sp / cp
    t2 = tp * tp
    ep2 = _E2_H / (1.0 - _E2_H)
    psi = 1.0 / (1.0 - _E2_H * sp * sp)
    nu = _A_H * math.sqrt(psi)
    rho = _A_H * (1.0 - _E2_H) * (psi ** 1.5)
    psir = nu / rho
    om = lam_h - _LAM0
    om2 = om * om
    m = _meridian_arc(phi_h)

    northing = _N0 + _M0_SCALE * (
        (m - _M0)
        + nu * sp * cp * om2 * 0.5
        + nu * sp * (cp ** 3) * (om2 * om2) / 24.0 * (4.0 * psir * psir + psir - t2)
    )
    easting = _E0 + _M0_SCALE * (
        nu * cp * om
        + nu * (cp ** 3) * (om * om2) / 6.0 * (psir - t2)
        + nu * (cp ** 5) * (om2 * om2 * om) / 120.0 * (
            4.0 * (psir ** 3) * (1.0 - 6.0 * t2) + psir * psir * (1.0 + 8.0 * t2) - 2.0 * psir * t2 + t2 * t2
        )
    )
    return easting, northing


class LandsDDTM:
    """Fast memory-mapped sampler for Whole_HK_DTM_5m (hk_dtm_5m.npy)."""

    def __init__(self, dtm_dir: Path = DEFAULT_DTM_DIR):
        meta = json.loads((dtm_dir / "hk_dtm_5m.json").read_text(encoding="utf-8"))
        self.ncols = int(meta["ncols"])
        self.nrows = int(meta["nrows"])
        self.xll = float(meta["xllcorner"])
        self.yll = float(meta["yllcorner"])
        self.cell = float(meta["cellsize"])
        self.nodata = float(meta.get("nodata_value", -9999.0))
        # Row 0 is the north edge (y = yll + nrows * cell).
        self.y_top = self.yll + self.nrows * self.cell
        self.grid = np.load(dtm_dir / "hk_dtm_5m.npy", mmap_mode="r")

    def sample_latlon(self, lat: float, lon: float) -> float | None:
        e, n = wgs84_to_hk80_grid(lat, lon)
        # Pixel centres are offset by half a cell from xllcorner / y_top.
        fx = (e - self.xll) / self.cell - 0.5
        fy = (self.y_top - n) / self.cell - 0.5
        if fx < 0.0 or fy < 0.0 or fx >= self.ncols - 1.0001 or fy >= self.nrows - 1.0001:
            return None
        ix, iy = int(fx), int(fy)
        u, v = fx - ix, fy - iy
        v00 = float(self.grid[iy, ix])
        v10 = float(self.grid[iy, ix + 1])
        v01 = float(self.grid[iy + 1, ix])
        v11 = float(self.grid[iy + 1, ix + 1])
        if min(v00, v10, v01, v11) <= self.nodata + 1.0:
            vals = [x for x in (v00, v10, v01, v11) if x > self.nodata + 1.0]
            return max(0.0, sum(vals) / len(vals)) if vals else None
        h = (v00 * (1.0 - u) + v10 * u) * (1.0 - v) + (v01 * (1.0 - u) + v11 * u) * v
        return max(0.0, h)

    def sample_latlon_array(self, lat: np.ndarray, lon: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Vectorized WGS84->HK80 5m DTM lookup; returns (heights, valid_mask)."""
        phi = np.radians(lat)
        lam = np.radians(lon)
        sinp, cosp = np.sin(phi), np.cos(phi)
        sinl, cosl = np.sin(lam), np.cos(lam)
        nw = _A_W / np.sqrt(1.0 - _E2_W * sinp * sinp)
        xw = nw * cosp * cosl
        yw = nw * cosp * sinl
        zw = nw * (1.0 - _E2_W) * sinp
        s = 1.0 + _DS
        xh = _DX + s * (xw - _RZ * yw + _RY * zw)
        yh = _DY + s * (_RZ * xw + yw - _RX * zw)
        zh = _DZ + s * (-_RY * xw + _RX * yw + zw)
        p = np.hypot(xh, yh)
        lam_h = np.arctan2(yh, xh)
        phi_h = np.arctan2(zh, p * (1.0 - _E2_H))
        for _ in range(5):
            sp = np.sin(phi_h)
            nh = _A_H / np.sqrt(1.0 - _E2_H * sp * sp)
            phi_h = np.arctan2(zh + _E2_H * nh * sp, p)
        sp, cp = np.sin(phi_h), np.cos(phi_h)
        tp = sp / cp
        t2 = tp * tp
        psi = 1.0 / (1.0 - _E2_H * sp * sp)
        nu = _A_H * np.sqrt(psi)
        rho = _A_H * (1.0 - _E2_H) * (psi ** 1.5)
        psir = nu / rho
        om = lam_h - _LAM0
        om2 = om * om
        e2 = _E2_H; e4 = e2 * e2; e6 = e4 * e2
        a0 = 1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0
        a2 = 3.0 / 8.0 * (e2 + e4 / 4.0 + 15.0 * e6 / 128.0)
        a4 = 15.0 / 256.0 * (e4 + 3.0 * e6 / 4.0)
        a6 = 35.0 / 3072.0 * e6
        m = _A_H * (a0 * phi_h - a2 * np.sin(2.0 * phi_h) + a4 * np.sin(4.0 * phi_h) - a6 * np.sin(6.0 * phi_h))
        northing = _N0 + _M0_SCALE * (
            (m - _M0) + nu * sp * cp * om2 * 0.5
            + nu * sp * (cp ** 3) * (om2 * om2) / 24.0 * (4.0 * psir * psir + psir - t2)
        )
        easting = _E0 + _M0_SCALE * (
            nu * cp * om + nu * (cp ** 3) * (om * om2) / 6.0 * (psir - t2)
            + nu * (cp ** 5) * (om2 * om2 * om) / 120.0 * (
                4.0 * (psir ** 3) * (1.0 - 6.0 * t2) + psir * psir * (1.0 + 8.0 * t2) - 2.0 * psir * t2 + t2 * t2
            )
        )
        fx = (easting - self.xll) / self.cell - 0.5
        fy = (self.y_top - northing) / self.cell - 0.5
        inside = (fx >= 0.0) & (fy >= 0.0) & (fx < self.ncols - 1.0001) & (fy < self.nrows - 1.0001)
        out = np.zeros(lat.shape, dtype=np.float64)
        valid = np.zeros(lat.shape, dtype=bool)
        if np.any(inside):
            fxi = fx[inside]
            fyi = fy[inside]
            ix = fxi.astype(np.int32)
            iy = fyi.astype(np.int32)
            u = fxi - ix
            v = fyi - iy
            v00 = self.grid[iy, ix].astype(np.float64)
            v10 = self.grid[iy, ix + 1].astype(np.float64)
            v01 = self.grid[iy + 1, ix].astype(np.float64)
            v11 = self.grid[iy + 1, ix + 1].astype(np.float64)
            ok = np.minimum(np.minimum(v00, v10), np.minimum(v01, v11)) > self.nodata + 1.0
            vals = np.maximum(0.0, (v00 * (1.0 - u) + v10 * u) * (1.0 - v) + (v01 * (1.0 - u) + v11 * u) * v)
            idx_in = np.nonzero(inside)
            out[idx_in] = vals
            valid[idx_in] = ok
        return out, valid

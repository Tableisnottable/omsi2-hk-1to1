#!/usr/bin/env python3
"""Author real-world Hong Kong PBR streetscape .x/.sco assets & smart placement.

Includes:
- hk_streetlamp.sco / hk_streetlamp_twin.sco  (HK curved galvanized lamps + [maplight])
- hk_railing_ped.sco                          (HK white Highways Dept pedestrian railing)
- hk_traffic_light.sco                        (HK black/yellow 3-aspect traffic signal)
- hk_bus_shelter.sco                          (Modern stainless/glass shelter + lightbox)
- hk_tree_banyan / bauhinia / hill.sco        (Multi-plane alpha-cutout tropical trees)
- hk_bridge_pier.sco                          (Heavy flared T-shaped concrete viaduct pier)
- hk_gantry.sco                               (HK green/white overhead direction gantry)
- hk_seawall.sco                              (Concrete stepped waterfront seawall)
- upgraded bus_stop.sco                       (Crisp HK stop pole with lit plate)
"""
from __future__ import annotations

import math
from pathlib import Path


def _vec_norm(vx: float, vy: float, vz: float) -> tuple[float, float, float]:
    l = math.sqrt(vx * vx + vy * vy + vz * vz)
    return (0.0, 0.0, 1.0) if l < 1e-9 else (vx / l, vy / l, vz / l)


def _tri_normal(a, b, c) -> tuple[float, float, float]:
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    return _vec_norm(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)


def write_x_mesh_multi(
    path: Path,
    vertices: list[tuple],
    triangles: list[tuple[int, int, int, int]],
    materials: list[dict],
) -> None:
    """Write a native DirectX 0303txt mesh with explicit MeshNormals & multiple materials.

    Each vertex: (x, y, z, nx, ny, nz, u, v).
    Each triangle: (a, b, c, mat_idx) in outward winding before root Z->Y transform.
    Each material dict: {'texture': str|None, 'diffuse': (r,g,b,a), 'emissive': (r,g,b),
                         'specular': (r,g,b), 'power': float}.
    """
    if not vertices or not triangles:
        raise ValueError(f"Empty mesh for {path}")
    lines = [
        "xof 0303txt 0032",
        "Frame RootFrame {",
        "FrameTransformMatrix {",
        "1,0,0,0, 0,0,1,0, 0,1,0,0, 0,0,0,1;;",
        "}",
        "Mesh {",
        f"{len(vertices)};",
    ]
    lines += [
        f"{v[0]:.5f};{v[1]:.5f};{v[2]:.5f};" + ("," if i < len(vertices) - 1 else ";")
        for i, v in enumerate(vertices)
    ]
    lines += [f"{len(triangles)};"]
    lines += [
        f"3;{a},{b},{c};" + ("," if i < len(triangles) - 1 else ";")
        for i, (a, b, c, _) in enumerate(triangles)
    ]
    lines += ["MeshNormals {", f"{len(vertices)};"]
    lines += [
        f"{v[3]:.4f};{v[4]:.4f};{v[5]:.4f};" + ("," if i < len(vertices) - 1 else ";")
        for i, v in enumerate(vertices)
    ]
    lines += [f"{len(triangles)};"]
    lines += [
        f"3;{a},{b},{c};" + ("," if i < len(triangles) - 1 else ";")
        for i, (a, b, c, _) in enumerate(triangles)
    ]
    lines += ["}", "MeshTextureCoords {", f"{len(vertices)};"]
    lines += [
        f"{v[6]:.5f};{v[7]:.5f};" + ("," if i < len(vertices) - 1 else ";")
        for i, v in enumerate(vertices)
    ]
    lines += [
        "}",
        "MeshMaterialList {",
        f"{len(materials)};",
        f"{len(triangles)};",
        ",".join(str(m) for _, _, _, m in triangles) + ";;",
    ]
    for mat in materials:
        d = mat.get("diffuse", (1.0, 1.0, 1.0, 1.0))
        sp = mat.get("specular", (0.1, 0.1, 0.1))
        em = mat.get("emissive", (0.0, 0.0, 0.0))
        pw = mat.get("power", 8.0)
        lines += [
            "Material {",
            f"{d[0]:.3f};{d[1]:.3f};{d[2]:.3f};{d[3]:.3f};;",
            f"{pw:.2f};",
            f"{sp[0]:.3f};{sp[1]:.3f};{sp[2]:.3f};;",
            f"{em[0]:.3f};{em[1]:.3f};{em[2]:.3f};;",
        ]
        tex = mat.get("texture")
        if tex:
            lines += ["TextureFilename {", f'"{tex}";', "}"]
        lines += ["}"]
    lines += ["}", "}", "}"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode("ascii", errors="replace"))


class _Builder:
    def __init__(self):
        self.verts: list[tuple] = []
        self.tris: list[tuple[int, int, int, int]] = []

    def add_quad(self, p0, p1, p2, p3, u0=0.0, v0=0.0, u1=1.0, v1=1.0, mat=0, double_sided=False):
        nx, ny, nz = _tri_normal(p0, p2, p1)
        idx = len(self.verts)
        self.verts.extend([
            (*p0, nx, ny, nz, u0, v1),
            (*p1, nx, ny, nz, u1, v1),
            (*p2, nx, ny, nz, u1, v0),
            (*p3, nx, ny, nz, u0, v0),
        ])
        # Reversed winding for DirectX Z->Y transform (same convention as Build-TsingYi.py)
        self.tris.append((idx, idx + 2, idx + 1, mat))
        self.tris.append((idx, idx + 3, idx + 2, mat))
        if double_sided:
            idx2 = len(self.verts)
            self.verts.extend([
                (*p0, -nx, -ny, -nz, u0, v1),
                (*p1, -nx, -ny, -nz, u1, v1),
                (*p2, -nx, -ny, -nz, u1, v0),
                (*p3, -nx, -ny, -nz, u0, v0),
            ])
            self.tris.append((idx2, idx2 + 1, idx2 + 2, mat))
            self.tris.append((idx2, idx2 + 2, idx2 + 3, mat))

    def add_box(self, cx, cy, z0, w, d, h, mat=0, uv_scale=1.0):
        hw, hd = w * 0.5, d * 0.5
        z1 = z0 + h
        x0, x1 = cx - hw, cx + hw
        y0, y1 = cy - hd, cy + hd
        u_w, u_d, v_h = w * uv_scale, d * uv_scale, h * uv_scale
        self.add_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), 0, 0, u_w, v_h, mat)
        self.add_quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), 0, 0, u_w, v_h, mat)
        self.add_quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), 0, 0, u_d, v_h, mat)
        self.add_quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), 0, 0, u_d, v_h, mat)
        self.add_quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), 0, 0, u_w, u_d, mat)
        self.add_quad((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0), 0, 0, u_w, u_d, mat)

    def add_prism(self, cx, cy, z0, z1, r0, r1, sides=8, mat=0, v0=0.0, v1=1.0):
        for i in range(sides):
            a0 = i * math.tau / sides
            a1 = (i + 1) * math.tau / sides
            p0 = (cx + math.cos(a0) * r0, cy + math.sin(a0) * r0, z0)
            p1 = (cx + math.cos(a1) * r0, cy + math.sin(a1) * r0, z0)
            p2 = (cx + math.cos(a1) * r1, cy + math.sin(a1) * r1, z1)
            p3 = (cx + math.cos(a0) * r1, cy + math.sin(a0) * r1, z1)
            self.add_quad(p0, p1, p2, p3, i / sides, v0, (i + 1) / sides, v1, mat)


def _write_sco(path: Path, lines: list[str | int | float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\r\n".join(map(str, lines)) + "\r\n").encode("ascii", errors="replace"))


def author_streetscape_assets(stage: Path, asset: str, label: str) -> list[str]:
    """Generate all HK PBR streetscape .x and .sco files inside stage/Sceneryobjects/<asset>/."""
    objects = stage / "Sceneryobjects" / asset
    models = objects / "model"
    models.mkdir(parents=True, exist_ok=True)
    created: list[str] = []

    metal_mat = {"texture": "hk_metal.bmp", "diffuse": (0.78, 0.80, 0.82, 1.0), "specular": (0.35, 0.35, 0.35), "power": 24.0}
    dark_steel = {"texture": "hk_metal.bmp", "diffuse": (0.28, 0.30, 0.32, 1.0), "specular": (0.3, 0.3, 0.3), "power": 20.0}
    white_paint = {"texture": None, "diffuse": (0.90, 0.90, 0.88, 1.0), "specular": (0.18, 0.18, 0.18), "power": 12.0}
    yellow_paint = {"texture": None, "diffuse": (0.92, 0.72, 0.12, 1.0), "specular": (0.15, 0.15, 0.15), "power": 10.0}
    concrete_mat = {"texture": "hk_concrete.bmp", "diffuse": (0.92, 0.92, 0.90, 1.0), "specular": (0.04, 0.04, 0.04), "power": 4.0}
    lamp_glow = {"texture": None, "diffuse": (1.0, 0.96, 0.86, 1.0), "emissive": (1.0, 0.92, 0.75), "power": 1.0}
    glass_mat = {"texture": None, "diffuse": (0.58, 0.72, 0.78, 0.38), "specular": (0.85, 0.90, 0.95), "power": 48.0}

    # 1. Iconic curved HK streetlamp (single arm, reaching +x over carriageway)
    b = _Builder()
    b.add_prism(0, 0, -0.35, 0.9, 0.13, 0.11, sides=8, mat=0)
    b.add_prism(0, 0, 0.9, 7.6, 0.10, 0.06, sides=8, mat=0)
    # Curved arm (3 segments toward +x)
    b.add_box(0.35, 0, 7.6, 0.80, 0.09, 0.09, mat=0)
    b.add_box(1.15, 0, 7.82, 0.90, 0.08, 0.08, mat=0)
    b.add_box(1.85, 0, 7.92, 0.55, 0.08, 0.08, mat=0)
    # Cobra LED luminaire head + glowing lens face
    b.add_box(2.15, 0, 7.86, 0.68, 0.30, 0.13, mat=1)
    b.add_quad((1.88, -0.11, 7.85), (2.42, -0.11, 7.85), (2.42, 0.11, 7.85), (1.88, 0.11, 7.85), mat=2)
    write_x_mesh_multi(models / "hk_streetlamp.x", b.verts, b.tris, [metal_mat, dark_steel, lamp_glow])
    _write_sco(objects / "hk_streetlamp.sco", [
        "[friendlyname]", f"{label} Streetlamp",
        "[groups]", 2, "Hong Kong", label,
        "[absheight]", "[nocollision]",
        "[mesh]", "model\\hk_streetlamp.x",
        "[matl]", "hk_metal.bmp", 0, "[matl_metallic]", "0.65", "[matl_roughness]", "0.38",
        "[maplight]", "2.15", "0.0", "7.6", "1.0", "0.88", "0.70", "22.0",
    ])
    created.append("hk_streetlamp.sco")

    # 2. Twin-arm highway/bridge streetlamp
    bt = _Builder()
    bt.add_prism(0, 0, -0.35, 1.0, 0.15, 0.12, sides=8, mat=0)
    bt.add_prism(0, 0, 1.0, 9.2, 0.11, 0.07, sides=8, mat=0)
    for sign in (-1.0, 1.0):
        bt.add_box(sign * 0.85, 0, 9.25, 1.7, 0.09, 0.09, mat=0)
        bt.add_box(sign * 1.95, 0, 9.20, 0.70, 0.32, 0.14, mat=1)
        bt.add_quad((sign * 1.68, -0.12, 9.19), (sign * 2.22, -0.12, 9.19),
                    (sign * 2.22, 0.12, 9.19), (sign * 1.68, 0.12, 9.19), mat=2)
    write_x_mesh_multi(models / "hk_streetlamp_twin.x", bt.verts, bt.tris, [metal_mat, dark_steel, lamp_glow])
    _write_sco(objects / "hk_streetlamp_twin.sco", [
        "[friendlyname]", f"{label} Highway Twin Lamp",
        "[groups]", 2, "Hong Kong", label,
        "[absheight]", "[nocollision]",
        "[mesh]", "model\\hk_streetlamp_twin.x",
        "[maplight]", "0.0", "0.0", "8.8", "1.0", "0.90", "0.74", "28.0",
    ])
    created.append("hk_streetlamp_twin.sco")

    # 3. Classic HK Highways Dept white-painted steel pedestrian railing (2.0 m module along y)
    br = _Builder()
    for py in (-0.98, 0.0, 0.98):
        br.add_box(0, py, -0.12, 0.045, 0.045, 1.18, mat=0)
    for rz in (0.20, 0.94, 1.04):
        br.add_box(0, 0, rz, 0.04, 2.0, 0.04, mat=0)
    for py in (-0.75, -0.50, -0.25, 0.25, 0.50, 0.75):
        br.add_box(0, py, 0.20, 0.022, 0.022, 0.76, mat=0)
    write_x_mesh_multi(models / "hk_railing_ped.x", br.verts, br.tris, [white_paint])
    _write_sco(objects / "hk_railing_ped.sco", [
        "[friendlyname]", f"{label} Pedestrian Railing",
        "[groups]", 2, "Hong Kong", label,
        "[absheight]", "[nocollision]",
        "[mesh]", "model\\hk_railing_ped.x",
    ])
    created.append("hk_railing_ped.sco")

    # 4. HK traffic signal pole (black/yellow striped post + 3-aspect hood + glowing lenses)
    bs = _Builder()
    bs.add_prism(0, 0, -0.3, 0.5, 0.11, 0.09, sides=8, mat=0)
    bs.add_prism(0, 0, 0.5, 1.3, 0.08, 0.08, sides=8, mat=1)
    bs.add_prism(0, 0, 1.3, 2.1, 0.08, 0.08, sides=8, mat=0)
    bs.add_prism(0, 0, 2.1, 3.8, 0.08, 0.07, sides=8, mat=0)
    bs.add_box(0, 0.16, 2.65, 0.30, 0.26, 0.92, mat=0)
    # 3 lenses facing +y (incoming traffic): red, amber, green
    for lz, lmat in ((3.36, 2), (3.11, 3), (2.86, 4)):
        bs.add_quad((-0.09, 0.295, lz - 0.09), (0.09, 0.295, lz - 0.09),
                    (0.09, 0.295, lz + 0.09), (-0.09, 0.295, lz + 0.09), mat=lmat)
    mats_tl = [
        dark_steel, yellow_paint,
        {"texture": None, "diffuse": (0.95, 0.16, 0.12, 1.0), "emissive": (1.0, 0.15, 0.10), "power": 1.0},
        {"texture": None, "diffuse": (0.95, 0.65, 0.10, 1.0), "emissive": (0.35, 0.22, 0.04), "power": 1.0},
        {"texture": None, "diffuse": (0.12, 0.92, 0.36, 1.0), "emissive": (0.95, 0.95, 0.35), "power": 1.0},
    ]
    mats_tl[4]["emissive"] = (0.12, 0.95, 0.38)
    write_x_mesh_multi(models / "hk_traffic_light.x", bs.verts, bs.tris, mats_tl)
    _write_sco(objects / "hk_traffic_light.sco", [
        "[friendlyname]", f"{label} Traffic Signal",
        "[groups]", 2, "Hong Kong", label,
        "[absheight]", "[nocollision]",
        "[mesh]", "model\\hk_traffic_light.x",
    ])
    created.append("hk_traffic_light.sco")

    # 5. Modern HK glass & stainless-steel bus shelter (4.2m wide along y, open toward +x road)
    bsh = _Builder()
    # Concrete base pad
    bsh.add_box(0, 0, -0.25, 1.85, 4.4, 0.30, mat=2)
    # Rear stainless posts & curved overhang roof canopy
    for py in (-1.95, 0.0, 1.95):
        bsh.add_box(-0.72, py, 0.05, 0.09, 0.09, 2.55, mat=0)
    bsh.add_box(0.05, 0.0, 2.55, 1.95, 4.45, 0.12, mat=1)
    # Side roof edge fascia
    bsh.add_box(0.99, 0.0, 2.50, 0.08, 4.45, 0.16, mat=0)
    # Back tinted glass panels (between posts) & left end glass
    bsh.add_quad((-0.72, -1.90, 0.30), (-0.72, 1.90, 0.30), (-0.72, 1.90, 2.38), (-0.72, -1.90, 2.38), mat=3, double_sided=True)
    bsh.add_quad((-0.72, -1.95, 0.30), (0.68, -1.95, 0.30), (0.68, -1.95, 2.38), (-0.72, -1.95, 2.38), mat=3, double_sided=True)
    # Ad/route lightbox on right end (+y) — DirectX V=0 top, V=1 bottom: ROUTE INFO sits at v=0.50..0.97!
    bsh.add_box(0.0, 1.98, 0.25, 1.18, 0.12, 1.95, mat=1)
    bsh.add_quad((-0.48, 2.045, 0.42), (0.48, 2.045, 0.42), (0.48, 2.045, 2.04), (-0.48, 2.045, 2.04), 0.04, 0.50, 0.48, 0.97, mat=4)
    bsh.add_quad((0.48, 1.915, 0.42), (-0.48, 1.915, 0.42), (-0.48, 1.915, 2.04), (0.48, 1.915, 2.04), 0.04, 0.50, 0.48, 0.97, mat=4)
    # Stainless steel bench seat
    bsh.add_box(-0.36, -0.55, 0.45, 0.42, 2.25, 0.06, mat=0)
    bsh.add_box(-0.42, -1.45, 0.05, 0.08, 0.08, 0.40, mat=1)
    bsh.add_box(-0.42, 0.35, 0.05, 0.08, 0.08, 0.40, mat=1)
    bus_plate_mat = {"texture": "bus_stop_detail.bmp", "diffuse": (1, 1, 1, 1), "specular": (0.1, 0.1, 0.1), "power": 8.0}
    write_x_mesh_multi(models / "hk_bus_shelter.x", bsh.verts, bsh.tris,
                       [metal_mat, dark_steel, concrete_mat, glass_mat, bus_plate_mat])
    _write_sco(objects / "hk_bus_shelter.sco", [
        "[friendlyname]", f"{label} Bus Shelter",
        "[groups]", 2, "Hong Kong", label,
        "[absheight]", "[nocollision]", "[NightMapMode]", 0,
        "[mesh]", "model\\hk_bus_shelter.x",
        "[matl]", "bus_stop_detail.bmp", 0,
        "[matl_nightmap]", "night\\bus_stop_detail.bmp",
        "[maplight]", "0.1", "0.0", "2.4", "1.0", "0.94", "0.84", "10.0",
    ])
    created.append("hk_bus_shelter.sco")

    # 6. Three subtropical HK tree species (bark trunk + 4 crossed alpha-cutout leaf planes!)
    bark_mat = {"texture": "hk_bark.bmp", "diffuse": (0.85, 0.80, 0.74, 1.0), "specular": (0.02, 0.02, 0.02), "power": 2.0}
    for stem, leaf_tex, trunk_h, trunk_r, crown_w, crown_h in (
        ("hk_tree_banyan", "hk_foliage_banyan.png", 4.6, 0.36, 9.6, 7.6),
        ("hk_tree_bauhinia", "hk_foliage_bauhinia.png", 3.6, 0.22, 6.4, 5.4),
        ("hk_tree_hill", "hk_foliage_hill.png", 3.2, 0.24, 7.4, 6.2),
    ):
        bt_tree = _Builder()
        bt_tree.add_prism(0, 0, -0.4, trunk_h * 0.65, trunk_r * 1.35, trunk_r * 0.85, sides=6, mat=0, v0=0, v1=1.4)
        bt_tree.add_prism(0, 0, trunk_h * 0.65, trunk_h + crown_h * 0.25, trunk_r * 0.85, trunk_r * 0.45, sides=6, mat=0, v0=1.4, v1=2.4)
        # 4 intersecting vertical canopy planes (0, 45, 90, 135 deg) + 1 angled crown cap
        hw = crown_w * 0.5
        z0 = trunk_h * 0.62
        z1 = z0 + crown_h
        for deg in (0, 45, 90, 135):
            rad = math.radians(deg)
            dx, dy = math.cos(rad) * hw, math.sin(rad) * hw
            bt_tree.add_quad((-dx, -dy, z0), (dx, dy, z0), (dx, dy, z1), (-dx, -dy, z1), 0, 0, 1, 1, mat=1, double_sided=True)
        # Angled umbrella canopy top for aerial/bridge views!
        zm = z0 + crown_h * 0.58
        bt_tree.add_quad((-hw * 0.78, -hw * 0.78, zm), (hw * 0.78, -hw * 0.78, zm),
                         (hw * 0.78, hw * 0.78, zm + 0.6), (-hw * 0.78, hw * 0.78, zm + 0.6), 0, 0, 1, 1, mat=1, double_sided=True)
        leaf_mat = {"texture": leaf_tex, "diffuse": (1, 1, 1, 1), "specular": (0.04, 0.04, 0.04), "power": 4.0}
        write_x_mesh_multi(models / f"{stem}.x", bt_tree.verts, bt_tree.tris, [bark_mat, leaf_mat])
        _write_sco(objects / f"{stem}.sco", [
            "[friendlyname]", f"{label} {stem.replace('_', ' ').title()}",
            "[groups]", 2, "Hong Kong", label,
            "[absheight]", "[nocollision]",
            "[mesh]", f"model\\{stem}.x",
            "[matl]", leaf_tex, 0,
            "[matl_alpha]", 1,
        ])
        created.append(f"{stem}.sco")

    # 7. Flared T-shaped concrete bridge/viaduct pier (z=0 is deck underside, extends down 34 m!)
    bp = _Builder()
    # Crosshead cap beam (width 9.6m across x, depth 1.8m along y, 1.3m thick)
    bp.add_box(0, 0, -1.3, 9.6, 1.9, 1.3, mat=0, uv_scale=0.14)
    # Tapered cap haunch
    bp.add_box(0, 0, -2.1, 6.2, 1.7, 0.85, mat=0, uv_scale=0.14)
    # Twin sturdy rectangular piers going down into terrain/seabed
    for px in (-1.65, 1.65):
        bp.add_box(px, 0, -34.0, 1.45, 1.45, 32.0, mat=0, uv_scale=0.12)
    write_x_mesh_multi(models / "hk_bridge_pier.x", bp.verts, bp.tris, [concrete_mat])
    _write_sco(objects / "hk_bridge_pier.sco", [
        "[friendlyname]", f"{label} Viaduct Pier",
        "[groups]", 2, "Hong Kong", label,
        "[absheight]", "[nocollision]",
        "[mesh]", "model\\hk_bridge_pier.x",
    ])
    created.append("hk_bridge_pier.sco")

    # 8. Overhead green/white HK expressway sign gantry (spans 11.4m carriageway)
    bg = _Builder()
    for sx in (-6.2, 6.2):
        bg.add_prism(sx, 0, -0.6, 7.6, 0.24, 0.20, sides=8, mat=0)
    bg.add_box(0, 0, 6.6, 12.6, 0.35, 0.32, mat=0)
    bg.add_box(0, 0, 7.25, 12.6, 0.35, 0.32, mat=0)
    # Green sign board facing both +y and -y
    bg.add_box(0, -0.26, 5.75, 9.6, 0.14, 2.35, mat=1)
    bg.add_quad((-4.78, -0.34, 5.77), (4.78, -0.34, 5.77), (4.78, -0.34, 8.08), (-4.78, -0.34, 8.08), 0, 0, 1, 1, mat=2)
    bg.add_quad((4.78, 0.34, 5.77), (-4.78, 0.34, 5.77), (-4.78, 0.34, 8.08), (4.78, 0.34, 8.08), 0, 0, 1, 1, mat=2)
    gantry_mat = {"texture": "hk_gantry_sign.bmp", "diffuse": (1, 1, 1, 1), "specular": (0.15, 0.15, 0.15), "power": 12.0}
    write_x_mesh_multi(models / "hk_gantry.x", bg.verts, bg.tris, [metal_mat, dark_steel, gantry_mat])
    _write_sco(objects / "hk_gantry.sco", [
        "[friendlyname]", f"{label} Overhead Gantry",
        "[groups]", 2, "Hong Kong", label,
        "[absheight]", "[nocollision]", "[NightMapMode]", 0,
        "[mesh]", "model\\hk_gantry.x",
        "[matl]", "hk_gantry_sign.bmp", 0,
        "[matl_nightmap]", "night\\hk_gantry_sign.bmp",
    ])
    created.append("hk_gantry.sco")

    # 9. Upgraded HK bus stop pole (crisp plate, concrete plinth, brushed steel post!)
    bstop = _Builder()
    bstop.add_box(0, 0, -0.15, 0.28, 0.28, 0.32, mat=1)
    bstop.add_prism(0, 0, 0.17, 2.85, 0.048, 0.048, sides=8, mat=2)
    bstop.add_box(0, 0, 2.38, 0.72, 0.09, 0.44, mat=2)
    # Front and back BUS STOP plate (top half of texture: v=0.03..0.46)
    bstop.add_quad((-0.34, -0.048, 2.40), (0.34, -0.048, 2.40), (0.34, -0.048, 2.80), (-0.34, -0.048, 2.80), 0.03, 0.03, 0.97, 0.45, mat=0)
    bstop.add_quad((0.34, 0.048, 2.40), (-0.34, 0.048, 2.40), (-0.34, 0.048, 2.80), (0.34, 0.048, 2.80), 0.03, 0.03, 0.97, 0.45, mat=0)
    # Route timetable drum on post (bottom-left of texture: v=0.50..0.97)
    bstop.add_box(0, 0, 1.15, 0.34, 0.06, 0.68, mat=2)
    bstop.add_quad((-0.15, -0.032, 1.18), (0.15, -0.032, 1.18), (0.15, -0.032, 1.80), (-0.15, -0.032, 1.80), 0.03, 0.50, 0.48, 0.97, mat=0)
    bstop.add_quad((0.15, 0.032, 1.18), (-0.15, 0.032, 1.18), (-0.15, 0.032, 1.80), (0.15, 0.032, 1.80), 0.03, 0.50, 0.48, 0.97, mat=0)
    write_x_mesh_multi(models / "bus_stop.x", bstop.verts, bstop.tris, [bus_plate_mat, concrete_mat, metal_mat])
    _write_sco(objects / "bus_stop.sco", [
        "[friendlyname]", f"{label} Bus Stop",
        "[groups]", 2, "Hong Kong", label,
        "[absheight]", "[busstop]", "[NightMapMode]", 0,
        "[mesh]", "model\\bus_stop.x",
        "[matl]", "bus_stop_detail.bmp", 0,
        "[matl_nightmap]", "night\\bus_stop_detail.bmp",
    ])
    created.append("bus_stop.sco")

    # 10. Concrete harbour seawall module (16m long along y)
    bw = _Builder()
    bw.add_box(0, 0, -2.5, 1.6, 16.0, 5.2, mat=0, uv_scale=0.14)
    bw.add_box(0.55, 0, 2.7, 0.50, 16.0, 0.95, mat=0, uv_scale=0.22)
    bw.add_box(0.60, 0, 3.65, 0.14, 16.0, 0.14, mat=1)
    write_x_mesh_multi(models / "hk_seawall.x", bw.verts, bw.tris, [concrete_mat, metal_mat])
    _write_sco(objects / "hk_seawall.sco", [
        "[friendlyname]", f"{label} Harbour Seawall",
        "[groups]", 2, "Hong Kong", label,
        "[absheight]", "[nocollision]",
        "[mesh]", "model\\hk_seawall.x",
    ])
    created.append("hk_seawall.sco")

    # 11. Public concrete landing pier (CEDD pmis_pier) — deck, piles, bollards & roof shelter
    bpr = _Builder()
    bpr.add_box(0, 0, 1.6, 10.0, 24.0, 0.75, mat=0, uv_scale=0.12)
    for px in (-4.2, 0.0, 4.2):
        for py in (-9.5, -3.0, 3.5, 9.5):
            bpr.add_prism(px, py, -4.5, 1.6, 0.45, 0.45, sides=8, mat=0)
    # Protective waterfront railings along sides
    for sx in (-4.85, 4.85):
        bpr.add_box(sx, 0, 2.35, 0.10, 23.6, 1.05, mat=1)
    # Small canopy shelter + overhead light
    for py in (-3.5, 3.5):
        bpr.add_box(-3.6, py, 2.35, 0.14, 0.14, 3.0, mat=2)
        bpr.add_box(3.6, py, 2.35, 0.14, 0.14, 3.0, mat=2)
    bpr.add_box(0, 0, 5.35, 8.2, 8.0, 0.28, mat=2)
    write_x_mesh_multi(models / "hk_pier.x", bpr.verts, bpr.tris, [concrete_mat, white_paint, dark_steel])
    _write_sco(objects / "hk_pier.sco", [
        "[friendlyname]", f"{label} Public Pier",
        "[groups]", 2, "Hong Kong", label,
        "[absheight]", "[nocollision]",
        "[mesh]", "model\\hk_pier.x",
        "[maplight]", "0.0", "0.0", "4.9", "1.0", "0.92", "0.78", "24.0",
    ])
    created.append("hk_pier.sco")

    return created


def place_streetscape(
    road_segments: list[dict],
    stop_records: list[dict],
    osm_trees: list[tuple[float, float]],
    osm_lamps: list[tuple[float, float]],
    osm_signals: list[tuple[float, float]],
    forest_polys: list[list[tuple[float, float]]],
    terrain_height_fn,
    object_at_fn,
    asset: str,
    *,
    max_forest_trees: int = 8500,
    place_railings: bool = True,
    place_shelters: bool = True,
    place_gantries: bool = True,
    place_piers: bool = True,
    place_lamps: bool = True,
    place_roadside_trees: bool = True,
    hyd_lamps: list[tuple[float, float]] | None = None,
    hyd_trees: list[tuple[float, float, float, int]] | None = None,
    hyd_gantries: list[tuple[float, float, float]] | None = None,
    cedd_piers: list[tuple[float, float]] | None = None,
) -> dict:
    """Populate roads, bridges, junctions, stops, piers & hillsides with HK streetscape."""
    stats = {
        "streetlamps": 0, "streetlamps_hyd": 0, "traffic_lights": 0, "railings": 0,
        "bus_shelters": 0, "bridge_piers": 0, "gantries": 0, "gantries_hyd": 0,
        "trees_osm": 0, "trees_hyd": 0, "trees_roadside": 0, "trees_forest": 0,
        "public_piers": 0,
    }
    used_lamp_cells: set[tuple[int, int]] = set()
    used_tree_cells: set[tuple[int, int]] = set()
    used_signal_cells: set[tuple[int, int]] = set()
    used_pier_cells: set[tuple[int, int]] = set()
    used_gantry_cells: set[tuple[int, int]] = set()

    def _free(cells: set, x: float, y: float, step: float) -> bool:
        k = (math.floor(x / step), math.floor(y / step))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if (k[0] + dx, k[1] + dy) in cells:
                    return False
        cells.add(k)
        return True

    def _nearest_road(x: float, y: float, road_index: dict):
        gx, gy = math.floor(x / 50), math.floor(y / 50)
        best = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for r in road_index.get((gx + dx, gy + dy), ()):
                    ax, ay = r["start"]
                    bx, by = r["end"]
                    vx, vy = bx - ax, by - ay
                    denom = vx * vx + vy * vy
                    if denom < 1e-6:
                        continue
                    t = max(0.0, min(1.0, ((x - ax) * vx + (y - ay) * vy) / denom))
                    d = math.hypot(x - ax - t * vx, y - ay - t * vy)
                    if best is None or d < best[0]:
                        best = (d, r, t)
        return best

    # Spatial index for snapping streetscape heights/headings accurately
    road_index: dict[tuple[int, int], list[dict]] = {}
    node_arms: dict[tuple[int, int], list[dict]] = {}
    for r in road_segments:
        ax, ay = r["start"]
        bx, by = r["end"]
        for cx in range(math.floor(min(ax, bx) / 50), math.floor(max(ax, bx) / 50) + 1):
            for cy in range(math.floor(min(ay, by) / 50), math.floor(max(ay, by) / 50) + 1):
                road_index.setdefault((cx, cy), []).append(r)
        node_arms.setdefault((round(ax * 2), round(ay * 2)), []).append(r)
        node_arms.setdefault((round(bx * 2), round(by * 2)), []).append(r)

    # A. OSM traffic signals
    for x, y in osm_signals:
        if not _free(used_signal_cells, x, y, 14.0):
            continue
        hit = _nearest_road(x, y, road_index)
        z = (hit[1]["z"] + (hit[1]["z1"] - hit[1]["z"]) * hit[2]) if hit else terrain_height_fn(x, y)
        hdg = hit[1]["heading"] if hit else 0.0
        object_at_fn(x, y, z, f"Sceneryobjects\\{asset}\\hk_traffic_light.sco", (), hdg)
        stats["traffic_lights"] += 1

    # B. Official HyD surveyed lamp posts (145,456!) — priority over OSM/procedural
    if place_lamps and hyd_lamps:
        for x, y in hyd_lamps:
            if not _free(used_lamp_cells, x, y, 16.0):
                continue
            hit = _nearest_road(x, y, road_index)
            if hit and hit[0] < 20.0:
                r = hit[1]
                z = r["z"] + (r["z1"] - r["z"]) * hit[2] + 0.08
                ax, ay = r["start"]
                bx, by = r["end"]
                px, py = ax + (bx - ax) * hit[2], ay + (by - ay) * hit[2]
                hdg = (math.degrees(math.atan2(px - x, py - y)) - 90.0) % 360.0
                if r.get("highway") in ("motorway", "trunk") and hit[0] < r["width"] * 0.65:
                    object_at_fn(x, y, z, f"Sceneryobjects\\{asset}\\hk_streetlamp_twin.sco", (), hdg)
                else:
                    object_at_fn(x, y, z, f"Sceneryobjects\\{asset}\\hk_streetlamp.sco", (), hdg)
            else:
                z = terrain_height_fn(x, y)
                if z < 0.0:
                    continue
                object_at_fn(x, y, z, f"Sceneryobjects\\{asset}\\hk_streetlamp.sco", (), 0.0)
            stats["streetlamps_hyd"] += 1

    # B2. OSM street lamps (fallback where HyD has no nearby lamp)
    if place_lamps:
        for x, y in osm_lamps:
            if not _free(used_lamp_cells, x, y, 14.0):
                continue
            hit = _nearest_road(x, y, road_index)
            if hit and hit[0] < 18.0:
                r = hit[1]
                z = r["z"] + (r["z1"] - r["z"]) * hit[2]
                ax, ay = r["start"]
                bx, by = r["end"]
                px, py = ax + (bx - ax) * hit[2], ay + (by - ay) * hit[2]
                hdg = (math.degrees(math.atan2(px - x, py - y)) - 90.0) % 360.0
            else:
                z = terrain_height_fn(x, y)
                hdg = 0.0
            object_at_fn(x, y, z, f"Sceneryobjects\\{asset}\\hk_streetlamp.sco", (), hdg)
            stats["streetlamps"] += 1

    # B3. Official HyD surveyed overhead sign gantries (1,373!)
    if place_gantries and hyd_gantries:
        for mx, my, gh in hyd_gantries:
            if not _free(used_gantry_cells, mx, my, 22.0):
                continue
            hit = _nearest_road(mx, my, road_index)
            if hit and hit[0] < 24.0:
                r = hit[1]
                mz = r["z"] + (r["z1"] - r["z"]) * hit[2] + 0.08
                gh = r["heading"]
            else:
                mz = terrain_height_fn(mx, my)
                if mz < 0.0:
                    continue
            object_at_fn(mx, my, mz, f"Sceneryobjects\\{asset}\\hk_gantry.sco", (), gh)
            stats["gantries_hyd"] += 1

    # B4. Official CEDD public piers (207!)
    if cedd_piers:
        for px, py in cedd_piers:
            object_at_fn(px, py, 0.0, f"Sceneryobjects\\{asset}\\hk_pier.sco", (), 0.0)
            stats["public_piers"] += 1

    # C. Official HyD VIS_INV_TREE surveyed roadside trees (302,009!)
    if hyd_trees:
        for idx, (x, y, th, ovt) in enumerate(hyd_trees):
            # Always keep Old & Valuable Heritage Trees; thin hyper-dense clusters to 12m
            if not ovt and not _free(used_tree_cells, x, y, 12.0):
                continue
            if ovt:
                used_tree_cells.add((math.floor(x / 12.0), math.floor(y / 12.0)))
            z = terrain_height_fn(x, y)
            if z < 0.1:
                continue
            if ovt or th >= 9.0:
                sco = "hk_tree_banyan.sco"
            elif th >= 5.0:
                sco = "hk_tree_hill.sco"
            else:
                sco = "hk_tree_bauhinia.sco"
            object_at_fn(x, y, z, f"Sceneryobjects\\{asset}\\{sco}", (), (idx * 67.0) % 360.0)
            stats["trees_hyd"] += 1

    # C2. OSM individual trees (where HyD had none nearby)
    species = ("hk_tree_banyan.sco", "hk_tree_hill.sco", "hk_tree_bauhinia.sco")
    for idx, (x, y) in enumerate(osm_trees):
        if not _free(used_tree_cells, x, y, 4.5):
            continue
        z = terrain_height_fn(x, y)
        if z < 0.2:
            continue
        sco = species[0] if idx % 3 != 0 else species[1]
        object_at_fn(x, y, z, f"Sceneryobjects\\{asset}\\{sco}", (), (idx * 53.0) % 360.0)
        stats["trees_osm"] += 1

    # D. Procedural roadside streetlamps, railings, bridge piers, gantries & avenue trees
    for r in road_segments:
        length = r["length"]
        if length < 8.0:
            continue
        ax, ay = r["start"]
        bx, by = r["end"]
        za, zb = r["z"], r["z1"]
        hdg = r["heading"]
        dx = math.sin(math.radians(hdg))
        dy = math.cos(math.radians(hdg))
        rx, ry = dy, -dx  # right perpendicular
        width = r["width"]
        half = width * 0.5
        is_br = r.get("bridge", False)
        hw_type = r.get("highway", "")
        is_major = hw_type in ("motorway", "trunk", "primary", "secondary")
        is_expressway = hw_type in ("motorway", "trunk")

        # Bridge viaduct piers every ~40m (only when deck is meaningfully above ground/sea)
        if place_piers and is_br and length >= 14.0:
            n_piers = max(1, int(length // 42.0))
            for k in range(n_piers):
                t = (k + 0.5) / n_piers
                px, py = ax + (bx - ax) * t, ay + (by - ay) * t
                pz = za + (zb - za) * t
                ground = terrain_height_fn(px, py)
                if pz - ground < 3.5:
                    continue
                if _free(used_pier_cells, px, py, 24.0):
                    # Underside of box girder lies ~1.55m below road spline origin
                    object_at_fn(px, py, pz - 1.45, f"Sceneryobjects\\{asset}\\hk_bridge_pier.sco", (), hdg)
                    stats["bridge_piers"] += 1

        # Overhead direction gantry on expressways (procedural fallback only when HyD gantries absent)
        if place_gantries and not hyd_gantries and is_expressway and length >= 22.0 and not r.get("passage"):
            mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
            if _free(used_gantry_cells, mx, my, 240.0):
                mz = (za + zb) * 0.5
                object_at_fn(mx, my, mz + 0.08, f"Sceneryobjects\\{asset}\\hk_gantry.sco", (), hdg)
                stats["gantries"] += 1

        # Streetlamps spaced ~36m along major & urban roads (fallback when HyD lampposts absent)
        if place_lamps and not hyd_lamps and length >= 18.0 and hw_type not in ("service",):
            step = 38.0 if is_expressway else 34.0
            n_l = max(1, int(length // step))
            side = -1.0 if (r["osm_way"] % 2 == 0) else 1.0
            off = half + (0.65 if is_br else 1.25)
            for k in range(n_l):
                t = (k + 0.5) / n_l
                lx = ax + (bx - ax) * t + rx * side * off
                ly = ay + (by - ay) * t + ry * side * off
                lz = za + (zb - za) * t + 0.16
                if not _free(used_lamp_cells, lx, ly, 22.0):
                    continue
                if is_expressway and width >= 12.0:
                    object_at_fn(lx, ly, lz, f"Sceneryobjects\\{asset}\\hk_streetlamp_twin.sco", (), hdg + 90.0)
                else:
                    # +x arm points toward road centreline
                    arm_hdg = (hdg + (90.0 if side < 0 else 270.0)) % 360.0
                    object_at_fn(lx, ly, lz, f"Sceneryobjects\\{asset}\\hk_streetlamp.sco", (), arm_hdg)
                stats["streetlamps"] += 1

        # Pedestrian white railings on urban primary/secondary/tertiary ground pavements
        # Suppress panels within 6.5m of any multi-arm junction node so forks stay open!
        if place_railings and not is_br and hw_type in ("primary", "secondary", "tertiary") and length >= 20.0:
            a_junc = len(node_arms.get((round(ax * 2), round(ay * 2)), ())) >= 2
            b_junc = len(node_arms.get((round(bx * 2), round(by * 2)), ())) >= 2
            off_r = half + 0.32
            for t in ((0.5,) if length < 32.0 else (0.32, 0.68)):
                d_start = length * t
                d_end = length * (1.0 - t)
                if (a_junc and d_start < 6.5) or (b_junc and d_end < 6.5):
                    continue
                for side in (-1.0, 1.0):
                    if t > 0.5 and r["osm_way"] % 2 == 0:
                        continue  # keep pedestrian openings natural!
                    px = ax + (bx - ax) * t + rx * side * off_r
                    py = ay + (by - ay) * t + ry * side * off_r
                    pz = za + (zb - za) * t + 0.22
                    object_at_fn(px, py, pz, f"Sceneryobjects\\{asset}\\hk_railing_ped.sco", (), hdg)
                    stats["railings"] += 1

        # Avenue street trees along secondary/tertiary/residential roads (fallback when HyD trees absent)
        if place_roadside_trees and not hyd_trees and not is_br and hw_type in ("primary", "secondary", "tertiary", "residential") and length >= 20.0:
            off_t = half + 3.6
            side = 1.0 if (r["id"] % 2 == 0) else -1.0
            tx = (ax + bx) * 0.5 + rx * side * off_t
            ty = (ay + by) * 0.5 + ry * side * off_t
            if _free(used_tree_cells, tx, ty, 19.0):
                tz = terrain_height_fn(tx, ty)
                if tz > 0.3 and abs(tz - (za + zb) * 0.5) < 4.0:
                    sco = "hk_tree_bauhinia.sco" if (r["osm_way"] % 5 == 0) else "hk_tree_banyan.sco"
                    object_at_fn(tx, ty, tz, f"Sceneryobjects\\{asset}\\{sco}", (), (r["id"] * 37.0) % 360.0)
                    stats["trees_roadside"] += 1

    # E. Bus shelters behind bus stops (oriented to face nearest carriageway!)
    if place_shelters:
        for st in stop_records:
            hit = _nearest_road(st["x"], st["y"], road_index)
            if not hit or hit[0] > 14.0:
                continue
            d, r, t = hit
            if r.get("bridge"):
                continue
            ax, ay = r["start"]
            bx, by = r["end"]
            px, py = ax + (bx - ax) * t, ay + (by - ay) * t
            # Vector from road to stop
            vx, vy = st["x"] - px, st["y"] - py
            vl = math.hypot(vx, vy)
            if vl < 0.2:
                continue
            ux, uy = vx / vl, vy / vl
            # Place shelter 2.4m back from road kerb, slightly offset beside pole
            sx = px + ux * (r["width"] * 0.5 + 2.25) - uy * 2.8
            sy = py + uy * (r["width"] * 0.5 + 2.25) + ux * 2.8
            sz = r["z"] + (r["z1"] - r["z"]) * t + 0.16
            # +x of shelter opens toward road (-ux, -uy)
            sh_hdg = (math.degrees(math.atan2(-ux, -uy)) - 90.0) % 360.0
            object_at_fn(sx, sy, sz, f"Sceneryobjects\\{asset}\\hk_bus_shelter.sco", (), sh_hdg)
            stats["bus_shelters"] += 1

    # F. Subtle hillside/forest tree scatter inside OSM woods/forests/parks
    # (deterministic grid sampling keeps performance fast & avoids overlapping clusters)
    if max_forest_trees > 0 and forest_polys:
        stride = 26.0
        for pidx, poly in enumerate(forest_polys):
            if stats["trees_forest"] >= max_forest_trees:
                break
            if len(poly) < 3:
                continue
            xs = [p[0] for p in poly]
            ys = [p[1] for p in poly]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            if (x1 - x0) * (y1 - y0) < 400.0:
                continue
            gx = math.floor(x0 / stride) * stride
            while gx < x1 and stats["trees_forest"] < max_forest_trees:
                gy = math.floor(y0 / stride) * stride
                while gy < y1 and stats["trees_forest"] < max_forest_trees:
                    jx = gx + ((hash((pidx, int(gx), int(gy), 1)) & 0xFF) / 255.0) * stride * 0.8
                    jy = gy + ((hash((pidx, int(gx), int(gy), 2)) & 0xFF) / 255.0) * stride * 0.8
                    # Fast point-in-polygon check
                    inside = False
                    pax, pay = poly[-1]
                    for pbx, pby in poly:
                        if (pay > jy) != (pby > jy) and jx < (pbx - pax) * (jy - pay) / (pby - pay) + pax:
                            inside = not inside
                        pax, pay = pbx, pby
                    if inside and _free(used_tree_cells, jx, jy, 15.0):
                        tz = terrain_height_fn(jx, jy)
                        if tz > 1.0:
                            object_at_fn(jx, jy, tz, f"Sceneryobjects\\{asset}\\hk_tree_hill.sco", (),
                                         (gx * 13.0 + gy * 29.0) % 360.0)
                            stats["trees_forest"] += 1
                    gy += stride
                gx += stride

    return stats

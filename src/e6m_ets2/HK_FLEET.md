# Hong Kong bus conversion coverage

The conversion queue covers player vehicles across Hong Kong operators. Source
packages and game models stay local. Version `0.5.0` packages **26 distinct
Hong Kong Coach Mode models** (plus the original E6M truck prototype) compiled
from the 15 installed drivable Hong Kong OMSI 2 vehicle packages. All 26 pass
offline compilation and `validate_e6m_defs.py` preflight; **in-game ETS2
verification is still pending**.

## Packaged in ETS2 Coach Mode (`0.5.0`)

| Dealer | Key | Operator / Series | Axles / Drive | Notes |
| --- | --- | --- | --- | --- |
| Scania | `adl_e6m` | KMB ADL Enviro500 MMC E6M | 6x2 (mid) | Also listed as truck prototype |
| Scania | `adl_atenu` | KMB ADL Enviro500 MMC ATENU | 6x2 (mid) | |
| Scania | `adl_atee` | KMB ADL Enviro500 ATEE | 6x2 (mid) | 1 missing OMSI texture placeholder |
| Scania | `adl_ate` | KMB Dennis/ADL Enviro500 ATE (ZF 5HP602C) | 6x2 (mid) | |
| Scania | `lwb_e500` | LWB ADL Enviro500 MKII 804 | 6x2 (mid) | Airport-series variant; 1 missing texture placeholder |
| Scania | `lwb_801` | LWB Dennis/ADL Enviro500 801 (Voith DIWA864.5) | 6x2 (mid) | |
| Scania | `nwst_e500` | NWFB/CTB ADL Enviro500 5518 | 6x2 (mid) | |
| Scania | `ctb_4000` | NWFB ADL Enviro500 11.3M 4000 | 6x2 (mid) | 11.27 m short double-decker |
| Scania | `ctb_8208` | Citybus ADL Enviro500 12.0M 8208 | 6x2 (mid) | Citybus yellow livery |
| Scania | `dennis_ads` | KMB Dennis Dragon 9.9M ADS | 6x2 (rear) | Retired classic; provisional engine rating |
| Scania | `scania_asb` | KMB Scania K230UB ASB (Hanover) | 4x2 | Single-decker; 1 missing texture placeholder |
| Scania | `scania_asc` | KMB Scania K230UB ASC1 | 4x2 | Source mesh has 4 wheels (2 axles); 2 missing texture placeholders |
| Scania | `adl_aau` | KMB ADL Enviro200 AAU | 4x2 | Combined rear wheel mesh; 2 missing texture placeholders |
| Volvo | `volvo_v6b` | KMB Volvo B8L Wright V6B | 6x2 (mid) | |
| Volvo | `volvo_v6b204` | KMB Volvo B8L MCV 12.0M V6B204 | 6x2 (rear) | 11.97 m Euro 6 MCV body |
| Volvo | `volvo_v6x` | KMB Volvo B8L MCV V6X183 | 6x2 (rear) | 12.77 m; auto-split oversized mesh piece; outlier `P1.o3d` excluded from envelope |
| Volvo | `volvo_avbwu` | KMB Volvo B9TL Wright AVBWU291 | 6x2 (rear) | Excluded `invisible.o3d` dimmer helper |
| Volvo | `volvo_avbw1` | KMB Volvo B9TL Wright MkI AVBW1 | 6x2 (rear) | |
| Volvo | `volvo_3avbwu1` | KMB Volvo B9TL Wright 12.8M 3AVBWU1 | 6x2 (rear) | 12.81 m high-capacity double-decker |
| Volvo | `volvo_avw2` | KMB Volvo B10TL Super Olympian Wright AVW2 | 6x2 (rear) | Retired classic |
| Volvo | `volvo_va56` | NWFB Volvo Olympian VA56 | 6x2 (rear) | Retired classic; 1 missing texture placeholder |
| MAN | `neoplan_ap21` | KMB Neoplan Centroliner N4426 AP21 | 6x2 (mid) | Retired classic; provisional engine/mass |
| MAN | `ctb_6001` | NWFB/CTB Neoplan Centroliner N4426 6001 | 6x2 (mid) | Provisional engine/mass |
| MAN | `youngman_1830` | CTB YoungMan JNP6120GR #1830 | 4x2 | Axle Y/Z snapped symmetric; provisional mass |
| MAN | `youngman_2601` | CTB YoungMan JNP6120GR #2601 | 4x2 | Provisional mass |
| MAN | `youngman_122` | CTB YoungMan JNP6122UC | 4x2 | 3.50 m roof height; provisional engine/mass |

## Not yet convertible to player Coach Mode

| Bus type | Local source status | Blocker / next step |
| --- | --- | --- |
| Public light bus (Toyota Coaster Series 3–7, RMB/GMB/AMS) | Model-only (`14` meshes per config, no player `.bus`) | Needs player `.bus` physics, full cockpit, steering wheel, and driving definitions |
| Electric buses (BYD B12A/B12D/K9R/E6X, Enviro500EV, etc.) | Only `AI_KMB_BYD` installed (`11` meshes, AI-only, no steering wheel/cockpit) | Needs full player source models with cockpit and electric drivetrain setup |
| Other real-life HK families (Enviro400, MAN A95, Dennis Trident, Leyland Olympian, MCW Metrobus, Yutong/Higer/cross-boundary coaches) | Not installed in local OMSI 2 `Vehicles\` library | Source licensed 3D models or author custom Blender models first |
| Additional minor `.bus` variants inside installed packs | `110` total `.bus` configs across the 15 HK packages (display/fleet-number/farewell variants) | Can be added selectively as liveries/sub-variants once runtime testing confirms base families |

The scan covers the installed OMSI 2 library. It does not establish a complete
historical Hong Kong roster or confirm in-game handling, sound, animation, or
mesh quality. See the [build guide](README.md) to generate the local inventory.

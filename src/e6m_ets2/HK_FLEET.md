# Hong Kong bus conversion coverage

The conversion queue covers player vehicles across Hong Kong operators. Source
packages and game models stay local. Version `0.6.0` packages **40 distinct
Hong Kong Coach Mode models** (plus the original E6M truck prototype) compiled
from the 15 installed drivable Hong Kong OMSI 2 bus packages, `AI_KMB_BYD`, and
`Toyota_Coaster_*`. All 40 pass offline compilation and `validate_e6m_defs.py`
preflight (`18,453` files, `5,060` DDS textures, `0` errors); **in-game ETS2
verification is still pending**.

## Packaged in ETS2 Coach Mode (`0.6.0`)

| Dealer | Key | Operator / Series | Axles / Drive | Notes |
| --- | --- | --- | --- | --- |
| Scania | `adl_e6m` | KMB ADL Enviro500 MMC E6M | 6x2 (mid) | Also listed as truck prototype |
| Scania | `adl_atenu` | KMB ADL Enviro500 MMC ATENU | 6x2 (mid) | |
| Scania | `lwb_9500` | LWB ADL Enviro500 MMC 9500 | 6x2 (mid) | Airport luggage variant |
| Scania | `adl_atee` | KMB ADL Enviro500 ATEE | 6x2 (mid) | 1 missing OMSI texture placeholder |
| Scania | `adl_ate` | KMB Dennis/ADL Enviro500 ATE (ZF 5HP602C) | 6x2 (mid) | |
| Scania | `adl_ate_voith` | KMB Dennis/ADL Enviro500 ATE (Voith DIWA864.3E) | 6x2 (mid) | |
| Scania | `lwb_e500` | LWB ADL Enviro500 MKII 804 | 6x2 (mid) | Airport-series variant; 1 missing texture placeholder |
| Scania | `lwb_801` | LWB Dennis/ADL Enviro500 801 (Voith DIWA864.5) | 6x2 (mid) | |
| Scania | `nwst_e500` | NWFB/CTB ADL Enviro500 5518 | 6x2 (mid) | |
| Scania | `nwst_26` | NWFB/CTB ADL Enviro500 26 | 6x2 (mid) | |
| Scania | `ctb_4000` | NWFB ADL Enviro500 11.3M 4000 | 6x2 (mid) | 11.27 m short double-decker |
| Scania | `ctb_8208` | Citybus ADL Enviro500 12.0M 8208 | 6x2 (mid) | Citybus yellow livery |
| Scania | `dennis_ads` | KMB Dennis Dragon 9.9M ADS | 6x2 (rear) | Retired classic; provisional engine rating |
| Scania | `scania_asb` | KMB Scania K230UB ASB (Hanover) | 4x2 | Single-decker; 1 missing texture placeholder |
| Scania | `scania_asc` | KMB Scania K230UB ASC1 | 4x2 | Source mesh has 4 wheels (2 axles); 2 missing texture placeholders |
| Scania | `adl_aau` | KMB ADL Enviro200 AAU | 4x2 | Combined rear wheel mesh; 2 missing texture placeholders |
| Volvo | `volvo_v6b` | KMB Volvo B8L Wright V6B | 6x2 (mid) | |
| Volvo | `volvo_v6b_lug` | KMB Volvo B8L Wright Luggage V6B_LUG | 6x2 (mid) | Luggage-rack variant |
| Volvo | `volvo_v6x111` | KMB Volvo B8L Wright 12.8M V6X_111 | 6x2 (rear) | 12.86 m |
| Volvo | `volvo_v6b204` | KMB Volvo B8L MCV 12.0M V6B204 | 6x2 (rear) | 11.97 m Euro 6 MCV body |
| Volvo | `volvo_v6x` | KMB Volvo B8L MCV V6X183 | 6x2 (rear) | 12.77 m; auto-split oversized mesh piece; outlier `P1.o3d` excluded |
| Volvo | `volvo_avbwu` | KMB Volvo B9TL Wright AVBWU291 | 6x2 (rear) | Excluded `invisible.o3d` dimmer helper |
| Volvo | `volvo_avbwl1` | KMB Volvo B9TL Wright AVBWL1 | 6x2 (mid) | Verified dual-tyre mid axle |
| Volvo | `volvo_avbw1` | KMB Volvo B9TL Wright MkI AVBW1 | 6x2 (rear) | |
| Volvo | `volvo_3avbwu1` | KMB Volvo B9TL Wright 12.8M 3AVBWU1 | 6x2 (rear) | 12.81 m high-capacity double-decker |
| Volvo | `volvo_avw2` | KMB Volvo B10TL Super Olympian Wright AVW2 | 6x2 (rear) | Retired classic |
| Volvo | `volvo_va56` | NWFB Volvo Olympian VA56 | 6x2 (rear) | Retired classic; 1 missing texture placeholder |
| Volvo | `ctb_9041` | Citybus Volvo Olympian 9041 | 6x2 (rear) | Retired classic; 1 missing texture placeholder |
| MAN | `neoplan_ap21` | KMB Neoplan Centroliner N4426 AP21 | 6x2 (mid) | Retired classic; provisional engine/mass |
| MAN | `ctb_6001` | NWFB/CTB Neoplan Centroliner N4426 6001 | 6x2 (mid) | Provisional engine/mass |
| MAN | `youngman_1830` | CTB YoungMan JNP6120GR #1830 | 4x2 | Axle Y/Z snapped symmetric; provisional mass |
| MAN | `youngman_2601` | CTB YoungMan JNP6120GR #2601 | 4x2 | Provisional mass |
| MAN | `youngman_122` | CTB YoungMan JNP6122UC | 4x2 | 3.50 m roof height; provisional engine/mass |
| MAN | `byd_kmb` | KMB BYD K9R/B12A Electric | 4x2 | AI-source body/interior prototype; provisional eye & EV approx drive |
| MAN | `byd_lwb` | LWB BYD K9R/B12A Electric | 4x2 | AI-source body/interior prototype; provisional eye & EV approx drive |
| MAN | `coaster_s7_gmb` | Toyota Coaster Series 7 GMB (19-seat) | 4x2 | Model-only source prototype; provisional eye & physics |
| MAN | `coaster_s7_rmb` | Toyota Coaster Series 7 RMB (19-seat) | 4x2 | Model-only source prototype; provisional eye & physics |
| MAN | `coaster_s6_gmb` | Toyota Coaster Series 6 GMB (16-seat) | 4x2 | Model-only source prototype; provisional eye & physics |
| MAN | `coaster_s5_gmb` | Toyota Coaster Series 5 GMB (16-seat) | 4x2 | Model-only source prototype; provisional eye & physics |
| MAN | `coaster_s3_gmb` | Toyota Coaster Series 3 GMB (16-seat) | 4x2 | Model-only source prototype; provisional eye & physics |

## Companion pack: `HK_Legends_ETS2_v0.1.scs` (`0.1.0`)

Packaged separately (`34` AI-source models, `3,208` files, `77.2 MB`, `837` DDS
textures, `0` compiler errors, `0` cross-mod unit collisions with the main
40-bus pack; installed locally, **in-game ETS2 testing pending**). Together both
mods provide **74 distinct Hong Kong buses and minibuses** across Scania, Volvo
and MAN Coach Mode dealers:

- **NLB & KMB Enviro400**: `AI_NLB_E400_FL`, `ATSE_AI`
- **KMB Enviro500 Hybrid & E6X/UE6X 12.8M**: `E50H_AI`, `E6X_AI`, `E6T1_AI`, `3ATENU_FL_AI`, `UE6X_AI`, `15XX`, `25XX`, `55XX`, `95XX_AI`, `AAS_AI`
- **Citybus / NWFB**: `63XX`, `800X_AI`, `83XX_AI`, `NWFB 55XX_AI`
- **Dennis Trident (ALX500 & Duple Metsec)**: `CTB_22XX1_AI`, `3ASVE2_AI`, `ATR_AI`, `ATS_AI`, `ASV_AI`, `5001_AI`
- **Volgren & Neoplan/MAN**: `3ASVE3_AI`, `AVD1_AI`, `KMB_AMN1`, `KMB_AP2`, `CTB_2500_AI`
- **Volvo Olympian**: `KMB_3AV_D10A_AI`, `KMB_AV_D10A_AI`, `KMB_S3V_AI`, `CTB_4xx_AI`, `CTB_5xx_AI`, `CTB_6xx_AI`, `NWFB_VA_AI`

Next wave candidates in `build_legends_pack.py`: remaining AI/Coaster heritage
and operator variants (`ATENU_FL_AI_Red`, `3ATENU_FL_AI_Red`, `E6T2_AI`,
`3ASVP_AI`, `CTB_22XX2_AI`, `NWFB_VA_RS_AI`, `KMB_3AV_CT/DT/TD`, `KMB_AP3`,
`5041/5061/5090`, Coaster `AMS` / `Red S3–S6` / `S5LS` / `S6DL` / `Blank S7`).

## Still not locally installed

Real-life Hong Kong families without local OMSI 2 meshes (such as newer BYD
B12D double-deckers, Enviro500EV, MCW Metrobus, Leyland Olympian, Yutong/Higer
cross-boundary coaches) require licensed 3D sources or custom Blender modeling.
See the [build guide](README.md) to generate the local inventory.

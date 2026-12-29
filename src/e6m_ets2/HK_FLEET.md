# Hong Kong bus conversion coverage

The conversion queue covers player vehicles across Hong Kong operators. Source
packages and game models stay local. Version `0.7.0` packages **40 distinct
Hong Kong Coach Mode models** (plus the original E6M truck prototype) compiled
from the 15 installed drivable Hong Kong OMSI 2 bus packages, `AI_KMB_BYD`, and
`Toyota_Coaster_*`. All 40 pass offline compilation and `validate_e6m_defs.py`
preflight (`18,453` files, `5,060` DDS textures, `rhd_lht_realism_checks: passed`,
`0` errors, only `1` genuinely absent source texture `Photo02.png` on `scania_asc`,
max collision width clamped to `2.58 m` / Coaster `2.15 m`); **in-game ETS2
verification is still pending**.

## Packaged in ETS2 Coach Mode (`0.7.0`)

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

## Companion pack: `HK_Legends_ETS2_v0.1.scs` (`0.4.0`)

Packaged separately (`101` AI-source, Coaster and heritage models across Scania
`52`, Volvo `35`, MAN `14`; `12,044` files, `490.1 MB`, `1,314` `.sii` files,
`3,157` DDS textures, `0` compiler errors, `0` cross-mod unit collisions with the
main pack, `rhd_lht_realism_checks: passed`, only `2` absent source textures left
after sibling recovery; installed locally, **in-game ETS2 testing pending**). Together
with the main pack and `HK_Variants_ETS2_v0.1.scs` below, all three packs
provide **163 distinct Hong Kong buses and minibuses** covering
**KMB, CTB, NWFB, LWB, NLB, MTR Bus, GMB, RMB, AMS, and School/Private**:

- **MTR Bus**: `MTR_1`, `MTR_2`
- **Scania K310UD Double-Decker & K230UB**: `ASUD_AI`, `ASC2_AI`
- **NLB & KMB Enviro400**: `AI_NLB_E400_FL`, `ATSE_AI`
- **KMB Enviro500 Hybrid, Euro5, Short & MMC 12.8M**: `E50H_AI`, `ATEU_LH`, `AEE_AI`, `AES`, `E5S_AI`, `E6X_AI`, `E6X144_AI`, `E6X_AI_LimitedOrg`, `E6T1_AI`, `E6T2_AI`, `E6M_AI`, `E6M126_AI`, `ATENU_FL_AI_Red`, `3ATENU_FL_AI`, `3ATENU_FL_AI_Red`, `UE6X_AI`, `UE6X1-9`, `15XX`, `25XX`, `55XX`, `65XX_AI`, `95XX_AI`, `AAS_AI`
- **LWB / Citybus / NWFB Enviro500**: `ATE_LWB`, `ATEU_LWB`, `AVBE_LWB`, `63XX`, `800X_AI`, `83XX_AI`, `5542`, `8110`, `NWFB 55XX_AI`
- **KMB/LWB/NWS Volvo B8L & B9TL**: `AVBE_LH`, `MCV_V6B_AI`, `AVBML1/2_AI`, `MCV_UV6X`, `Wright_UV6X_AI`, `V6X112_AI`, `V6B_F18/F20_AI`, `V6P`, `V6XP`, `AV6X`, `3XX_AI`, `45XX_AI`, `95XX_AI`, Red `AVBWU`/`3AVBWU`
- **Dennis Trident (ALX500 & Duple Metsec)**: `CTB_22XX1/2_AI`, `3ASVE2_AI`, `3ASVP_AI`, `ATR_AI`, `ATS_AI`, `ATS_ZF_AI`, `ASV_AI`, `5001/5041/5061/5090_AI`
- **Volgren & Neoplan/MAN**: `3ASVE3_AI`, `AVD1_AI`, `KMB_AMN1/2`, `KMB_AP2/3`, `CTB_2500_AI`
- **Volvo Olympian**: `KMB_3AV_D10A/CT/DT/TD_AI`, `KMB_AV_D10A/TD_AI`, `KMB_S3V_AI`, `CTB_4xx/5xx/6xx/6xx_LV_AI`, `NWFB_VA/RS_AI`
- **Toyota Coaster Minibus extras**: School/Blank S7, `AMS` S6/S7, Red S3/S5/S6, Long S5LS, Electric-door S6DL & White S6DL
- **High-detail heritage / livery player-grade models** (exact steering-wheel eye): `5550_CMB` (CMB heritage), `5518_Farewell` (NWFB farewell), `ATEE_Ex_LWB` (KMB ex-LWB), `Dennis_Dragon_ADS_NPHxMB`, `AVBWU1`

## Companion pack: `HK_Variants_ETS2_v0.1.scs` (`0.2.0`)

Packaged separately (`22` extra Hong Kong door, livery, and sub-variant models
across Scania `15`, Volvo `5`, MAN `2`; `11,953` files, `1,192.0 MB`, `287`
`.sii` files, `3,270` DDS textures, `0` compiler errors, `0` cross-mod unit
collisions with the main and legends packs, `rhd_lht_realism_checks: passed`, only
`2` absent source textures left after sibling recovery; built by
`build_legends_pack.py --pack variants`, installed locally, **in-game ETS2
testing pending**):

- **ADL Enviro500 / MMC variants**: `e6m_grey` (KMB E6M Grey/White), `atenu_v` (KMB ATENU Voith), `atee_1_5` (KMB ATEE 1-5), `lwb_805` (LWB MKII 805), `nwst_317` (NWFB/CTB 317-321), `nwst_4020` (NWFB 11.3M Deans Doors), `nwst_4023` (NWFB 11.3M Ventura Doors), `nwst_5500` (NWFB 5500), `ctb_5518_fw` (Citybus 5518 Farewell), `ctb_8100_lv` (Citybus 8100 LV), `ctb_8128` (Citybus 8128-8204)
- **Single-decker & Neoplan / YoungMan variants**: `aau_os` (KMB Enviro200 AAU OS Display), `asb_gorba` (KMB Scania K230UB ASB Gorba), `asc9` (KMB Scania K230UB ASC9), `ctb_6001_07` (NWFB/CTB Neoplan Centroliner 6001 2007), `ym_1830_ld` (CTB YoungMan #1830 Loud)
- **Volvo B8L / B9TL & AI variants**: `v6b_white` (KMB B8L V6B White), `v6b_xl6027` (KMB B8L XL6027), `avbw59` (KMB B9TL AVBW59), `avbwu669` (KMB B9TL AVBWU669), `alx_3asve3` (KMB Trident ALX500 3ASVE3, AI-source), `b8l_v6x1` (KMB B8L 12.8M V6X1, AI-source)

## Still not locally installed

All 15 installed drivable Hong Kong OMSI 2 bus packages are covered (`bus_inventory.json`
also lists duplicate/legacy AI or model folders such as `AI_KMB_SCANIAASU`,
`AI_KMB_V6X`, `AI_KMB_Volvo_V6B`, `AI_KMB_Volvo_Wright`, `AI_NWFB_VOLVO_VA`, and
`Toyota_Coaster_Series3-6_HK2`, whose bus families are already represented in the
163-model fleet). Real-life Hong Kong families without local OMSI 2 meshes (such as newer BYD
B12D double-deckers, Enviro500EV, MCW Metrobus, Leyland Olympian, Yutong/Higer
cross-boundary coaches) require licensed 3D sources or custom Blender modeling.
See the [build guide](README.md) to generate the local inventory.

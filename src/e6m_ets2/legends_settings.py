"""Companion Hong Kong Legends pack (101 AI-source, Coaster, and heritage HK bus models).

Kept in a separate SCS mod archive (HK_Legends_ETS2_v0.1.scs) so the main
40-bus pack and HK Variants pack stay separate and all three mods can be enabled
independently or together in ETS2 Coach Mode.
"""

LEGENDS_VERSION = '0.3.0'
LEGENDS_MODNAME = 'HK_Legends_ETS2_v0.1.scs'
LEGENDS_MOUNT = 'hk_legends'

# Each entry: key -> (relative .bus/.cfg path under OMSI Vehicles, make, series, dealer, doors, capacity, kerb_kg, engine_spec, trans_spec)
_CURVE_GENERIC = ((300, 0.25), (700, 0.65), (1100, 0.96), (1300, 1.0), (1500, 1.0),
                  (1750, 0.88), (2000, 0.76), (2200, 0.5), (2350, 0.0))
_RATIOS_ZF6 = (3.364, 1.909, 1.421, 1.0, 0.72, 0.615)
_RATIOS_ZF5 = (3.43, 1.92, 1.42, 1.0, 0.83)
_RATIOS_ZF4 = (3.43, 2.01, 1.42, 1.0)
_RATIOS_VOITH4 = (5.05, 1.36, 1.0, 0.73)

_ENG_ISL = {'id': 'isl89', 'name': 'Cummins ISL8.9E5/E6 340 (AI legend)', 'info': ('340 hp (250 kW)', '1500 Nm (provisional)'),
            'torque': 1500, 'volume': 8.9, 'rpm_idle': 650, 'rpm_limit': 2350, 'curve': _CURVE_GENERIC}
_ENG_HYB = {'id': 'hyb340', 'name': 'Cummins ISB6.7 + Hybrid (provisional)', 'info': ('340 hp equiv', '1450 Nm (provisional)'),
            'torque': 1450, 'volume': 6.7, 'rpm_idle': 600, 'rpm_limit': 2350, 'curve': _CURVE_GENERIC}
_ENG_ISB = {'id': 'isb250', 'name': 'Cummins ISB6.7 250 (provisional)', 'info': ('250 hp (184 kW)', '1000 Nm (provisional)'),
            'torque': 1000, 'volume': 6.7, 'rpm_idle': 650, 'rpm_limit': 2400, 'curve': _CURVE_GENERIC}
_ENG_M11 = {'id': 'm11', 'name': 'Cummins M11-305E (provisional)', 'info': ('305 hp (224 kW)', '1250 Nm (provisional)'),
            'torque': 1250, 'volume': 10.8, 'rpm_idle': 600, 'rpm_limit': 2300, 'curve': _CURVE_GENERIC}
_ENG_D10A = {'id': 'd10a', 'name': 'Volvo D10A-245/285 (provisional)', 'info': ('245-285 hp', '1150 Nm (provisional)'),
             'torque': 1150, 'volume': 9.6, 'rpm_idle': 600, 'rpm_limit': 2300, 'curve': _CURVE_GENERIC}
_ENG_MAN = {'id': 'd2866', 'name': 'MAN D2866 LOH (provisional)', 'info': ('310 hp (228 kW)', '1250 Nm (provisional)'),
            'torque': 1250, 'volume': 12.0, 'rpm_idle': 600, 'rpm_limit': 2300, 'curve': _CURVE_GENERIC}

_ENG_VOL = {'id': 'd9b', 'name': 'Volvo D9B/D8K (provisional)', 'info': ('310-350 hp', '1350 Nm (provisional)'),
            'torque': 1350, 'volume': 9.4, 'rpm_idle': 600, 'rpm_limit': 2350, 'curve': _CURVE_GENERIC}
_ENG_SCA = {'id': 'dc9', 'name': 'Scania DC9 310 (provisional)', 'info': ('310 hp (228 kW)', '1550 Nm (provisional)'),
            'torque': 1550, 'volume': 8.9, 'rpm_idle': 600, 'rpm_limit': 2300, 'curve': _CURVE_GENERIC}
_ENG_HINO = {'id': 'n04c', 'name': 'Hino N04C 4.0L (provisional)', 'info': ('150 hp (110 kW)', '420 Nm (provisional)'),
             'torque': 420, 'volume': 4.0, 'rpm_idle': 700, 'rpm_limit': 3000, 'curve': _CURVE_GENERIC}
_TRN_ZF6 = {'id': 'zf6', 'name': 'ZF EcoLife 6-speed auto', 'diff_ratio': 5.73, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)}
_TRN_ZF5 = {'id': 'zf5', 'name': 'ZF 5HP 5-speed auto', 'diff_ratio': 5.30, 'ratios_forward': _RATIOS_ZF5, 'ratios_reverse': (-4.84,)}
_TRN_ZF4 = {'id': 'zf4', 'name': 'ZF 4HP 4-speed auto', 'diff_ratio': 5.12, 'ratios_forward': _RATIOS_ZF4, 'ratios_reverse': (-4.84,)}
_TRN_VOITH4 = {'id': 'voith4', 'name': 'Voith DIWA 4-speed auto', 'diff_ratio': 5.38, 'ratios_forward': _RATIOS_VOITH4, 'ratios_reverse': (-4.8,)}
_TRN_AUTO5 = {'id': 'auto5', 'name': '5-speed automatic (provisional)', 'diff_ratio': 4.6, 'ratios_forward': (4.5, 2.5, 1.5, 1.0, 0.75), 'ratios_reverse': (-4.5,)}

LEGENDS_BUSES = {
    # Enviro400 (previously missing!)
    'nlb_e400': {'src': 'AI_NLB_DENNIS_FL/AI_NLB_E400_FL.bus', 'make': 'ADL', 'series': 'Enviro400 Facelift (NLB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 68, 'mass': 11800, 'eng': _ENG_ISB, 'trn': _TRN_VOITH4},
    'kmb_atse': {'src': 'AI_LWB_DENNIS_UE6X/ATSE_AI.bus', 'make': 'ADL', 'series': 'Enviro400 ATSE (KMB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 68, 'mass': 11800, 'eng': _ENG_ISB, 'trn': _TRN_VOITH4},
    # Hybrid & E6X/UE6X/12.8M Enviro500 MMC
    'kmb_e50h': {'src': 'AI_LWB_DENNIS_UE6X/E50H_AI.bus', 'make': 'ADL', 'series': 'Enviro500 Hybrid E50H (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15200, 'eng': _ENG_HYB, 'trn': _TRN_ZF6},
    'kmb_e6x': {'src': 'AI_LWB_DENNIS_UE6X/E6X_AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M E6X (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 92, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_e6t1': {'src': 'AI_LWB_DENNIS_UE6X/E6T1_AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M E6T1 (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 92, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_3atenu_fl': {'src': 'AI_LWB_DENNIS_UE6X/3ATENU_FL_AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M 3ATENU FL (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 92, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_aas': {'src': 'AI_LWB_DENNIS_UE6X/AAS_AI.bus', 'make': 'ADL', 'series': 'Enviro200 Dart AAS (KMB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 52, 'mass': 10600, 'eng': _ENG_ISB, 'trn': _TRN_VOITH4},
    'lwb_ue6x': {'src': 'AI_LWB_DENNIS_UE6X/UE6X_AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M UE6X (LWB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 84, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'lwb_15xx': {'src': 'AI_LWB_DENNIS_UE6X/15XX.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M 15XX (LWB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 84, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'lwb_25xx': {'src': 'AI_LWB_DENNIS_UE6X/25XX.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M 25XX (LWB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 84, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'lwb_55xx': {'src': 'AI_LWB_DENNIS_UE6X/55XX.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.0M 55XX (LWB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'lwb_95xx': {'src': 'AI_LWB_DENNIS_UE6X/95XX_AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 95XX (LWB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    # Citybus / NWFB
    'ctb_63xx': {'src': 'AI_CTB_DENNIS/63XX.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M 63XX (Citybus, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 92, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'ctb_800x': {'src': 'AI_CTB_DENNIS/800X_AI.bus', 'make': 'ADL', 'series': 'Enviro500 Cityflyer 800X (Citybus, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 78, 'mass': 15600, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'ctb_83xx': {'src': 'AI_CTB_DENNIS/83XX_AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 83XX (Citybus, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15600, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'nwfb_55xx': {'src': 'AI_NWFB_DENNIS/55XX_AI.bus', 'make': 'ADL', 'series': 'Enviro500 55XX (NWFB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    # Dennis Trident (ALX500 & Duple Metsec)
    'ctb_22xx': {'src': 'AI_DUPLE_TRIDENT/CTB_22XX1_AI.bus', 'make': 'Dennis', 'series': 'Trident Duple Metsec 22XX (Citybus, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 78, 'mass': 14200, 'eng': _ENG_M11, 'trn': _TRN_ZF5},
    'kmb_3asv': {'src': 'AI_KMB_ALX500/3ASVE2_AI.bus', 'make': 'Dennis', 'series': 'Trident ALX500 3ASV (KMB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_M11, 'trn': _TRN_ZF5},
    'kmb_atr': {'src': 'AI_KMB_ALX500/ATR_AI.bus', 'make': 'Dennis', 'series': 'Trident ALX500 ATR (KMB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_M11, 'trn': _TRN_ZF5},
    'kmb_ats': {'src': 'AI_KMB_ALX500/ATS_AI.bus', 'make': 'Dennis', 'series': 'Trident ALX500 10.6M ATS (KMB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 72, 'mass': 13600, 'eng': _ENG_M11, 'trn': _TRN_VOITH4},
    'kmb_asv': {'src': 'AI_KMB_ALX500/ASV_AI.bus', 'make': 'Volvo', 'series': 'Super Olympian ALX500 10.6M ASV (KMB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 72, 'mass': 13800, 'eng': _ENG_D10A, 'trn': _TRN_ZF5},
    'nws_5001': {'src': 'AI_NWS_ALX500/5001_AI.bus', 'make': 'Dennis', 'series': 'Trident ALX500 5001 (NWFB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_M11, 'trn': _TRN_ZF5},
    # Volgren
    'kmb_volgren_3asv': {'src': 'AI_KMB_VOLGREN/3ASVE3_AI.bus', 'make': 'Volvo', 'series': 'Super Olympian Volgren 3ASV (KMB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 80, 'mass': 14600, 'eng': _ENG_D10A, 'trn': _TRN_ZF5},
    'kmb_avd1': {'src': 'AI_KMB_VOLGREN/AVD1_AI.bus', 'make': 'Volvo', 'series': 'B9TL Volgren AVD1 (KMB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 80, 'mass': 14800, 'eng': _ENG_D10A, 'trn': _TRN_ZF5},
    # Neoplan / MAN 24.310
    'kmb_amn1': {'src': 'AI_KMB_NEOMAN/KMB_AMN1.bus', 'make': 'MAN', 'series': '24.310 AMN1 (KMB, AI-source)', 'dealer': 'man', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_MAN, 'trn': _TRN_ZF5},
    'kmb_ap2': {'src': 'AI_KMB_NEOMAN/KMB_AP2.bus', 'make': 'Neoplan', 'series': 'Centroliner N4426 AP2 (KMB, AI-source)', 'dealer': 'man', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_MAN, 'trn': _TRN_ZF5},
    'ctb_man2500': {'src': 'AI_CTB_MAN_2500/CTB_2500_AI.bus', 'make': 'MAN', 'series': '24.310 2500 (Citybus, AI-source)', 'dealer': 'man', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_MAN, 'trn': _TRN_ZF5},
    # Volvo Olympian
    'kmb_3av': {'src': 'AI_KMB_VOLVO_OLYMPIAN/KMB_3AV_D10A_AI.bus', 'make': 'Volvo', 'series': 'Olympian 12M 3AV (KMB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    'kmb_av': {'src': 'AI_KMB_VOLVO_OLYMPIAN/KMB_AV_D10A_AI.bus', 'make': 'Volvo', 'series': 'Olympian 11M AV (KMB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 76, 'mass': 14000, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    'kmb_s3v': {'src': 'AI_KMB_VOLVO_OLYMPIAN/KMB_S3V_AI.bus', 'make': 'Volvo', 'series': 'Olympian Non-AC S3V (KMB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 80, 'mass': 13800, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    'ctb_4xx': {'src': 'AI_CTB_VOLVO_4XX/CTB_4xx_AI.bus', 'make': 'Volvo', 'series': 'Olympian 4XX (Citybus, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 78, 'mass': 14200, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    'ctb_5xx': {'src': 'AI_CTB_VOLVO_5XX/CTB_5xx_AI.bus', 'make': 'Volvo', 'series': 'Olympian 5XX (Citybus, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 78, 'mass': 14200, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    'ctb_6xx': {'src': 'AI_CTB_VOLVO_6XX/CTB_6xx_AI.bus', 'make': 'Volvo', 'series': 'Olympian 6XX (Citybus, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 78, 'mass': 14200, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    'nwfb_va_ai': {'src': 'AI_NWFB_VOLVO_OLYMPIAN/NWFB_VA_AI.bus', 'make': 'Volvo', 'series': 'Olympian VA (NWFB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 78, 'mass': 14200, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    # Wave 3: MTR Bus, Scania K310UD DD, AVBE, ATEU, B8L Red/LWB, NWS Wright, remaining Trident/Olympian/Coaster
    'mtr_1': {'src': 'AI_KMB_Enviro500/MTR_1.bus', 'make': 'ADL', 'series': 'Enviro500 8XX (MTR Bus, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'mtr_2': {'src': 'AI_KMB_Enviro500/MTR_2.bus', 'make': 'ADL', 'series': 'Enviro500 8XX v2 (MTR Bus, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_asud': {'src': 'AI_KMB_SCANIA/ASUD_AI.bus', 'make': 'Scania', 'series': 'K310UD Double-Decker ASUD (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15400, 'eng': _ENG_SCA, 'trn': _TRN_ZF6},
    'kmb_avbe': {'src': 'AI_KMB_Enviro500/AVBE_LH.bus', 'make': 'Volvo', 'series': 'B9TL Enviro500 AVBE (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 15200, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_ateu': {'src': 'AI_KMB_Enviro500/ATEU_LH.bus', 'make': 'ADL', 'series': 'Enviro500 Euro5 ATEU (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15700, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_avbml1': {'src': 'AI_KMB_Volvo_B8L/AVBML1_AI.bus', 'make': 'Volvo', 'series': 'B8L 12.8M AVBML1 (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 90, 'mass': 16000, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'lwb_mcv_uv6x': {'src': 'AI_KMB_Volvo_B8L/MCV_UV6X.bus', 'make': 'Volvo', 'series': 'B8L MCV 12.8M UV6X (LWB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 84, 'mass': 16000, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'lwb_wright_uv6x': {'src': 'AI_KMB_Volvo_B8L/Wright_UV6X_AI.bus', 'make': 'Volvo', 'series': 'B8L Wright 12.8M UV6X (LWB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 84, 'mass': 16000, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_v6p': {'src': 'AI_KMB_Volvo_B8L/Wright_V6P_AI.bus', 'make': 'Volvo', 'series': 'B8L Wright V6P (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_v6xp': {'src': 'AI_KMB_Volvo_B8L/Wright_V6XP_AI.bus', 'make': 'Volvo', 'series': 'B8L Wright 12.8M V6XP (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 90, 'mass': 16000, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_av6x': {'src': 'AI_KMB_Volvo_B8L/Wright_AV6X_AI.bus', 'make': 'Volvo', 'series': 'B8L Wright 12.8M AV6X (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 90, 'mass': 16000, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'nws_3xx': {'src': 'AI_NWS_Volvo_Wright/3XX_AI.bus', 'make': 'Volvo', 'series': 'B9TL Wright 3XX (Citybus, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 15000, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'nws_45xx': {'src': 'AI_NWS_Volvo_Wright/45XX_AI.bus', 'make': 'Volvo', 'series': 'B9TL Wright 45XX (NWFB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 15000, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'nws_95xx': {'src': 'AI_NWS_Volvo_Wright/95XX_AI.bus', 'make': 'Volvo', 'series': 'B9TL Wright 95XX (Citybus, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 15000, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_avbwu_red': {'src': 'AI_KMB_Volvo_AVBWU_Red/AVBWU_Hanover_Orange.bus', 'make': 'Volvo', 'series': 'B9TL Wright Red AVBWU (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 14800, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_avbwu_lred': {'src': 'AI_KMB_Volvo_AVBWU_Long/AVBWU_Hanover_Orange_Red.bus', 'make': 'Volvo', 'series': 'B9TL Wright 12.8M Red 3AVBWU (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 90, 'mass': 16200, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_atenu_red': {'src': 'AI_LWB_DENNIS_UE6X/ATENU_FL_AI_Red.bus', 'make': 'ADL', 'series': 'Enviro500 MMC Red ATENU FL (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_3atenu_red': {'src': 'AI_LWB_DENNIS_UE6X/3ATENU_FL_AI_Red.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M Red 3ATENU (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 92, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_e6t2': {'src': 'AI_LWB_DENNIS_UE6X/E6T2_AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M E6T2 (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 92, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_e6m_ai': {'src': 'AI_LWB_DENNIS_UE6X/E6M_AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC E6M (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'nwfb_e500_5542': {'src': 'AI_NWS_Enviro500/5542.bus', 'make': 'ADL', 'series': 'Enviro500 5542 (NWFB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'ctb_e500_8110': {'src': 'AI_NWS_Enviro500/8110.bus', 'make': 'ADL', 'series': 'Enviro500 8110 (Citybus, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_3asvp': {'src': 'AI_KMB_ALX500/3ASVP_AI.bus', 'make': 'Dennis', 'series': 'Trident ALX500 3ASVP (KMB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_M11, 'trn': _TRN_ZF5},
    'kmb_ats_zf': {'src': 'AI_KMB_ALX500/ATS_ZF_AI.bus', 'make': 'Dennis', 'series': 'Trident ALX500 10.6M ATS ZF (KMB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 72, 'mass': 13600, 'eng': _ENG_M11, 'trn': _TRN_ZF5},
    'nws_5041': {'src': 'AI_NWS_ALX500/5041_AI.bus', 'make': 'Dennis', 'series': 'Trident ALX500 5041 (NWFB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_M11, 'trn': _TRN_ZF5},
    'nws_5061': {'src': 'AI_NWS_ALX500/5061_AI.bus', 'make': 'Dennis', 'series': 'Trident ALX500 5061 (NWFB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_M11, 'trn': _TRN_ZF5},
    'nws_5090': {'src': 'AI_NWS_ALX500/5090_AI.bus', 'make': 'Dennis', 'series': 'Trident ALX500 5090 (NWFB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_M11, 'trn': _TRN_ZF5},
    'ctb_22xx2': {'src': 'AI_DUPLE_TRIDENT/CTB_22XX2_AI.bus', 'make': 'Dennis', 'series': 'Trident Duple Metsec 22XX v2 (Citybus, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 78, 'mass': 14200, 'eng': _ENG_M11, 'trn': _TRN_ZF5},
    'kmb_amn2': {'src': 'AI_KMB_NEOMAN/KMB_AMN2.bus', 'make': 'MAN', 'series': '24.310 AMN2 (KMB, AI-source)', 'dealer': 'man', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_MAN, 'trn': _TRN_ZF5},
    'kmb_ap3': {'src': 'AI_KMB_NEOMAN/KMB_AP3.bus', 'make': 'Neoplan', 'series': 'Centroliner N4426 AP3 (KMB, AI-source)', 'dealer': 'man', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_MAN, 'trn': _TRN_ZF5},
    'kmb_3av_ct': {'src': 'AI_KMB_VOLVO_OLYMPIAN/KMB_3AV_CT_AI.bus', 'make': 'Volvo', 'series': 'Olympian 12M 3AV CT (KMB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    'kmb_3av_td': {'src': 'AI_KMB_VOLVO_OLYMPIAN/KMB_3AV_TD_AI.bus', 'make': 'Volvo', 'series': 'Olympian 12M 3AV TD (KMB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    'nwfb_va_rs': {'src': 'AI_NWFB_VOLVO_OLYMPIAN/NWFB_VA_RS_AI.bus', 'make': 'Volvo', 'series': 'Olympian VA RS (NWFB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 78, 'mass': 14200, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    'ctb_6xx_lv': {'src': 'AI_CTB_VOLVO_6XX_LV/CTB_6xx_AI.bus', 'make': 'Volvo', 'series': 'Olympian 6XX LV (Citybus, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 78, 'mass': 14200, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    # Coaster AMS, Red S3-S6, School Blank S7, S5LS, S6DL
    'coaster_s7_blk': {'src': 'Toyota_Coaster_Series7_HK/model/model_Van_Blank_Series7.cfg', 'make': 'Toyota', 'series': 'Coaster Series 7 School/Private (prototype)', 'dealer': 'man', 'doors': 1, 'cap': 19, 'mass': 3690, 'eng': _ENG_HINO, 'trn': _TRN_AUTO5},
    'coaster_s7_ams': {'src': 'Toyota_Coaster_Series7_HK_AMS/model/model_Van_Green_Series7.cfg', 'make': 'Toyota', 'series': 'Coaster Series 7 AMS GMB (prototype)', 'dealer': 'man', 'doors': 1, 'cap': 19, 'mass': 3690, 'eng': _ENG_HINO, 'trn': _TRN_AUTO5},
    'coaster_s6_red': {'src': 'Toyota_Coaster_Series3-6_HK_Red/model/model_Van_Green_Series6.cfg', 'make': 'Toyota', 'series': 'Coaster Series 6 RMB (prototype)', 'dealer': 'man', 'doors': 1, 'cap': 16, 'mass': 3400, 'eng': _ENG_HINO, 'trn': _TRN_AUTO5},
    'coaster_s5_red': {'src': 'Toyota_Coaster_Series3-6_HK_Red/model/model_Van_Green_Series5.cfg', 'make': 'Toyota', 'series': 'Coaster Series 5 RMB (prototype)', 'dealer': 'man', 'doors': 1, 'cap': 16, 'mass': 3400, 'eng': _ENG_HINO, 'trn': _TRN_AUTO5},
    'coaster_s3_red': {'src': 'Toyota_Coaster_Series3-6_HK_Red/model/model_Van_Green_Series3.cfg', 'make': 'Toyota', 'series': 'Coaster Series 3 RMB (prototype)', 'dealer': 'man', 'doors': 1, 'cap': 16, 'mass': 3300, 'eng': _ENG_HINO, 'trn': _TRN_AUTO5},
    'coaster_s5ls': {'src': 'Toyota_Coaster_Series3-6_HK/model/model_Van_Green_Series5LS.cfg', 'make': 'Toyota', 'series': 'Coaster Series 5LS LWB GMB (prototype)', 'dealer': 'man', 'doors': 1, 'cap': 16, 'mass': 3500, 'eng': _ENG_HINO, 'trn': _TRN_AUTO5},
    'coaster_s6dl': {'src': 'Toyota_Coaster_Series3-6_HK/model/model_Van_Green_Series6DL_ED.cfg', 'make': 'Toyota', 'series': 'Coaster Series 6DL Electric Door GMB (prototype)', 'dealer': 'man', 'doors': 1, 'cap': 16, 'mass': 3450, 'eng': _ENG_HINO, 'trn': _TRN_AUTO5},
    'coaster_s6dlw': {'src': 'Toyota_Coaster_Series3-6_HK/model/model_Van_white_Series6DL_ED.cfg', 'make': 'Toyota', 'series': 'Coaster Series 6DL White (prototype)', 'dealer': 'man', 'doors': 1, 'cap': 16, 'mass': 3450, 'eng': _ENG_HINO, 'trn': _TRN_AUTO5},
    'coaster_s6_ams': {'src': 'Toyota_Coaster_Series3-6_HK_AMS/model/model_Van_Green_Series6.cfg', 'make': 'Toyota', 'series': 'Coaster Series 6 AMS GMB (prototype)', 'dealer': 'man', 'doors': 1, 'cap': 16, 'mass': 3400, 'eng': _ENG_HINO, 'trn': _TRN_AUTO5},
    # Wave 4: remaining distinct AI families + 5 high-detail heritage/livery player-grade buses
    'lwb_65xx': {'src': 'AI_KMB_DENNIS/65XX_AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M 65XX (CTB/LWB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 92, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_aee': {'src': 'AI_KMB_DENNIS/AEE_AI.bus', 'make': 'ADL', 'series': 'Enviro500 AEE (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_aes': {'src': 'AI_KMB_DENNIS/AES.bus', 'make': 'ADL', 'series': 'Enviro500 AES (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_e5s': {'src': 'AI_KMB_DENNIS/E5S_AI.bus', 'make': 'ADL', 'series': 'Enviro500 Short E5S (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 72, 'mass': 14800, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_e6x144': {'src': 'AI_KMB_DENNIS/E6X144_AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M E6X144 (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 92, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_e6m126': {'src': 'AI_KMB_DENNIS/E6M126_AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC E6M126 (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'lwb_ue6x1': {'src': 'AI_KMB_DENNIS/UE6X1-9 AI.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M UE6X 1-9 (LWB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 84, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_e6x_lorg': {'src': 'AI_KMB_DENNIS/E6X_AI_LimitedOrg.bus', 'make': 'ADL', 'series': 'Enviro500 MMC 12.8M E6X Limited (KMB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 92, 'mass': 16200, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_mcv_v6b': {'src': 'AI_KMB_Volvo_B8L/MCV_V6B_AI.bus', 'make': 'Volvo', 'series': 'B8L MCV V6B (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 14200, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_avbml2': {'src': 'AI_KMB_Volvo_B8L/AVBML2_AI.bus', 'make': 'Volvo', 'series': 'B8L AVBML2 (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 90, 'mass': 16000, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_v6x112': {'src': 'AI_KMB_Volvo_B8L/V6X112_AI.bus', 'make': 'Volvo', 'series': 'B8L 12.8M V6X112 (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 90, 'mass': 16000, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_v6b_f18': {'src': 'AI_KMB_Volvo_B8L/Wright_V6B_F18_AI.bus', 'make': 'Volvo', 'series': 'B8L Wright F18 (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_v6b_f20': {'src': 'AI_KMB_Volvo_B8L/Wright_V6B_F20_AI.bus', 'make': 'Volvo', 'series': 'B8L Wright F20 (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_asc2': {'src': 'AI_KMB_SCANIA/ASC2_AI.bus', 'make': 'Scania', 'series': 'K230UB ASC2 (KMB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 58, 'mass': 10200, 'eng': _ENG_SCA, 'trn': _TRN_ZF6},
    'lwb_ate_ai': {'src': 'AI_KMB_Enviro500/ATE_LWB.bus', 'make': 'ADL', 'series': 'Enviro500 ATE (LWB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 78, 'mass': 15700, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'lwb_ateu_ai': {'src': 'AI_KMB_Enviro500/ATEU_LWB.bus', 'make': 'ADL', 'series': 'Enviro500 Euro5 ATEU (LWB, AI-source)', 'dealer': 'scania', 'doors': 3, 'cap': 78, 'mass': 15700, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'lwb_avbe_ai': {'src': 'AI_KMB_Enviro500/AVBE_LWB.bus', 'make': 'Volvo', 'series': 'B9TL Enviro500 AVBE (LWB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 78, 'mass': 15200, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'kmb_3av_dt': {'src': 'AI_KMB_VOLVO_OLYMPIAN/KMB_3AV_DT_AI.bus', 'make': 'Volvo', 'series': 'Olympian 12M 3AV DT (KMB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    'kmb_av_td': {'src': 'AI_KMB_VOLVO_OLYMPIAN/KMB_AV_TD_AI.bus', 'make': 'Volvo', 'series': 'Olympian 11M AV TD (KMB, AI-source)', 'dealer': 'volvo', 'doors': 2, 'cap': 76, 'mass': 14000, 'eng': _ENG_D10A, 'trn': _TRN_ZF4},
    'nwfb_5550_cmb': {'src': 'ADL_Enviro500_NWST_PACK_SLEEPING/5550_CMB.bus', 'make': 'ADL', 'series': 'Enviro500 5550 CMB Heritage (NWFB)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'nwfb_5518_fw': {'src': 'ADL_Enviro500_NWST_PACK_SLEEPING/5518_Farewell.bus', 'make': 'ADL', 'series': 'Enviro500 5518 Farewell (NWFB)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_atee_exlwb': {'src': 'ADL_Enviro500_KMB_ATEE_WV820/ATEE_Ex_LWB.bus', 'make': 'ADL', 'series': 'Enviro500 ATEE Ex-LWB (KMB)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'kmb_ads_mb': {'src': 'Dennis_Dragon 9.9M_KMB_ADS186_235/Dennis_Dragon_ADS186-235_NPHxMB.bus', 'make': 'Dennis', 'series': 'Dragon 9.9M ADS NPHxMB (KMB)', 'dealer': 'scania', 'doors': 2, 'cap': 72, 'mass': 13300, 'eng': _ENG_M11, 'trn': _TRN_VOITH4},
    'kmb_avbwu1': {'src': 'Volvo_Wright_Family_20241225/AVBWU1.bus', 'make': 'Volvo', 'series': 'B9TL Wright AVBWU1 (KMB)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 14800, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
}

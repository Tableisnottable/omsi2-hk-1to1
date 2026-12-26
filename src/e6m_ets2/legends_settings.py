"""Companion Hong Kong Legends pack (34 lightweight AI-source HK bus models).

Kept in a separate SCS mod archive (HK_Legends_ETS2_v0.1.scs) so the main
40-bus pack remains untouched and both mods can be enabled independently or
together in ETS2 Coach Mode.
"""

LEGENDS_VERSION = '0.1.0'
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

_TRN_ZF6 = {'id': 'zf6', 'name': 'ZF EcoLife 6-speed auto', 'diff_ratio': 5.73, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)}
_TRN_ZF5 = {'id': 'zf5', 'name': 'ZF 5HP 5-speed auto', 'diff_ratio': 5.30, 'ratios_forward': _RATIOS_ZF5, 'ratios_reverse': (-4.84,)}
_TRN_ZF4 = {'id': 'zf4', 'name': 'ZF 4HP 4-speed auto', 'diff_ratio': 5.12, 'ratios_forward': _RATIOS_ZF4, 'ratios_reverse': (-4.84,)}
_TRN_VOITH4 = {'id': 'voith4', 'name': 'Voith DIWA 4-speed auto', 'diff_ratio': 5.38, 'ratios_forward': _RATIOS_VOITH4, 'ratios_reverse': (-4.8,)}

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
}

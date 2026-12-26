"""Third companion pack: 22 extra Hong Kong door, livery, and sub-variant buses.

Kept in HK_Variants_ETS2_v0.1.scs so main (40) and legends (101) stay untouched
and all three mods can be enabled independently or together (163 total models).
"""
from legends_settings import _ENG_ISL, _ENG_VOL, _ENG_SCA, _ENG_MAN, _TRN_ZF6, _TRN_ZF5, _TRN_VOITH4

VARIANTS_VERSION = '0.1.0'
VARIANTS_MODNAME = 'HK_Variants_ETS2_v0.1.scs'
VARIANTS_MOUNT = 'hk_variants'

_ENG_ISB67 = {'id': 'isb67', 'name': 'Cummins ISB6.7 (provisional)', 'info': ('220 hp (162 kW)', '850 Nm (provisional)'),
              'torque': 850, 'volume': 6.7, 'rpm_idle': 700, 'rpm_limit': 2400,
              'curve': ((300, 0.25), (700, 0.65), (1100, 0.96), (1300, 1.0), (1500, 1.0), (1750, 0.88), (2000, 0.76), (2200, 0.5), (2350, 0.0))}
_ENG_D0836 = {'id': 'd0836', 'name': 'MAN D0836 LOH (provisional)', 'info': ('290 hp (213 kW)', '1100 Nm (provisional)'),
              'torque': 1100, 'volume': 6.9, 'rpm_idle': 650, 'rpm_limit': 2400,
              'curve': ((300, 0.25), (700, 0.65), (1100, 0.96), (1300, 1.0), (1500, 1.0), (1750, 0.88), (2000, 0.76), (2200, 0.5), (2350, 0.0))}

VARIANTS_BUSES = {
    'e6m_grey': {'src': 'ADL_E500MMC_KMB_E6M/E6M_Grey_White.bus', 'make': 'ADL', 'series': 'Enviro500 MMC E6M Grey/White (KMB)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 14800, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'atenu_v': {'src': 'ADL_E500MMC_KMB_ATENU/ATENU_V.bus', 'make': 'ADL', 'series': 'Enviro500 MMC ATENU (Voith, KMB)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 14800, 'eng': _ENG_ISL, 'trn': _TRN_VOITH4},
    'atee_1_5': {'src': 'ADL_Enviro500_KMB_ATEE_WV820/ATEE1-5.bus', 'make': 'ADL', 'series': 'Enviro500 ATEE 1-5 (KMB)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'lwb_805': {'src': 'ADL_Enviro500_MKII_LWB/805.bus', 'make': 'ADL', 'series': 'Enviro500 MKII 805 (LWB Airport)', 'dealer': 'scania', 'doors': 3, 'cap': 78, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'nwst_317': {'src': 'ADL_Enviro500_NWST_PACK_SLEEPING/317-321.bus', 'make': 'ADL', 'series': 'Enviro500 317-321 (NWFB/CTB)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'nwst_4020': {'src': 'ADL_Enviro500_NWST_PACK_SLEEPING/4020-4022,4026,4028,4030.bus', 'make': 'ADL', 'series': 'Enviro500 11.3M 4020 Deans Doors (NWFB)', 'dealer': 'scania', 'doors': 3, 'cap': 74, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'nwst_4023': {'src': 'ADL_Enviro500_NWST_PACK_SLEEPING/4023-4025,4027,4029,4031-4039.bus', 'make': 'ADL', 'series': 'Enviro500 11.3M 4023 Ventura Doors (NWFB)', 'dealer': 'scania', 'doors': 3, 'cap': 74, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'nwst_5500': {'src': 'ADL_Enviro500_NWST_PACK_SLEEPING/5500.bus', 'make': 'ADL', 'series': 'Enviro500 5500 (NWFB)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'ctb_5518_fw': {'src': 'ADL_Enviro500_NWST_PACK_SLEEPING/5518_Farewell_CTB.bus', 'make': 'ADL', 'series': 'Enviro500 5518 Farewell (Citybus)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'ctb_8100_lv': {'src': 'ADL_Enviro500_NWST_PACK_SLEEPING/8100-8109_LV.bus', 'make': 'ADL', 'series': 'Enviro500 8100 LV (Citybus)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'ctb_8128': {'src': 'ADL_Enviro500_NWST_PACK_SLEEPING/8128-8204.bus', 'make': 'ADL', 'series': 'Enviro500 8128-8204 (Citybus)', 'dealer': 'scania', 'doors': 3, 'cap': 80, 'mass': 15710, 'eng': _ENG_ISL, 'trn': _TRN_ZF6},
    'ctb_6001_07': {'src': 'Neoplan_Centroliner_N4426/6001_2007.bus', 'make': 'Neoplan', 'series': 'Centroliner N4426 6001 2007 (NWFB/CTB)', 'dealer': 'man', 'doors': 3, 'cap': 80, 'mass': 14500, 'eng': _ENG_MAN, 'trn': _TRN_ZF5},
    'v6b_white': {'src': 'Volvo_B8L_V6B/V6B_white.bus', 'make': 'Volvo', 'series': 'B8L Wright V6B White (KMB)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'v6b_xl6027': {'src': 'Volvo_B8L_V6B/V6B_XL6027.bus', 'make': 'Volvo', 'series': 'B8L Wright XL6027 (KMB)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 15500, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'avbw59': {'src': 'Volvo_Wright_Family_20241225/AVBW59.bus', 'make': 'Volvo', 'series': 'B9TL Wright AVBW59 (KMB)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 14800, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'avbwu669': {'src': 'Volvo_Wright_Family_20241225/AVBWU669.bus', 'make': 'Volvo', 'series': 'B9TL Wright AVBWU669 (KMB)', 'dealer': 'volvo', 'doors': 3, 'cap': 80, 'mass': 14800, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
    'aau_os': {'src': 'ADL_E200_KMB_AAU_with_OrangePai/AAU_OS.bus', 'make': 'ADL', 'series': 'Enviro200 AAU OS Display (KMB)', 'dealer': 'scania', 'doors': 2, 'cap': 52, 'mass': 10800, 'eng': _ENG_ISB67, 'trn': _TRN_VOITH4},
    'asb_gorba': {'src': 'Scania_K230UB_KMB_ASB_ASC_4479/ASB_Gorba.bus', 'make': 'Scania', 'series': 'K230UB ASB Gorba (KMB)', 'dealer': 'scania', 'doors': 2, 'cap': 58, 'mass': 10500, 'eng': _ENG_SCA, 'trn': _TRN_ZF6},
    'asc9': {'src': 'Scania_K230UB_KMB_ASB_ASC_4479/ASC9.bus', 'make': 'Scania', 'series': 'K230UB ASC9 (KMB)', 'dealer': 'scania', 'doors': 2, 'cap': 58, 'mass': 10200, 'eng': _ENG_SCA, 'trn': _TRN_ZF6},
    'ym_1830_ld': {'src': 'YoungMan_JNP6120GR_NWS/#1830_loud.bus', 'make': 'YoungMan', 'series': 'JNP6120GR #1830 Loud (CTB)', 'dealer': 'man', 'doors': 2, 'cap': 62, 'mass': 11500, 'eng': _ENG_D0836, 'trn': _TRN_VOITH4},
    'alx_3asve3': {'src': 'AI_KMB_ALX500/3ASVE3_AI.bus', 'make': 'Dennis', 'series': 'Trident ALX500 3ASVE3 (KMB, AI-source)', 'dealer': 'scania', 'doors': 2, 'cap': 80, 'mass': 14500, 'eng': _ENG_ISL, 'trn': _TRN_ZF5},
    'b8l_v6x1': {'src': 'AI_KMB_Volvo_B8L/V6X1_AI.bus', 'make': 'Volvo', 'series': 'B8L 12.8M V6X1 (KMB, AI-source)', 'dealer': 'volvo', 'doors': 3, 'cap': 90, 'mass': 16000, 'eng': _ENG_VOL, 'trn': _TRN_ZF6},
}

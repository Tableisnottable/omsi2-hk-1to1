"""Local build locations; game assets and tool downloads stay outside Git."""
from pathlib import Path
import os

PROJECT = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('E6M_WORKSPACE', PROJECT.parents[1]/'work/e6m_ets2')).resolve()
BUS = Path(os.environ.get('E6M_OMSI_BUS', r'A:\SteamLibrary\steamapps\common\OMSI 2\Vehicles\ADL_E500MMC_KMB_E6M'))
GAME_HOME = Path(os.environ.get('E6M_ETS2_HOME', Path.home()/'Documents/Euro Truck Simulator 2'))
VERSION = '0.6.0'
OMSI_VEHICLES = Path(os.environ.get('E6M_OMSI_VEHICLES', str(BUS.parent)))

COACH_SOURCES = {
    'adl_atenu': 'ADL_E500MMC_KMB_ATENU/ATENU.bus',
    'volvo_v6b': 'Volvo_B8L_V6B/V6B.bus',
    'scania_asb': 'Scania_K230UB_KMB_ASB_ASC_4479/ASB_Hanover.bus',
    'adl_atee': 'ADL_Enviro500_KMB_ATEE_WV820/ATEE_Hanover.bus',
    'adl_ate': 'Dennis_Enviro500_ATE (KU edited ver)/KMB #ATE ZF 5HP602C.bus',
    'lwb_e500': 'ADL_Enviro500_MKII_LWB/804.bus',
    'nwst_e500': 'ADL_Enviro500_NWST_PACK_SLEEPING/5518-5541.bus',
    'volvo_avbwu': 'Volvo_Wright_Family_20241225/AVBWU291.bus',
    'volvo_v6x': 'Volvo_B8L_MCV_V6B_V6X_202505/V6X183.bus',
    'dennis_ads': 'Dennis_Dragon 9.9M_KMB_ADS186_235/Dennis_Dragon_ADS186_235.bus',
    'volvo_va56': 'Volvo_Olympian_NWS_VA56_9041/VA56.bus',
    'neoplan_ap21': 'Neoplan_Centroliner_N4426/AP21.bus',
    'scania_asc': 'Scania_K230UB_KMB_ASB_ASC_4479/ASC1.bus',
    'adl_aau': 'ADL_E200_KMB_AAU_with_OrangePai/AAU.bus',
    'youngman_1830': 'YoungMan_JNP6120GR_NWS/#1830.bus',
    'volvo_avw2': 'Volvo_Wright_Family_20241225/AVW2.bus',
    'volvo_avbw1': 'Volvo_Wright_Family_20241225/AVBW1.bus',
    'volvo_3avbwu1': 'Volvo_Wright_Family_20241225/3AVBWU1.bus',
    'volvo_v6b204': 'Volvo_B8L_MCV_V6B_V6X_202505/V6B204.bus',
    'ctb_6001': 'Neoplan_Centroliner_N4426/6001.bus',
    'ctb_4000': 'ADL_Enviro500_NWST_PACK_SLEEPING/4000-4019.bus',
    'ctb_8208': 'ADL_Enviro500_NWST_PACK_SLEEPING/8208-8319.bus',
    'lwb_801': 'Dennis_Enviro500_ATE (KU edited ver)/LWB #801-803 Voith DIWA864.5.bus',
    'youngman_122': 'YoungMan_JNP6120GR_NWS/JNP6122UC_F.bus',
    'youngman_2601': 'YoungMan_JNP6120GR_NWS/#2601.bus',
    'byd_kmb': 'AI_KMB_BYD/KMB_BYD_AI.bus',
    'byd_lwb': 'AI_KMB_BYD/LWB_BYD_AI.bus',
    'coaster_s7_gmb': 'Toyota_Coaster_Series7_HK/model/model_Van_Green_Series7.cfg',
    'coaster_s7_rmb': 'Toyota_Coaster_Series7_HK/model/model_Van_Red_Series7.cfg',
    'coaster_s6_gmb': 'Toyota_Coaster_Series3-6_HK/model/model_Van_Green_Series6.cfg',
    'coaster_s5_gmb': 'Toyota_Coaster_Series3-6_HK/model/model_Van_Green_Series5.cfg',
    'coaster_s3_gmb': 'Toyota_Coaster_Series3-6_HK/model/model_Van_Green_Series3.cfg',
    'lwb_9500': 'ADL_E500MMC_KMB_ATENU/9500.bus',
    'volvo_v6x111': 'Volvo_B8L_V6B/V6X_111.bus',
    'volvo_v6b_lug': 'Volvo_B8L_V6B/V6B_LUG.bus',
    'ctb_9041': 'Volvo_Olympian_NWS_VA56_9041/9041.bus',
    'adl_ate_voith': 'Dennis_Enviro500_ATE (KU edited ver)/KMB #ATE Voith DIWA864.3E.bus',
    'nwst_26': 'ADL_Enviro500_NWST_PACK_SLEEPING/26.bus',
    'volvo_avbwl1': 'Volvo_Wright_Family_20241225/AVBWL1.bus',
}

_CURVE_D8K = ((0, 0), (550, 650), (900, 1000), (1200, 1400), (1600, 1400),
              (2000, 1200), (2200, 1133), (2600, 300), (2650, 0))
_CURVE_ISL = ((300, 0.2), (700, 0.6), (1200, 1.0), (1400, 1.0), (1600, 0.953333),
              (1700, 0.866667), (1800, 0.82), (2100, 0.757333), (2350, 0.0))
_CURVE_GENERIC = ((300, 0.25), (700, 0.65), (1100, 0.96), (1300, 1.0), (1500, 1.0),
                  (1750, 0.88), (2000, 0.76), (2200, 0.5), (2350, 0.0))

_RATIOS_ZF6 = (3.364, 1.909, 1.421, 1.0, 0.72, 0.615)
_RATIOS_ECOMAT6 = (3.43, 2.01, 1.42, 1.0, 0.83, 0.59)
_RATIOS_ZF5 = (3.43, 1.92, 1.42, 1.0, 0.83)
_RATIOS_ZF4 = (3.43, 2.01, 1.42, 1.0)
_RATIOS_VOITH4 = (5.05, 1.36, 1.0, 0.73)
_RATIOS_VOITH3 = (5.05, 1.36, 1.0)
_RATIOS_EV = (2.8, 1.5, 1.0)
_RATIOS_COASTER = (4.5, 2.5, 1.5, 1.0, 0.75)
_CURVE_EV = ((300, 1.0), (1000, 1.0), (1800, 1.0), (2400, 0.85), (3000, 0.0))

def _norm(points, peak):
    return tuple((rpm, torque / peak) for rpm, torque in points)

# Dealer choices must match extracted ETS2 Coach DLC dealers: scania, volvo, man.
COACH_METADATA = {
    'adl_atenu': {
        'brand': 'adl', 'model': 'atenu', 'make': 'ADL', 'series': 'Enviro500 MMC ATENU',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 80,
        'kerb_weights': (5000, 6600, 3200), 'cog_height': 1.5, 'livery': 'KMB ATENU original livery',
    },
    'volvo_v6b': {
        'brand': 'volvo', 'model': 'v6b', 'make': 'Volvo', 'series': 'B8L V6B',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 80,
        'kerb_weights': (5200, 6900, 3400), 'cog_height': 1.5, 'livery': 'KMB V6B original livery',
        'engine': {
            'id': 'd8k', 'name': 'Volvo D8K350', 'info': ('350 hp (257 kW)', '1400 Nm at 1200-1600 rpm'),
            'torque': 1400, 'volume': 7.7, 'rpm_idle': 550, 'rpm_limit': 2650,
            'curve': _norm(_CURVE_D8K, 1400),
        },
        'transmission': {'id': 'ecolife', 'name': 'ZF EcoLife 6AP1600C - 6 speed automatic',
                         'diff_ratio': 5.73, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)},
    },
    'scania_asb': {
        'brand': 'scania', 'model': 'asb', 'make': 'Scania', 'series': 'K230UB ASB',
        'dealer': 'scania', 'axles': 2, 'drive_axle': 1, 'doors': 2, 'capacity': 58,
        'kerb_weights': (4000, 6500), 'cog_height': 1.1, 'livery': 'KMB ASB original livery',
    },
    'adl_atee': {
        'brand': 'adl', 'model': 'atee', 'make': 'ADL', 'series': 'Enviro500 ATEE',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 80,
        'kerb_weights': (5200, 7000, 3510), 'cog_height': 1.5, 'livery': 'KMB ATEE original livery',
        'engine': {
            'id': 'isl89', 'name': 'Cummins ISL8.9E5 340B', 'info': ('340 hp (250 kW)', '1500 Nm at 1200-1400 rpm'),
            'torque': 1500, 'volume': 8.9, 'rpm_idle': 650, 'rpm_limit': 2350, 'curve': _CURVE_ISL,
        },
        'transmission': {'id': 'ecomat6', 'name': 'ZF EcoMat/EcoLife 6-speed automatic',
                         'diff_ratio': 5.723, 'ratios_forward': _RATIOS_ECOMAT6, 'ratios_reverse': (-4.235,)},
    },
    'adl_ate': {
        'brand': 'adl', 'model': 'ate', 'make': 'ADL', 'series': 'Enviro500 ATE',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 80,
        'kerb_weights': (5200, 7000, 3500), 'cog_height': 1.5, 'livery': 'KMB ATE original livery',
        'engine': {
            'id': 'isme335', 'name': 'Cummins ISMe335-30', 'info': ('335 hp (246 kW)', '1400 Nm at 1200-1400 rpm'),
            'torque': 1400, 'volume': 10.8, 'rpm_idle': 650, 'rpm_limit': 2350, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'zf5hp', 'name': 'ZF 5HP602C - 5 speed automatic',
                         'diff_ratio': 5.357, 'ratios_forward': _RATIOS_ZF5, 'ratios_reverse': (-4.84,)},
    },
    'lwb_e500': {
        'brand': 'lwb', 'model': 'e500', 'make': 'ADL', 'series': 'Enviro500 MKII 804 (LWB)',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 78,
        'kerb_weights': (5200, 7000, 3510), 'cog_height': 1.5, 'livery': 'LWB Airport 804 livery',
        'engine': {
            'id': 'isl89', 'name': 'Cummins ISL8.9E5 340', 'info': ('340 hp (250 kW)', '1500 Nm at 1200-1400 rpm'),
            'torque': 1500, 'volume': 8.9, 'rpm_idle': 650, 'rpm_limit': 2350, 'curve': _CURVE_ISL,
        },
        'transmission': {'id': 'ecolife', 'name': 'ZF EcoLife 6-speed automatic',
                         'diff_ratio': 5.723, 'ratios_forward': _RATIOS_ECOMAT6, 'ratios_reverse': (-4.235,)},
    },
    'nwst_e500': {
        'brand': 'nwst', 'model': 'e500', 'make': 'ADL', 'series': 'Enviro500 5518 (NWFB/CTB)',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 80,
        'kerb_weights': (5200, 7000, 3510), 'cog_height': 1.5, 'livery': 'NWST 5518 original livery',
        'engine': {
            'id': 'isl89', 'name': 'Cummins ISL8.9E5 340B', 'info': ('340 hp (250 kW)', '1500 Nm at 1200-1400 rpm'),
            'torque': 1500, 'volume': 8.9, 'rpm_idle': 650, 'rpm_limit': 2350, 'curve': _CURVE_ISL,
        },
        'transmission': {'id': 'ecomat6', 'name': 'ZF 6-speed automatic',
                         'diff_ratio': 5.723, 'ratios_forward': _RATIOS_ECOMAT6, 'ratios_reverse': (-4.235,)},
    },
    'volvo_avbwu': {
        'brand': 'volvo', 'model': 'avbwu', 'make': 'Volvo', 'series': 'B9TL Wright AVBWU291',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 2, 'doors': 3, 'capacity': 80,
        'kerb_weights': (5000, 3400, 6400), 'cog_height': 1.5, 'livery': 'KMB AVBWU291 livery',
        'engine': {
            'id': 'd9b310', 'name': 'Volvo D9B-310', 'info': ('310 hp (228 kW)', '1300 Nm at 1200-1500 rpm'),
            'torque': 1300, 'volume': 9.4, 'rpm_idle': 600, 'rpm_limit': 2350, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'zf6ap', 'name': 'ZF EcoLife 6AP1403B - 6 speed automatic',
                         'diff_ratio': 5.73, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)},
    },
    'volvo_v6x': {
        'brand': 'volvo', 'model': 'v6x', 'make': 'Volvo', 'series': 'B8L MCV V6X183',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 2, 'doors': 3, 'capacity': 82,
        'kerb_weights': (4900, 3100, 6200), 'cog_height': 1.5, 'livery': 'KMB V6X183 livery',
        'engine': {
            'id': 'd8k', 'name': 'Volvo D8K350', 'info': ('350 hp (257 kW)', '1400 Nm at 1200-1600 rpm'),
            'torque': 1400, 'volume': 7.7, 'rpm_idle': 550, 'rpm_limit': 2650,
            'curve': _norm(_CURVE_D8K, 1400),
        },
        'transmission': {'id': 'ecolife', 'name': 'ZF EcoLife 6AP1600C - 6 speed automatic',
                         'diff_ratio': 5.73, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)},
    },
    'dennis_ads': {
        'brand': 'dennis', 'model': 'ads', 'make': 'Dennis', 'series': 'Dragon 9.9M ADS',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 2, 'doors': 2, 'capacity': 72,
        'kerb_weights': (4400, 3000, 5900), 'cog_height': 1.45, 'livery': 'KMB Dragon ADS livery',
        'engine': {
            'id': 'lt10', 'name': 'Cummins 6CTA / LT10 (provisional)', 'info': ('245 hp (180 kW)', '1050 Nm at 1200-1500 rpm'),
            'torque': 1050, 'volume': 8.3, 'rpm_idle': 650, 'rpm_limit': 2350, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'voith3', 'name': 'Voith DIWA - 3 speed automatic',
                         'diff_ratio': 5.68, 'ratios_forward': _RATIOS_VOITH3, 'ratios_reverse': (-4.8,)},
    },
    'volvo_va56': {
        'brand': 'volvo', 'model': 'va56', 'make': 'Volvo', 'series': 'Olympian VA56',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 2, 'doors': 2, 'capacity': 78,
        'kerb_weights': (4800, 3200, 6500), 'cog_height': 1.5, 'livery': 'NWFB Olympian VA56 livery',
        'engine': {
            'id': 'd10a245', 'name': 'Volvo D10A-245', 'info': ('245 hp (180 kW)', '1100 Nm at 1100-1500 rpm'),
            'torque': 1100, 'volume': 9.6, 'rpm_idle': 600, 'rpm_limit': 2300, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'zf4hp', 'name': 'ZF 4HP500 - 4 speed automatic',
                         'diff_ratio': 5.122, 'ratios_forward': _RATIOS_ZF4, 'ratios_reverse': (-4.84,)},
    },
    'neoplan_ap21': {
        'brand': 'neoplan', 'model': 'ap21', 'make': 'Neoplan', 'series': 'Centroliner N4426 AP21',
        'dealer': 'man', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 80,
        'kerb_weights': (4800, 6400, 3300), 'cog_height': 1.5, 'livery': 'KMB AP21 livery',
        'engine': {
            'id': 'd2866', 'name': 'MAN D2866 LOH (provisional)', 'info': ('310 hp (228 kW)', '1250 Nm at 1100-1500 rpm'),
            'torque': 1250, 'volume': 12.0, 'rpm_idle': 600, 'rpm_limit': 2300, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'zf5hp', 'name': 'ZF 5HP590 - 5 speed automatic',
                         'diff_ratio': 5.30, 'ratios_forward': _RATIOS_ZF5, 'ratios_reverse': (-4.84,)},
    },
    'scania_asc': {
        'brand': 'scania', 'model': 'asc', 'make': 'Scania', 'series': 'K230UB ASC1',
        'dealer': 'scania', 'axles': 2, 'drive_axle': 1, 'doors': 2, 'capacity': 58,
        'kerb_weights': (4000, 6200), 'cog_height': 1.1, 'livery': 'KMB ASC1 livery',
        'engine': {
            'id': 'dc9_230', 'name': 'Scania DC9 16 230', 'info': ('230 hp (169 kW)', '1050 Nm at 1100-1500 rpm'),
            'torque': 1050, 'volume': 8.9, 'rpm_idle': 650, 'rpm_limit': 2300, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'zf6ap', 'name': 'ZF 6AP1200B - 6 speed automatic',
                         'diff_ratio': 5.13, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)},
    },
    'adl_aau': {
        'brand': 'adl', 'model': 'aau', 'make': 'ADL', 'series': 'Enviro200 AAU',
        'dealer': 'scania', 'axles': 2, 'drive_axle': 1, 'doors': 2, 'capacity': 52,
        'kerb_weights': (4100, 6700), 'cog_height': 1.1, 'livery': 'KMB AAU livery',
        'engine': {
            'id': 'isb67', 'name': 'Cummins ISB6.7', 'info': ('220 hp (162 kW)', '850 Nm at 1200-1500 rpm'),
            'torque': 850, 'volume': 6.7, 'rpm_idle': 700, 'rpm_limit': 2400, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'voith4', 'name': 'Voith D854.5 - 4 speed automatic',
                         'diff_ratio': 5.38, 'ratios_forward': _RATIOS_VOITH4, 'ratios_reverse': (-4.8,)},
    },
    'youngman_1830': {
        'brand': 'youngman', 'model': '1830', 'make': 'YoungMan', 'series': 'JNP6120GR #1830',
        'dealer': 'man', 'axles': 2, 'drive_axle': 1, 'doors': 2, 'capacity': 62,
        'kerb_weights': (4400, 7100), 'cog_height': 1.15, 'livery': 'CTB #1830 livery',
        'engine': {
            'id': 'd0836', 'name': 'MAN D0836 LOH', 'info': ('290 hp (213 kW)', '1100 Nm at 1200-1600 rpm'),
            'torque': 1100, 'volume': 6.9, 'rpm_idle': 650, 'rpm_limit': 2400, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'voith4', 'name': 'Voith DIWA - 4 speed automatic',
                         'diff_ratio': 5.13, 'ratios_forward': _RATIOS_VOITH4, 'ratios_reverse': (-4.8,)},
    },
    'volvo_avw2': {
        'brand': 'volvo', 'model': 'avw2', 'make': 'Volvo', 'series': 'B10TL Super Olympian Wright AVW2',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 2, 'doors': 3, 'capacity': 80,
        'kerb_weights': (5200, 3600, 7500), 'cog_height': 1.5, 'livery': 'KMB AVW2 livery',
        'engine': {
            'id': 'd10a285', 'name': 'Volvo D10A-285', 'info': ('285 hp (210 kW)', '1250 Nm at 1100-1500 rpm'),
            'torque': 1250, 'volume': 9.6, 'rpm_idle': 600, 'rpm_limit': 2300, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'zf5hp', 'name': 'ZF 5HP590 - 5 speed automatic',
                         'diff_ratio': 5.12, 'ratios_forward': _RATIOS_ZF5, 'ratios_reverse': (-4.84,)},
    },
    'volvo_avbw1': {
        'brand': 'volvo', 'model': 'avbw1', 'make': 'Volvo', 'series': 'B9TL Wright MkI AVBW1',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 2, 'doors': 3, 'capacity': 80,
        'kerb_weights': (5200, 3600, 7100), 'cog_height': 1.5, 'livery': 'KMB AVBW1 livery',
        'engine': {
            'id': 'd9a300', 'name': 'Volvo D9A-300', 'info': ('300 hp (221 kW)', '1250 Nm at 1200-1500 rpm'),
            'torque': 1250, 'volume': 9.4, 'rpm_idle': 600, 'rpm_limit': 2350, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'zf6ap', 'name': 'ZF EcoLife 6AP1403B - 6 speed automatic',
                         'diff_ratio': 5.73, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)},
    },
    'volvo_3avbwu1': {
        'brand': 'volvo', 'model': '3avbwu1', 'make': 'Volvo', 'series': 'B9TL Wright 12.8M 3AVBWU1',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 2, 'doors': 3, 'capacity': 90,
        'kerb_weights': (5700, 4100, 8100), 'cog_height': 1.5, 'livery': 'KMB 3AVBWU1 12.8M livery',
        'engine': {
            'id': 'd9b310', 'name': 'Volvo D9B-310', 'info': ('310 hp (228 kW)', '1300 Nm at 1200-1500 rpm'),
            'torque': 1300, 'volume': 9.4, 'rpm_idle': 600, 'rpm_limit': 2350, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'zf6ap', 'name': 'ZF EcoLife 6AP1403B - 6 speed automatic',
                         'diff_ratio': 5.73, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)},
    },
    'volvo_v6b204': {
        'brand': 'volvo', 'model': 'v6b204', 'make': 'Volvo', 'series': 'B8L MCV 12.0M V6B204',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 2, 'doors': 3, 'capacity': 80,
        'kerb_weights': (4900, 3100, 6200), 'cog_height': 1.5, 'livery': 'KMB V6B204 MCV livery',
        'engine': {
            'id': 'd8k', 'name': 'Volvo D8K350', 'info': ('350 hp (257 kW)', '1400 Nm at 1200-1600 rpm'),
            'torque': 1400, 'volume': 7.7, 'rpm_idle': 550, 'rpm_limit': 2650,
            'curve': _norm(_CURVE_D8K, 1400),
        },
        'transmission': {'id': 'ecolife', 'name': 'ZF EcoLife 6AP1600C - 6 speed automatic',
                         'diff_ratio': 5.73, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)},
    },
    'ctb_6001': {
        'brand': 'neoplan', 'model': '6001', 'make': 'Neoplan', 'series': 'Centroliner N4426 6001 (NWFB/CTB)',
        'dealer': 'man', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 80,
        'kerb_weights': (4800, 6400, 3300), 'cog_height': 1.5, 'livery': 'NWFB/CTB 6001 livery',
        'engine': {
            'id': 'd2866', 'name': 'MAN D2866 LOH (provisional)', 'info': ('310 hp (228 kW)', '1250 Nm at 1100-1500 rpm'),
            'torque': 1250, 'volume': 12.0, 'rpm_idle': 600, 'rpm_limit': 2300, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'zf5hp', 'name': 'ZF 5HP590 - 5 speed automatic',
                         'diff_ratio': 5.30, 'ratios_forward': _RATIOS_ZF5, 'ratios_reverse': (-4.84,)},
    },
    'ctb_4000': {
        'brand': 'nwfb', 'model': '4000', 'make': 'ADL', 'series': 'Enviro500 11.3M 4000 (NWFB)',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 74,
        'kerb_weights': (5200, 7000, 3510), 'cog_height': 1.5, 'livery': 'NWFB 4000 11.3M livery',
        'engine': {
            'id': 'isl89', 'name': 'Cummins ISL8.9E5 340B', 'info': ('340 hp (250 kW)', '1500 Nm at 1200-1400 rpm'),
            'torque': 1500, 'volume': 8.9, 'rpm_idle': 650, 'rpm_limit': 2350, 'curve': _CURVE_ISL,
        },
        'transmission': {'id': 'ecomat6', 'name': 'ZF 6-speed automatic',
                         'diff_ratio': 5.723, 'ratios_forward': _RATIOS_ECOMAT6, 'ratios_reverse': (-4.235,)},
    },
    'ctb_8208': {
        'brand': 'ctb', 'model': '8208', 'make': 'ADL', 'series': 'Enviro500 12.0M 8208 (Citybus)',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 80,
        'kerb_weights': (5200, 7000, 3510), 'cog_height': 1.5, 'livery': 'Citybus 8208 yellow livery',
        'engine': {
            'id': 'isl89', 'name': 'Cummins ISL8.9E5 340B', 'info': ('340 hp (250 kW)', '1500 Nm at 1200-1400 rpm'),
            'torque': 1500, 'volume': 8.9, 'rpm_idle': 650, 'rpm_limit': 2350, 'curve': _CURVE_ISL,
        },
        'transmission': {'id': 'ecomat6', 'name': 'ZF 6-speed automatic',
                         'diff_ratio': 5.723, 'ratios_forward': _RATIOS_ECOMAT6, 'ratios_reverse': (-4.235,)},
    },
    'lwb_801': {
        'brand': 'lwb', 'model': '801', 'make': 'ADL', 'series': 'Enviro500 801 (LWB)',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 78,
        'kerb_weights': (5200, 7000, 3500), 'cog_height': 1.5, 'livery': 'LWB 801 original livery',
        'engine': {
            'id': 'isme335', 'name': 'Cummins ISMe335-30', 'info': ('335 hp (246 kW)', '1400 Nm at 1200-1400 rpm'),
            'torque': 1400, 'volume': 10.8, 'rpm_idle': 650, 'rpm_limit': 2350, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'voith4', 'name': 'Voith DIWA864.5 - 4 speed automatic',
                         'diff_ratio': 5.38, 'ratios_forward': _RATIOS_VOITH4, 'ratios_reverse': (-4.8,)},
    },
    'youngman_122': {
        'brand': 'youngman', 'model': 'jnp6122', 'make': 'YoungMan', 'series': 'JNP6122UC (CTB)',
        'dealer': 'man', 'axles': 2, 'drive_axle': 1, 'doors': 2, 'capacity': 62,
        'kerb_weights': (4500, 7080), 'cog_height': 1.15, 'livery': 'CTB JNP6122UC livery',
        'engine': {
            'id': 'd0836', 'name': 'MAN D0836 LOH (provisional)', 'info': ('290 hp (213 kW)', '1100 Nm at 1200-1600 rpm'),
            'torque': 1100, 'volume': 6.9, 'rpm_idle': 650, 'rpm_limit': 2400, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'voith4', 'name': 'Voith DIWA - 4 speed automatic',
                         'diff_ratio': 5.13, 'ratios_forward': _RATIOS_VOITH4, 'ratios_reverse': (-4.8,)},
    },
    'youngman_2601': {
        'brand': 'youngman', 'model': '2601', 'make': 'YoungMan', 'series': 'JNP6120GR #2601 (CTB)',
        'dealer': 'man', 'axles': 2, 'drive_axle': 1, 'doors': 2, 'capacity': 62,
        'kerb_weights': (4400, 7100), 'cog_height': 1.15, 'livery': 'CTB #2601 livery',
        'engine': {
            'id': 'd0836', 'name': 'MAN D0836 LOH', 'info': ('290 hp (213 kW)', '1100 Nm at 1200-1600 rpm'),
            'torque': 1100, 'volume': 6.9, 'rpm_idle': 650, 'rpm_limit': 2400, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'voith4', 'name': 'Voith DIWA - 4 speed automatic',
                         'diff_ratio': 5.13, 'ratios_forward': _RATIOS_VOITH4, 'ratios_reverse': (-4.8,)},
    },
    'byd_kmb': {
        'brand': 'byd', 'model': 'kmb', 'make': 'BYD', 'series': 'K9R/B12A Electric (KMB, AI-source prototype)',
        'dealer': 'man', 'axles': 2, 'drive_axle': 1, 'doors': 2, 'capacity': 60,
        'kerb_weights': (4800, 7700), 'cog_height': 1.15, 'livery': 'KMB BYD electric livery',
        'eye_scs': (0.68, 1.95, -4.45),
        'engine': {
            'id': 'ev300', 'name': 'BYD Dual Hub Motor (provisional EV approx)', 'info': ('402 hp (300 kW)', '1600 Nm flat curve (provisional)'),
            'torque': 1600, 'volume': 0.1, 'rpm_idle': 500, 'rpm_limit': 3000, 'curve': _CURVE_EV,
        },
        'transmission': {'id': 'ev_drv', 'name': 'Electric reduction drive (provisional)',
                         'diff_ratio': 5.5, 'ratios_forward': _RATIOS_EV, 'ratios_reverse': (-2.8,)},
    },
    'byd_lwb': {
        'brand': 'byd', 'model': 'lwb', 'make': 'BYD', 'series': 'K9R/B12A Electric (LWB, AI-source prototype)',
        'dealer': 'man', 'axles': 2, 'drive_axle': 1, 'doors': 2, 'capacity': 60,
        'kerb_weights': (4800, 7700), 'cog_height': 1.15, 'livery': 'LWB BYD electric livery',
        'eye_scs': (0.68, 1.95, -4.45),
        'engine': {
            'id': 'ev300', 'name': 'BYD Dual Hub Motor (provisional EV approx)', 'info': ('402 hp (300 kW)', '1600 Nm flat curve (provisional)'),
            'torque': 1600, 'volume': 0.1, 'rpm_idle': 500, 'rpm_limit': 3000, 'curve': _CURVE_EV,
        },
        'transmission': {'id': 'ev_drv', 'name': 'Electric reduction drive (provisional)',
                         'diff_ratio': 5.5, 'ratios_forward': _RATIOS_EV, 'ratios_reverse': (-2.8,)},
    },
    'coaster_s7_gmb': {
        'brand': 'toyota', 'model': 'coaster7g', 'make': 'Toyota', 'series': 'Coaster Series 7 GMB (19-seat, prototype)',
        'dealer': 'man', 'axles': 2, 'drive_axle': 1, 'doors': 1, 'capacity': 19,
        'kerb_weights': (1650, 2040), 'cog_height': 0.9, 'livery': 'Hong Kong Green Minibus Series 7',
        'eye_scs': (0.58, 1.72, -2.15),
        'engine': {
            'id': 'n04c', 'name': 'Hino N04C 4.0L (provisional)', 'info': ('150 hp (110 kW)', '420 Nm at 1400 rpm (provisional)'),
            'torque': 420, 'volume': 4.0, 'rpm_idle': 700, 'rpm_limit': 3000, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'auto5', 'name': '5-speed automatic (provisional)',
                         'diff_ratio': 4.6, 'ratios_forward': _RATIOS_COASTER, 'ratios_reverse': (-4.5,)},
    },
    'coaster_s7_rmb': {
        'brand': 'toyota', 'model': 'coaster7r', 'make': 'Toyota', 'series': 'Coaster Series 7 RMB (19-seat, prototype)',
        'dealer': 'man', 'axles': 2, 'drive_axle': 1, 'doors': 1, 'capacity': 19,
        'kerb_weights': (1650, 2040), 'cog_height': 0.9, 'livery': 'Hong Kong Red Minibus Series 7',
        'eye_scs': (0.58, 1.72, -2.15),
        'engine': {
            'id': 'n04c', 'name': 'Hino N04C 4.0L (provisional)', 'info': ('150 hp (110 kW)', '420 Nm at 1400 rpm (provisional)'),
            'torque': 420, 'volume': 4.0, 'rpm_idle': 700, 'rpm_limit': 3000, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'auto5', 'name': '5-speed automatic (provisional)',
                         'diff_ratio': 4.6, 'ratios_forward': _RATIOS_COASTER, 'ratios_reverse': (-4.5,)},
    },
    'coaster_s6_gmb': {
        'brand': 'toyota', 'model': 'coaster6g', 'make': 'Toyota', 'series': 'Coaster Series 6 GMB (16-seat, prototype)',
        'dealer': 'man', 'axles': 2, 'drive_axle': 1, 'doors': 1, 'capacity': 16,
        'kerb_weights': (1550, 1850), 'cog_height': 0.9, 'livery': 'Hong Kong Green Minibus Series 6',
        'eye_scs': (0.58, 1.68, -1.85),
        'engine': {
            'id': 'n04c', 'name': 'Hino N04C 4.0L (provisional)', 'info': ('150 hp (110 kW)', '420 Nm at 1400 rpm (provisional)'),
            'torque': 420, 'volume': 4.0, 'rpm_idle': 700, 'rpm_limit': 3000, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'auto5', 'name': '5-speed automatic (provisional)',
                         'diff_ratio': 4.6, 'ratios_forward': _RATIOS_COASTER, 'ratios_reverse': (-4.5,)},
    },
    'coaster_s5_gmb': {
        'brand': 'toyota', 'model': 'coaster5g', 'make': 'Toyota', 'series': 'Coaster Series 5 GMB (16-seat, prototype)',
        'dealer': 'man', 'axles': 2, 'drive_axle': 1, 'doors': 1, 'capacity': 16,
        'kerb_weights': (1550, 1850), 'cog_height': 0.9, 'livery': 'Hong Kong Green Minibus Series 5',
        'eye_scs': (0.58, 1.68, -1.85),
        'engine': {
            'id': 'n04c', 'name': 'Hino N04C 4.0L (provisional)', 'info': ('150 hp (110 kW)', '420 Nm at 1400 rpm (provisional)'),
            'torque': 420, 'volume': 4.0, 'rpm_idle': 700, 'rpm_limit': 3000, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'auto5', 'name': '5-speed automatic (provisional)',
                         'diff_ratio': 4.6, 'ratios_forward': _RATIOS_COASTER, 'ratios_reverse': (-4.5,)},
    },
    'coaster_s3_gmb': {
        'brand': 'toyota', 'model': 'coaster3g', 'make': 'Toyota', 'series': 'Coaster Series 3 GMB (16-seat, prototype)',
        'dealer': 'man', 'axles': 2, 'drive_axle': 1, 'doors': 1, 'capacity': 16,
        'kerb_weights': (1500, 1800), 'cog_height': 0.9, 'livery': 'Hong Kong Green Minibus Series 3',
        'eye_scs': (0.58, 1.68, -1.85),
        'engine': {
            'id': 'n04c', 'name': 'Toyota 15B-FTE / 1HZ (provisional)', 'info': ('140 hp (103 kW)', '380 Nm (provisional)'),
            'torque': 380, 'volume': 4.1, 'rpm_idle': 700, 'rpm_limit': 3000, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'auto5', 'name': '5-speed automatic (provisional)',
                         'diff_ratio': 4.6, 'ratios_forward': _RATIOS_COASTER, 'ratios_reverse': (-4.5,)},
    },
    'lwb_9500': {
        'brand': 'lwb', 'model': '9500', 'make': 'ADL', 'series': 'Enviro500 MMC 9500 (LWB Airport)',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 78,
        'kerb_weights': (5000, 6700, 3230), 'cog_height': 1.5, 'livery': 'LWB Airport 9500 livery',
    },
    'volvo_v6x111': {
        'brand': 'volvo', 'model': 'v6x111', 'make': 'Volvo', 'series': 'B8L Wright 12.8M V6X_111',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 2, 'doors': 3, 'capacity': 90,
        'kerb_weights': (5200, 3400, 6900), 'cog_height': 1.5, 'livery': 'KMB V6X_111 12.8M livery',
        'engine': {
            'id': 'd8k', 'name': 'Volvo D8K350', 'info': ('350 hp (257 kW)', '1400 Nm at 1200-1600 rpm'),
            'torque': 1400, 'volume': 7.7, 'rpm_idle': 550, 'rpm_limit': 2650,
            'curve': _norm(_CURVE_D8K, 1400),
        },
        'transmission': {'id': 'ecolife', 'name': 'ZF EcoLife 6AP1600C - 6 speed automatic',
                         'diff_ratio': 5.73, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)},
    },
    'volvo_v6b_lug': {
        'brand': 'volvo', 'model': 'v6blug', 'make': 'Volvo', 'series': 'B8L Wright Luggage V6B_LUG',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 78,
        'kerb_weights': (5200, 6900, 3400), 'cog_height': 1.5, 'livery': 'KMB V6B luggage-rack livery',
        'engine': {
            'id': 'd8k', 'name': 'Volvo D8K350', 'info': ('350 hp (257 kW)', '1400 Nm at 1200-1600 rpm'),
            'torque': 1400, 'volume': 7.7, 'rpm_idle': 550, 'rpm_limit': 2650,
            'curve': _norm(_CURVE_D8K, 1400),
        },
        'transmission': {'id': 'ecolife', 'name': 'ZF EcoLife 6AP1600C - 6 speed automatic',
                         'diff_ratio': 5.73, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)},
    },
    'ctb_9041': {
        'brand': 'ctb', 'model': '9041', 'make': 'Volvo', 'series': 'Olympian 9041 (Citybus)',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 2, 'doors': 2, 'capacity': 78,
        'kerb_weights': (4800, 3200, 6500), 'cog_height': 1.5, 'livery': 'Citybus Olympian 9041 livery',
        'engine': {
            'id': 'd10a245', 'name': 'Volvo D10A-245', 'info': ('245 hp (180 kW)', '1100 Nm at 1100-1500 rpm'),
            'torque': 1100, 'volume': 9.6, 'rpm_idle': 600, 'rpm_limit': 2300, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'zf4hp', 'name': 'ZF 4HP500 - 4 speed automatic',
                         'diff_ratio': 5.122, 'ratios_forward': _RATIOS_ZF4, 'ratios_reverse': (-4.84,)},
    },
    'adl_ate_voith': {
        'brand': 'adl', 'model': 'atev', 'make': 'ADL', 'series': 'Enviro500 ATE (Voith DIWA864.3E)',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 80,
        'kerb_weights': (5200, 7000, 3500), 'cog_height': 1.5, 'livery': 'KMB ATE Voith livery',
        'engine': {
            'id': 'isme335', 'name': 'Cummins ISMe335-30', 'info': ('335 hp (246 kW)', '1400 Nm at 1200-1400 rpm'),
            'torque': 1400, 'volume': 10.8, 'rpm_idle': 650, 'rpm_limit': 2350, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'voith4', 'name': 'Voith DIWA864.3E - 4 speed automatic',
                         'diff_ratio': 5.38, 'ratios_forward': _RATIOS_VOITH4, 'ratios_reverse': (-4.8,)},
    },
    'nwst_26': {
        'brand': 'nwst', 'model': '26', 'make': 'ADL', 'series': 'Enviro500 26 (NWFB/CTB)',
        'dealer': 'scania', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 80,
        'kerb_weights': (5200, 7000, 3510), 'cog_height': 1.5, 'livery': 'NWST 26 livery',
        'engine': {
            'id': 'isl89', 'name': 'Cummins ISL8.9E5 340B', 'info': ('340 hp (250 kW)', '1500 Nm at 1200-1400 rpm'),
            'torque': 1500, 'volume': 8.9, 'rpm_idle': 650, 'rpm_limit': 2350, 'curve': _CURVE_ISL,
        },
        'transmission': {'id': 'ecomat6', 'name': 'ZF 6-speed automatic',
                         'diff_ratio': 5.723, 'ratios_forward': _RATIOS_ECOMAT6, 'ratios_reverse': (-4.235,)},
    },
    'volvo_avbwl1': {
        'brand': 'volvo', 'model': 'avbwl1', 'make': 'Volvo', 'series': 'B9TL Wright AVBWL1',
        'dealer': 'volvo', 'axles': 3, 'drive_axle': 1, 'doors': 3, 'capacity': 78,
        'kerb_weights': (5000, 6400, 3400), 'cog_height': 1.5, 'livery': 'KMB AVBWL1 livery',
        'engine': {
            'id': 'd9b310', 'name': 'Volvo D9B-310', 'info': ('310 hp (228 kW)', '1300 Nm at 1200-1500 rpm'),
            'torque': 1300, 'volume': 9.4, 'rpm_idle': 600, 'rpm_limit': 2350, 'curve': _CURVE_GENERIC,
        },
        'transmission': {'id': 'zf6ap', 'name': 'ZF EcoLife 6AP1403B - 6 speed automatic',
                         'diff_ratio': 5.73, 'ratios_forward': _RATIOS_ZF6, 'ratios_reverse': (-4.235,)},
    },
}

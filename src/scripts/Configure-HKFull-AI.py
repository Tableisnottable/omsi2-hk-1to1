"""Apply local Hong Kong AI vehicles to the generated HK_Full TD staging map."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import runpy

kmb = runpy.run_path(str(Path(__file__).with_name('Generate-KmbTsingYiTimetable.py')))
FLEETS = {
    'KMB': ['AI_KMB_Volvo_V6B/V6B.bus',
            'AI_KMB_Volvo_AVBWU_Red/AVBWU_Hanover_Orange.bus', 'AI_KMB_SCANIA/ASB_AI.bus'],
    'CTB': ['AI_CTB_DENNIS/63XX.bus', 'AI_CTB_DENNIS/83XX_AI.bus'],
    'LWB': ['AI_KMB_Volvo_B8L/Wright_UV6X_AI.bus', 'AI_KMB_Volvo_B8L/MCV_UV6X.bus'],
    'NLB': ['AI_NLB_DENNIS_FL/AI_NLB_E400_FL.bus'],
    'MTR': ['AI_KMB_Enviro500/MTR_1.bus', 'AI_KMB_Enviro500/MTR_2.bus'],
    'GMB': ['Toyota_Coaster_Series7_HK/Van_Green_Series7_.ovh'],
    'PI': ['Toyota_Coaster_Series7_HK/Van_Blank_Series7_.ovh'],
    'KMB+CTB': ['AI_KMB_Volvo_V6B/V6B.bus', 'AI_CTB_DENNIS/63XX.bus',
                'AI_KMB_Volvo_AVBWU_Red/AVBWU_Hanover_Orange.bus', 'AI_CTB_DENNIS/83XX_AI.bus'],
    'LWB+CTB': ['AI_KMB_Volvo_B8L/Wright_UV6X_AI.bus', 'AI_CTB_DENNIS/63XX.bus',
                'AI_KMB_Volvo_B8L/MCV_UV6X.bus', 'AI_CTB_DENNIS/83XX_AI.bus'],
}
TRAFFIC = {
    'Toyota_Crown/ai_Toyota_Crown_urban.ovh': 20,
    'Toyota_Hiace/ai_Toyota_Hiace.ovh': 20,
    'Toyota_Prius/ai_prius_xw30.bus': 30,
    'Toyota_Prius/ai_prius_xw30_hktaxi.bus': 5,
    'Toyota_Coaster_Series7_HK/Van_Red_Series7_.ovh': 5,
}


def fleet(menu):
    operator, line = menu.split(' ',1)
    if operator == 'LRTFeeder' or (operator == 'KMB' and line in ('K12','K14','K17','K18')):
        return 'MTR'
    if operator not in FLEETS:
        raise ValueError(f'No local fleet for {menu}')
    return operator


def validate(game, model):
    relative = 'Vehicles/'+model
    kmb['validate_vehicle_files'](game, relative, allow_ovh=True)
    vehicle = game/relative
    config = vehicle.read_text('latin1')
    name = re.search(r'(?im)^\[model\]\s*\n([^\n]+)',config)[1].strip()
    model_cfg = vehicle.parent/name.replace('\\','/')
    meshes = re.findall(r'(?im)^\[mesh\][ \t]*\n([^\n]+)',model_cfg.read_text('latin1'))
    if not meshes:
        raise ValueError(f'No mesh in {model_cfg}')
    for raw in meshes:
        path = raw.strip().replace('\\','/')
        if not (model_cfg.parent/path).is_file() and not (vehicle.parent/'model'/path).is_file():
            raise ValueError(f'Missing mesh for {model}: {path}')
    return relative.replace('/','\\')


def configure(folder, game):
    meta = json.loads((folder/'td_services.json').read_text('utf8'))
    menu = {r['menu'] for r in meta['services']}
    if menu != {p.stem for p in (folder/'TTData').glob('*.ttl')}:
        raise ValueError('Use an unmodified TD staging map')
    counts = defaultdict(lambda:[0]*8)
    pending = {}
    for line in sorted(menu):
        vehicle = fleet(line)
        path = folder/'TTData'/(line+'.ttl')
        lines = path.read_text('ascii').splitlines()
        for i,t in enumerate(lines):
            if t != '[newtour]':
                continue
            if lines[i+2] not in ('HK_Full_TD', 'HK_' + vehicle.replace('+', '_')):
                raise ValueError(f'Unknown depot in {path}')
            lines[i+2] = 'HK_' + vehicle.replace('+', '_')
            for day in range(8):
                counts[vehicle][day] += (int(lines[i+3]) >> day) & 1
        pending[path] = lines
    ai = ['[aigroup_2]', 'NormalCars','']
    ai += [f'{validate(game,path)}\t{weight}' for path,weight in TRAFFIC.items()]
    ai += ['[end]','']
    number = 0
    for operator, days in sorted(counts.items()):
        group = 'HK_' + operator.replace('+', '_')
        ai += ['[aigroup_depot]', group, 'HK_Full_TD', '']
        models = FLEETS[operator]
        for i,model in enumerate(models):
            ai += ['[aigroup_depot_typgroup_2]',validate(game,model)]
            for _ in range(i,max(max(days),len(models)),len(models)):
                number += 1
                ai.append(f'{800000+number}\tHK-{number:04d}')
            ai += ['[end]','']
    pending[folder/'ailists.cfg'] = ai
    for path,lines in pending.items():
        path.write_bytes(('\r\n'.join(lines)+'\r\n').encode('ascii'))
    return {k:max(v) for k,v in counts.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--omsi-root',type=Path,required=True)
    args = parser.parse_args()
    print(configure(args.root/'maps/HK_Full',args.omsi_root))

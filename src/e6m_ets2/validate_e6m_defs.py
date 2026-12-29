"""Read the packaged vehicle definitions, expand includes, and check SII structure/references.

This preflight is deliberately separate from the generator. It is not an ETS2 runtime test.
"""
from pathlib import Path, PurePosixPath
import json, re, struct, zipfile

from settings import ROOT, VERSION, COACH_SOURCES, COACH_METADATA
PACKAGE=ROOT/'outputs/E6M_ETS2/ADL_E6M_ETS2_Test_v0.1.scs'
STOCK=ROOT/'work/ets2_def'
BUS_DLC=ROOT/'work/coach_dlc_extract'
LEX=re.compile(r'"(?:\\.|[^"\\])*"|\#[^\n]*|[{}:\[\](),]|[^\s{}:\[\](),"#]+')

def check_model_variant(blob, variant, label):
    """Check the variant name table in a PMD compiled by SCS Conversion Tools."""
    assert blob[:4] == b'\x04\0\0\0', f'{label}: unsupported PMD version'
    start, end = struct.unpack_from('<II', blob, 40)
    assert 64 <= start <= end <= len(blob) and (end - start) % 8 == 0, f'{label}: invalid variant table'
    alphabet = '\0' + '0123456789abcdefghijklmnopqrstuvwxyz_'
    token = 0
    for character in reversed(variant):
        token = token * 38 + alphabet.index(character)
    tokens = {value for (value,) in struct.iter_unpack('<Q', blob[start:end])}
    assert token in tokens, f'{label}: missing compiled model variant {variant}'

def compiled_locators(blob):
    """Read PMG v0x15 locator tokens as emitted by the installed SCS compiler."""
    assert blob[:4]==b'\x15gmP', 'Unsupported PMG version'
    count=struct.unpack_from('<I',blob,20)[0]
    offset=struct.unpack_from('<I',blob,80)[0]
    assert offset+count*44<=len(blob), 'Truncated PMG locator table'
    alphabet='\0'+'0123456789abcdefghijklmnopqrstuvwxyz_'
    locators={}
    for i in range(count):
        pos=offset+i*44
        token=struct.unpack_from('<Q',blob,pos)[0]
        name=''
        while token:
            name+=alphabet[token%38]
            token//=38
        assert name not in locators, f'Duplicate compiled locator: {name}'
        locators[name]=struct.unpack_from('<3f',blob,pos+8)
    return locators

class Parser:
    def __init__(self,text,label):
        self.tokens=[m[0] for m in LEX.finditer(text) if not m[0].startswith('#')]
        self.i=0
        self.label=label
    def take(self,expected=None):
        assert self.i<len(self.tokens), f'{self.label}: unexpected end; expected {expected}'
        token=self.tokens[self.i]
        self.i+=1
        assert expected is None or token==expected, f'{self.label}: expected {expected}, found {token}'
        return token
    def peek(self):
        return self.tokens[self.i] if self.i<len(self.tokens) else None
    def value(self):
        if self.peek()=='(':
            self.take('(')
            values=[self.value()]
            while self.peek()==',':
                self.take(',')
                values.append(self.value())
            self.take(')')
            return values
        value=self.take()
        assert value not in '{}:[]),(' and not value.startswith('@'), f'{self.label}: invalid value {value}'
        return value[1:-1] if value.startswith('"') else value
    def units(self):
        self.take('SiiNunit')
        self.take('{')
        units={}
        while self.peek()!='}':
            kind=self.take()
            self.take(':')
            name=self.take()
            assert name not in units, f'{self.label}: duplicate unit {name}'
            self.take('{')
            attrs={}
            while self.peek()!='}':
                key=self.take()
                assert re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*',key), f'{self.label}: invalid attribute {key}'
                suffix=''
                if self.peek()=='[':
                    self.take('[')
                    suffix='['+(self.take() if self.peek()!=']' else '')+']'
                    self.take(']')
                self.take(':')
                attrs.setdefault(key+suffix,[]).append(self.value())
            self.take('}')
            for key,values in attrs.items():
                assert key.endswith('[]') or len(values)==1, f'{self.label}: repeated scalar {key}'
                if key+'[]' in attrs:
                    assert int(values[0])==len(attrs[key+'[]']), f'{self.label}: wrong {key} array count'
            units[name]={'type':kind,'attrs':attrs}
        self.take('}')
        assert self.peek() is None, f'{self.label}: trailing tokens'
        return units

def _coach_info(model_key):
    if model_key == 'adl_e6m':
        return {'coach_id': 'adl.e6m', 'dealer': 'scania', 'axles': 3, 'cabin': 'e6m'}
    meta = COACH_METADATA[model_key]
    return {
        'coach_id': f"{meta['brand']}.{meta['model']}",
        'dealer': meta['dealer'],
        'axles': meta['axles'],
        'cabin': meta['model'],
    }

def main():
    with zipfile.ZipFile(PACKAGE) as z:
        assert z.testzip() is None
        names=set(z.namelist())
        includes=set()
        def read(path):
            if path in names: return z.read(path).decode('utf-8-sig')
            if (STOCK/path).is_file(): return (STOCK/path).read_text(encoding='utf-8-sig')
            return (BUS_DLC/path).read_text(encoding='utf-8-sig')
        def expand(path,stack=()):
            assert path not in stack, f'Cyclic include: {stack} -> {path}'
            output=[]
            for line in read(path).splitlines():
                if line.lstrip().startswith('@include'):
                    assert line.startswith('@include'), f'Indented include in {path}: {line}'
                    m=re.fullmatch(r'@include\s+"([^"]+)"\s*(?:#.*)?',line)
                    assert m, f'Invalid directive: {line}'
                    target=m[1]
                    rel=target.lstrip('/') if target.startswith('/') else str(PurePosixPath(path).parent/target)
                    includes.add((path,rel))
                    output.append(expand(rel,stack+(path,)))
                else:
                    output.append(line)
            return '\n'.join(output)
        parsed={path:Parser(expand(path),path).units() for path in sorted(names) if path.endswith('.sii')}
        assert parsed['manifest.sii']['.e6m_package']['attrs']['package_version'][0]==VERSION
        assert parsed['manifest.sii']['.e6m_package']['attrs']['category[]']==['truck'], 'Manifest contains an ETS2-unknown category'
        global_owners={}
        for path,defs in parsed.items():
            for name in defs:
                if name.startswith('.'): continue
                assert name not in global_owners, f'Global unit {name} duplicated in {path} and {global_owners.get(name)}'
                global_owners[name]=path
        stock_parsed={}
        def units(path):
            if path in parsed: return parsed[path]
            if path not in stock_parsed: stock_parsed[path]=Parser(expand(path),path).units()
            return stock_parsed[path]
        chassis=parsed['def/vehicle/truck/adl.e6m/chassis/6x2.sii']['6x2.adl.e6m.chassis']['attrs']
        axle_count=len(chassis['residual_travel[]'])
        steerable=chassis['steerable_axle[]']
        assert len(steerable)==axle_count
        expected_wheels={}
        for ax in ('f','r'):
            count=sum(v==('true' if ax=='f' else 'false') for v in steerable)
            for category in ('tire','disc','hub','nuts'):
                expected_wheels[ax+'_'+category]=list(range(0,count*2,2))
        dealer_count=0
        bus_config_count=0
        accessory_count=0
        for path,defs in list(parsed.items()):
            if any(x in path for x in ('/truck_dealer/','/truck_dealer_uk/','/truck_desktop/','/truck_desktop_uk/')):
                dealer_count+=1
                vehicle=defs['.truck']
                assert vehicle['type']=='vehicle'
                assert len(vehicle['attrs']['accessories[]'])==20
                wheel_offsets={}
                for ref in vehicle['attrs']['accessories[]']:
                    item=defs[ref]
                    target=item['attrs']['data_path'][0].lstrip('/')
                    target_defs=units(target)
                    assert len(target_defs)==1, f'Ambiguous vehicle accessory {target}'
                    if item['type']=='vehicle_wheel_accessory':
                        category=PurePosixPath(target).parts[2]
                        wheel_offsets.setdefault(category,[]).append(int(item['attrs']['offset'][0]))
                    accessory_count+=1
                assert {k:sorted(v) for k,v in wheel_offsets.items()}==expected_wheels, f'{path}: incomplete axle wheel coverage {wheel_offsets}'
            elif any(x in path for x in ('/bus_dealer/','/bus_desktop/','/bus_line/')):
                bus_config_count+=1
                vehicle=defs['.bus']
                assert vehicle['type']=='vehicle'
                refs = vehicle['attrs']['accessories[]']
                assert '.chassis' in refs and '.tank' in refs, f'{path}: missing chassis or fuel tank'
                chassis_path = defs['.chassis']['attrs']['data_path'][0].lstrip('/')
                chassis = next(iter(units(chassis_path).values()))['attrs']
                coach_axles = len(chassis['residual_travel[]'])
                assert coach_axles in (2, 3)
                for field in ('powered_axle', 'steerable_axle', 'liftable_axle'):
                    assert len(chassis[field+'[]']) == coach_axles, f'{path}: wrong {field} count'
                tank_path = defs['.tank']['attrs']['data_path'][0].lstrip('/')
                assert defs['.tank']['type'] == 'vehicle_addon_accessory'
                tank = next(iter(units(tank_path).values()))
                assert tank['type'] == 'accessory_addon_tank_data'
                assert float(tank['attrs']['fuel_tank_size'][0]) > 0
                assert '/'+tank_path in chassis['defaults[]']
                units(chassis['lamp_setup'][0].lstrip('/'))
                assert len(refs) == 9 + 4 * coach_axles
                wheel_offsets={}
                for ref in vehicle['attrs']['accessories[]']:
                    item=defs[ref]
                    target=item['attrs']['data_path'][0].lstrip('/')
                    target_defs=units(target)
                    assert len(target_defs)==1, f'Ambiguous bus accessory {target}'
                    if item['type']=='vehicle_wheel_accessory':
                        category=PurePosixPath(target).parts[2]
                        wheel_offsets.setdefault(category,[]).append(int(item['attrs']['offset'][0]))
                    accessory_count+=1
                expected_bus = {
                    f'{group}_{item}': [0, 2] if group == 'a' and coach_axles == 3 else [0]
                    for group in ('a', 'b') for item in ('tire', 'disc', 'hub', 'nuts')
                }
                assert {k:sorted(v) for k,v in wheel_offsets.items()}==expected_bus, f'{path}: incomplete coach axle wheel coverage {wheel_offsets}'

        coach_keys = ('adl_e6m', *COACH_SOURCES.keys())
        camera_registrations=0
        for model_key in coach_keys:
            info = _coach_info(model_key)
            for suffix in ('','.oculus'):
                name=f"camera.interior.{info['coach_id']}{suffix}"
                assert any(name in defs for path,defs in parsed.items() if path.startswith('def/camera/camera_storage')), f'Missing camera {name}'
                camera_registrations+=1
        required=['chassis','cabin','interior','engine','transmission','paint_job','head_light','f_tire','r_tire']
        data=parsed['def/vehicle/truck/adl.e6m/data.sii']['vehicle.adl.e6m']['attrs']
        fallbacks={value.split('|',1)[0]:value.split('|',1)[1] for value in data['fallback[]']}
        for category in required:
            assert category in fallbacks, f'Missing fallback {category}'
            path='def/vehicle/'+category+'/'+fallbacks[category] if category in ('f_tire','r_tire') else 'def/vehicle/truck/adl.e6m/'+category+'/'+fallbacks[category]
            units(path)
        for model_key in coach_keys:
            info = _coach_info(model_key)
            coach_id = info['coach_id']
            dealer = info['dealer']
            coach_axles = info['axles']
            folder = f'def/vehicle/bus/{coach_id}.coach'
            chassis_id = '4x2' if coach_axles == 2 else '6x2'
            assert f'def/vehicle/bus_dealer/{dealer}/{model_key}.sii' in names, f'Missing dealer entry for {model_key}'
            assert f'def/vehicle/bus_desktop/{model_key}.sii' in names, f'Missing desktop entry for {model_key}'
            bus_data = parsed[f'{folder}/data.sii'][f'vehicle.{coach_id}.coach']['attrs']
            assert bus_data['interior_camera'][0] == f'camera.interior.{coach_id}'
            fallbacks = dict(value.split('|', 1) for value in bus_data['fallback[]'])
            for category in ('chassis','cabin','interior','engine','transmission','paint_job','head_light',
                             'a_tire','a_disc','a_hub','a_nuts','b_tire','b_disc','b_hub','b_nuts'):
                parent = 'def/vehicle' if category.startswith(('a_', 'b_')) else folder
                units(f'{parent}/{category}/{fallbacks[category]}')
            bus_chassis = parsed[f'{folder}/chassis/{chassis_id}.sii'][f'{chassis_id}.{coach_id}.coach.chassis']['attrs']
            assert bus_chassis['suspension_class'][0] == 'bus'
            assert int(bus_chassis['passenger_capacity'][0]) > 0
            assert len(bus_chassis['residual_travel[]']) == coach_axles
            bus_int = parsed[f'{folder}/interior/rhd.sii'][f'rhd.{coach_id}.coach.interior']['attrs']
            assert bus_int.get('left_hand_traffic') == ['true'], f'{model_key}: missing left_hand_traffic: true'
            hl_attrs = parsed[f'{folder}/head_light/standard.sii'][f'std.{coach_id}.coach.head_light']['attrs']
            hl_pos = hl_attrs['reflectors_offset'][0]
            assert -6.5 <= float(hl_pos[2]) <= -2.5, f'{model_key}: implausible headlight Z {hl_pos}'
            lb_l, lb_r = hl_attrs['low_beam_left_rot'][0], hl_attrs['low_beam_right_rot'][0]
            assert float(lb_l[1]) <= float(lb_r[1]) + 1e-3 or float(lb_l[2]) <= 0.0, f'{model_key}: expected LHT headlight dip'
        assert bus_config_count == 2 * len(coach_keys), f'Expected {2 * len(coach_keys)} coach presets, found {bus_config_count}'
        assert not any(path.startswith('def/vehicle/bus_line/') for path in names), 'Coach jobs require boarding validation'
        model_checks={}
        coach_wheels_3 = {'wheel_a_0','wheel_a_1','wheel_a_2','wheel_a_3','wheel_b_0','wheel_b_1'}
        coach_wheels_2 = {'wheel_a_0','wheel_a_1','wheel_b_0','wheel_b_1'}
        models = [(model_key, 'coach', coach_wheels_2 if _coach_info(model_key)['axles'] == 2 else coach_wheels_3)
                  for model_key in coach_keys]
        models.append(('adl_e6m','truck',{'wheel_f_0_0','wheel_f_1_0','wheel_r_0_0','wheel_r_1_0','wheel_r_2_0','wheel_r_3_0'}))
        for model_key,kind,expected in models:
            path=f'vehicle/truck/{model_key}/{kind}.pmg'
            locators=compiled_locators(z.read(path))
            actual={name for name in locators if name.startswith('wheel_')}
            assert actual==expected, f'{model_key}/{kind}: compiled wheel locators {actual} differ from {expected}'
            positions=[locators[name] for name in sorted(actual)]
            axles = len(expected) // 2
            assert len({round(p[2],3) for p in positions})==axles, f'{model_key}/{kind}: wrong longitudinal axle positions'
            assert sum(p[0]<0 for p in positions)==axles and sum(p[0]>0 for p in positions)==axles
            model_checks[f'{model_key}_{kind}']=sorted(actual)
        dds_count=0
        for path in sorted(names):
            if not path.endswith('.dds'): continue
            blob=z.read(path)
            assert blob[:4]==b'DDS ', f'{path}: invalid DDS magic'
            h,w=struct.unpack_from('<II',blob,12)
            mips=struct.unpack_from('<I',blob,28)[0] or 1
            assert w>=4 and h>=4 and w%4==0 and h%4==0, f'{path}: invalid BC top-level dimensions {w}x{h}'
            assert w&(w-1)==0 and h&(h-1)==0, f'{path}: non power-of-two DDS'
            assert blob[84:88]==b'DX10', f'{path}: unexpected DDS format'
            fmt,dimension,array_size=struct.unpack_from('<II4xI',blob,128)
            assert fmt in (77,78) and dimension==3 and array_size==1, f'{path}: unexpected BC3 texture header'
            size=sum(max(1,(max(1,w>>i)+3)//4)*max(1,(max(1,h>>i)+3)//4)*16 for i in range(mips))
            assert len(blob)==148+size, f'{path}: truncated DDS ({len(blob)} vs {148+size})'
            dds_count+=1
        vehicle_models = [('adl_e6m', 'truck/adl.e6m', 'truck', 'e6m', 3)]
        for model_key in coach_keys:
            info = _coach_info(model_key)
            vehicle_models.append((model_key, f"bus/{info['coach_id']}.coach", 'coach', info['cabin'], info['axles']))
        for model_key, folder, kind, cabin, axles in vehicle_models:
            chassis_id = '4x2' if axles == 2 else '6x2'
            for category, model in ((f'chassis/{chassis_id}.sii', kind), (f'cabin/{cabin}.sii', kind), ('interior/rhd.sii', 'interior')):
                path = f'def/vehicle/{folder}/{category}'
                attrs = next(iter(parsed[path].values()))['attrs']
                expected = f'vehicle/truck/{model_key}/{model}.pmd'
                assert attrs['model'][0] == f'/{expected}', f'{path}: unexpected model path'
                check_model_variant(z.read(expected), attrs['variant'][0], path)
        report={'version':VERSION,'coach_models':len(coach_keys),'archive_crc':'passed','definition_syntax':'passed','global_unit_ids_unique':'passed','sii_files':len(parsed),'include_edges':len(includes),'truck_dealer_and_browser_presets':dealer_count,'native_coach_presets':bus_config_count,'preset_accessory_references':accessory_count,'truck_fallbacks':len(required),'camera_registrations':camera_registrations,'truck_axles':axle_count,'truck_wheel_pair_offsets':expected_wheels,'native_coach_suspension':'bus','coach_axle_wheel_coverage':'passed','rhd_lht_realism_checks':'passed','compiled_model_wheel_locators':model_checks,'compiled_dds_textures':dds_count,'dds_dimensions_and_payloads':'passed','single_lod_model_paths':'passed','game_runtime_verified':False}
        (ROOT/'outputs/E6M_ETS2/DEFINITION_CHECK.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        print(json.dumps(report,indent=2))

if __name__=='__main__': main()

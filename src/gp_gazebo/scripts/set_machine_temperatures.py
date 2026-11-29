#!/usr/bin/env python3
"""Edit static Gazebo machine hot-spot temperatures; restart Gazebo to apply.

Examples:
  python3 scripts/set_machine_temperatures.py --pump 65 --compressor 95 --cabinet 45
  python3 scripts/set_machine_temperatures.py --pump 110

Temperatures are Celsius at the CLI, saved as Kelvin in world SDF.
"""
import argparse
from pathlib import Path
from xml.etree import ElementTree as ET

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--world', type=Path, default=Path(__file__).resolve().parents[1]/'worlds'/'simple_building_world.sdf')
parser.add_argument('--pump', type=float, help='Pump hot-face temperature in Celsius')
parser.add_argument('--compressor', type=float, help='Compressor hot-face temperature in Celsius')
parser.add_argument('--cabinet', type=float, help='Cabinet drive-panel temperature in Celsius')
args = parser.parse_args()
updates = {'inspection_pump': args.pump, 'inspection_compressor': args.compressor, 'inspection_control_cabinet': args.cabinet}
if all(v is None for v in updates.values()):
    parser.error('Set at least one of --pump, --compressor, --cabinet')
if not args.world.is_file():
    parser.error(f'World not found: {args.world}')
tree = ET.parse(args.world)
for name, temp_c in updates.items():
    if temp_c is None: continue
    if not (-20 <= temp_c <= 170): parser.error(f'{name}: choose -20 to 170 C for this configured camera range')
    model = tree.find(f".//model[@name='{name}']")
    if model is None: parser.error(f'Missing world model {name}')
    vals = model.findall(".//visual/plugin[@name='gz::sim::systems::Thermal']/temperature")
    if len(vals) != 1: parser.error(f'Expected one hot spot on {name}, found {len(vals)}')
    vals[0].text = f'{temp_c + 273.15:.2f}'
    print(f'{name}: {temp_c:.1f} C = {temp_c+273.15:.2f} K')
try:
    ET.indent(tree, space='  ')
except AttributeError: pass
tree.write(args.world, encoding='utf-8', xml_declaration=True)
print('Updated', args.world)
print('Stop and relaunch the Gazebo world to apply the new temperatures.')

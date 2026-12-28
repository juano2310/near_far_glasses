"""KiCad 7 project file with the design rules (they live here, the .kicad_dru adds the special cases)"""
import json, pathlib
def project(path, name, rules, classes, patterns, severities=None):
    ds = dict(board=dict(design_settings=dict(
        defaults=dict(board_outline_line_width=0.05, copper_line_width=0.1, courtyard_line_width=0.05, fab_line_width=0.05, silk_line_width=0.12, silk_text_size_h=0.8, silk_text_size_v=0.8, silk_text_thickness=0.12),
        diff_pair_dimensions=[], drc_exclusions=[], meta=dict(version=2), rules=rules, rule_severities=severities or {}, track_widths=[0.0], via_dimensions=[]), layer_presets=[], viewports=[]),
        boards=[], libraries=dict(pinned_footprint_libs=[], pinned_symbol_libs=[]), meta=dict(filename=name+".kicad_pro", version=1),
        net_settings=dict(classes=classes, meta=dict(version=3), net_colors=None, netclass_assignments=None, netclass_patterns=[dict(netclass=c, pattern=p) for c, ps in patterns.items() for p in ps]),
        pcbnew=dict(last_paths={}, page_layout_descr_file=""), schematic=dict(legacy_lib_dir="", legacy_lib_list=[]), sheets=[], text_variables={})
    pathlib.Path(path).write_text(json.dumps(ds, indent=2))
def cls(name, track, clear=0.1, via=0.4, drill=0.2):
    return dict(name=name, clearance=clear, track_width=track, via_diameter=via, via_drill=drill, microvia_diameter=0.3, microvia_drill=0.1, bus_width=12, wire_width=6, diff_pair_width=0.12, diff_pair_gap=0.12, diff_pair_via_gap=0.25, line_style=0, pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)")

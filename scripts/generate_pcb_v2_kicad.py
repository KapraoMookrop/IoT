import os
import re
import math
import json
import uuid
import pathlib
import subprocess

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
SYM_DIR = pathlib.Path(r"C:\Program Files\KiCad\10.0\share\kicad\symbols")
FP_DIR = pathlib.Path(r"C:\Program Files\KiCad\10.0\share\kicad\footprints")
KICAD_CLI = pathlib.Path(r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe")

PROJ_DIR = ROOT_DIR / "pcb v2"
PROJ_NAME = "rs485_iso_exp"
OUT_PRO = PROJ_DIR / f"{PROJ_NAME}.kicad_pro"
OUT_SCH = PROJ_DIR / f"{PROJ_NAME}.kicad_sch"
OUT_PCB = PROJ_DIR / f"{PROJ_NAME}.kicad_pcb"

OUT_ERC = PROJ_DIR / "erc_report.rpt"
OUT_DRC = PROJ_DIR / "drc_report.rpt"
OUT_SCH_PDF = PROJ_DIR / f"{PROJ_NAME}_schematic.pdf"
OUT_PCB_SVG = PROJ_DIR / f"{PROJ_NAME}_pcb_bcu.svg"
OUT_3D_ISO = PROJ_DIR / f"{PROJ_NAME}_3d_iso.png"
OUT_3D_TOP = PROJ_DIR / f"{PROJ_NAME}_3d_top.png"

ROOT_SCH_UUID = "9b2a4c10-1122-4d33-9e44-aabbccddeeff"
SEED = 1000


def det_uuid(tag: str = "") -> str:
    global SEED
    SEED += 1
    key = tag if tag else f"item-{SEED}"
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"tharit-rs485-iso-exp-v2-{key}"))


def fmt(val: float) -> str:
    s = f"{val:.4f}".rstrip("0").rstrip(".")
    return s if s else "0"


def extract_block(txt: str, start_idx: int) -> str:
    depth = 0
    in_str = False
    esc = False
    for i in range(start_idx, len(txt)):
        ch = txt[i]
        if esc:
            esc = False
            continue
        if ch == "\\":
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if not in_str:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return txt[start_idx : i + 1]
    raise ValueError("Unbalanced S-expression")


def load_lib_symbol(lib_file: str, lib_prefix: str, sym_name: str) -> str:
    txt = (SYM_DIR / lib_file).read_text(encoding="utf-8")
    m = re.search(rf'\(symbol "{re.escape(sym_name)}"\s', txt)
    if not m:
        raise KeyError(f"Symbol {sym_name} not found in {lib_file}")
    blk = extract_block(txt, m.start())

    ext_m = re.search(r'\(extends "([^"]+)"\)', blk)
    if ext_m:
        parent_name = ext_m.group(1)
        pm = re.search(rf'\(symbol "{re.escape(parent_name)}"\s', txt)
        parent_blk = extract_block(txt, pm.start())
        child_props = {}
        for cp in re.finditer(r'\(property "([^"]+)"', blk):
            child_props[cp.group(1)] = extract_block(blk, cp.start())
        merged = parent_blk
        for pname, cprop_blk in child_props.items():
            pm_prop = re.search(rf'\(property "{re.escape(pname)}"', merged)
            if pm_prop:
                old_pblk = extract_block(merged, pm_prop.start())
                merged = merged.replace(old_pblk, cprop_blk, 1)
        flattened = merged.replace(
            f'(symbol "{parent_name}"', f'(symbol "{lib_prefix}:{sym_name}"', 1
        )
        flattened = flattened.replace(
            f'(symbol "{parent_name}_', f'(symbol "{sym_name}_'
        )
        return flattened
    else:
        return blk.replace(
            f'(symbol "{sym_name}"', f'(symbol "{lib_prefix}:{sym_name}"', 1
        )


# ==============================================================================
# SHARED COMPONENT & NET DEFINITIONS (100% PARITY BETWEEN SCH & PCB)
# ==============================================================================
COMP_REFS = [
    "J1", "U1", "J2", "JP2",
    "C1", "C2",
    "R1", "R2", "R3", "R4", "R5",
    "D1", "D2", "D3", "D4",
    "TP1", "TP2", "TP3", "TP4", "TP5", "TP6",
    "H1", "H2", "H3", "H4",
]
COMP_UUIDS = {ref: det_uuid(f"comp-{ref}") for ref in COMP_REFS}

NET_LIST = [
    "",
    "+5V",
    "+3V3",
    "TX",
    "RX",
    "DIR",
    "GND",
    "MOD_DE_RE",
    "AUX_GPIO",
    "Net-(D1-A)",
    "Net-(D2-A)",
    "Net-(D3-A)",
    "Net-(D4-A)",
    "unconnected-(JP2-Pin_3-Pad3)",
]
NET_IDS = {name: idx for idx, name in enumerate(NET_LIST)}

PAD_NETS = {
    "J1": {"1": "+5V", "2": "+3V3", "3": "TX", "4": "RX", "5": "DIR", "6": "GND"},
    # Real WeAct Studio RS485 ISO (CA-IS2092A) pinout (component-side UP, pins on left, top->bottom):
    # 1: RO (RX), 2: DE/RE (MOD_DE_RE), 3: DI (TX), 4: G (GND), 5: VIO (+3V3), 6: 5V (+5V)
    "U1": {"1": "RX", "2": "MOD_DE_RE", "3": "TX", "4": "GND", "5": "+3V3", "6": "+5V"},
    "J2": {"1": "+3V3", "2": "GND", "3": "TX", "4": "RX", "5": "DIR", "6": "AUX_GPIO"},
    "JP2": {"1": "DIR", "2": "MOD_DE_RE", "3": "unconnected-(JP2-Pin_3-Pad3)"},
    "C1": {"1": "+5V", "2": "GND"},
    "C2": {"1": "+5V", "2": "GND"},
    "R1": {"1": "+5V", "2": "Net-(D1-A)"},
    "D1": {"2": "Net-(D1-A)", "1": "GND"},
    "R2": {"1": "+3V3", "2": "Net-(D2-A)"},
    "D2": {"2": "Net-(D2-A)", "1": "GND"},
    "R3": {"1": "+3V3", "2": "Net-(D3-A)"},
    "D3": {"2": "Net-(D3-A)", "1": "TX"},
    "R4": {"1": "+3V3", "2": "Net-(D4-A)"},
    "D4": {"2": "Net-(D4-A)", "1": "RX"},
    "R5": {"1": "DIR", "2": "GND"},
    "TP1": {"1": "+5V"},
    "TP2": {"1": "+3V3"},
    "TP3": {"1": "TX"},
    "TP4": {"1": "RX"},
    "TP5": {"1": "DIR"},
    "TP6": {"1": "GND"},
    "H1": {},
    "H2": {},
    "H3": {},
    "H4": {},
}


# ==============================================================================
# PART 1: SCHEMATIC (.kicad_sch)
# ==============================================================================
class UnifiedSchematic:
    def __init__(self):
        self.lib_symbols = {}
        self.wires = []
        self.junctions = []
        self.no_connects = []
        self.labels = []
        self.texts = []
        self.rectangles = []
        self.symbols = []
        self.pwr_idx = 1

    def require_symbol(self, lib_file: str, lib_prefix: str, sym_name: str):
        full_id = f"{lib_prefix}:{sym_name}"
        if full_id not in self.lib_symbols:
            self.lib_symbols[full_id] = load_lib_symbol(lib_file, lib_prefix, sym_name)

    def w(self, x1, y1, x2, y2):
        if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
            return
        self.wires.append((x1, y1, x2, y2, det_uuid()))

    def pw(self, pts):
        for i in range(len(pts) - 1):
            self.w(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])

    def junc(self, x, y):
        self.junctions.append((x, y, det_uuid()))

    def nc(self, x, y):
        self.no_connects.append((x, y, det_uuid()))

    def label(self, name, x, y, rot=0, just="left bottom"):
        self.labels.append((name, x, y, rot, just, det_uuid()))

    def text(self, txt, x, y, size=1.4, bold=False, just="left top"):
        self.texts.append((txt, x, y, size, bold, just, det_uuid()))

    def box(self, x1, y1, x2, y2):
        self.rectangles.append((x1, y1, x2, y2, det_uuid()))

    def comp(
        self,
        lib_id,
        ref,
        value,
        x,
        y,
        rot=0,
        mirror="",
        footprint="",
        ref_off=(0.0, -5.08),
        val_off=(0.0, 5.08),
        prop_rot=None,
        hide_val=False,
        comp_uuid=None,
    ):
        uid = comp_uuid if comp_uuid else det_uuid()
        rx, ry = x + ref_off[0], y + ref_off[1]
        vx, vy = x + val_off[0], y + val_off[1]
        pr = (90 if rot == 90 else 0) if prop_rot is None else prop_rot
        self.symbols.append(
            {
                "lib_id": lib_id,
                "ref": ref,
                "value": value,
                "x": x,
                "y": y,
                "rot": rot,
                "mirror": mirror,
                "prop_rot": pr,
                "footprint": footprint,
                "rx": rx,
                "ry": ry,
                "vx": vx,
                "vy": vy,
                "hide_val": hide_val,
                "uuid": uid,
            }
        )

    def pwr(self, lib_id, value, x, y, rot=0):
        ref = f"#PWR{self.pwr_idx:03d}"
        self.pwr_idx += 1
        self.comp(
            lib_id,
            ref,
            value,
            x,
            y,
            rot=rot,
            ref_off=(0, -3.81),
            val_off=(0, 3.81 if rot == 180 else -2.54),
            prop_rot=0,
        )

    def render(self) -> str:
        lines = [
            '(kicad_sch',
            '\t(version 20250114)',
            '\t(generator "eeschema")',
            '\t(generator_version "10.0")',
            f'\t(uuid "{ROOT_SCH_UUID}")',
            '\t(paper "A3")',
            '\t(title_block',
            '\t\t(title "THARIT-IoT RS485 Isolated Expansion (ISORS485 Module V1 Carrier)")',
            '\t\t(date "2026-12-14")',
            '\t\t(rev "0.1")',
            '\t\t(company "THARIT-IoT / Group 01")',
            '\t\t(comment 1 "Single-Layer 100% THT Carrier PCB for ISORS485 Module V1 (CA-IS2092A)")',
            '\t\t(comment 2 "Includes J1 Host, J2 AUX, JP2 DIR Selector, LEDs (PWR/VIO/TX/RX), TP1-TP6")',
            '\t)',
            '\t(lib_symbols',
        ]
        for sym_txt in self.lib_symbols.values():
            lines.append("\t\t" + sym_txt.replace("\n", "\n\t\t"))
        lines.append("\t)")

        for x1, y1, x2, y2, uid in self.rectangles:
            lines.extend([
                "\t(rectangle",
                f"\t\t(start {fmt(x1)} {fmt(y1)})",
                f"\t\t(end {fmt(x2)} {fmt(y2)})",
                "\t\t(stroke (width 0.25) (type dash))",
                "\t\t(fill (type none))",
                f'\t\t(uuid "{uid}")',
                "\t)",
            ])

        for txt, x, y, size, bold, just, uid in self.texts:
            esc_txt = txt.replace('"', '\\"').replace("\n", "\\n")
            b_str = " (bold yes)" if bold else ""
            lines.extend([
                f'\t(text "{esc_txt}"',
                "\t\t(exclude_from_sim no)",
                f"\t\t(at {fmt(x)} {fmt(y)} 0)",
                "\t\t(effects",
                f"\t\t\t(font (size {fmt(size)} {fmt(size)}){b_str})",
                f"\t\t\t(justify {just})",
                "\t\t)",
                f'\t\t(uuid "{uid}")',
                "\t)",
            ])

        for x1, y1, x2, y2, uid in self.wires:
            lines.extend([
                "\t(wire",
                f"\t\t(pts (xy {fmt(x1)} {fmt(y1)}) (xy {fmt(x2)} {fmt(y2)}))",
                "\t\t(stroke (width 0) (type default))",
                f'\t\t(uuid "{uid}")',
                "\t)",
            ])

        for x, y, uid in self.junctions:
            lines.extend([
                "\t(junction",
                f"\t\t(at {fmt(x)} {fmt(y)})",
                "\t\t(diameter 0)",
                "\t\t(color 0 0 0 0)",
                f'\t\t(uuid "{uid}")',
                "\t)",
            ])

        for x, y, uid in self.no_connects:
            lines.extend([
                "\t(no_connect",
                f"\t\t(at {fmt(x)} {fmt(y)})",
                f'\t\t(uuid "{uid}")',
                "\t)",
            ])

        for name, x, y, rot, just, uid in self.labels:
            lines.extend([
                f'\t(label "{name}"',
                f"\t\t(at {fmt(x)} {fmt(y)} {rot})",
                "\t\t(fields_autoplaced yes)",
                "\t\t(effects",
                "\t\t\t(font (size 1.27 1.27))",
                f"\t\t\t(justify {just})",
                "\t\t)",
                f'\t\t(uuid "{uid}")',
                "\t)",
            ])

        for s in self.symbols:
            mir = f"\n\t\t(mirror {s['mirror']})" if s["mirror"] else ""
            ref_hide = "\n\t\t\t\t(hide yes)" if s["ref"].startswith("#") else ""
            val_hide = "\n\t\t\t\t(hide yes)" if s["hide_val"] else ""
            lines.extend([
                "\t(symbol",
                f'\t\t(lib_id "{s["lib_id"]}")',
                f'\t\t(at {fmt(s["x"])} {fmt(s["y"])} {s["rot"]}){mir}',
                "\t\t(unit 1)",
                "\t\t(exclude_from_sim no)",
                "\t\t(in_bom yes)",
                "\t\t(on_board yes)",
                "\t\t(dnp no)",
                f'\t\t(uuid "{s["uuid"]}")',
                f'\t\t(property "Reference" "{s["ref"]}"',
                f'\t\t\t(at {fmt(s["rx"])} {fmt(s["ry"])} {s["prop_rot"]})',
                "\t\t\t(effects",
                "\t\t\t\t(font (size 1.27 1.27))",
                f"\t\t\t\t(justify left){ref_hide}",
                "\t\t\t)",
                "\t\t)",
                f'\t\t(property "Value" "{s["value"]}"',
                f'\t\t\t(at {fmt(s["vx"])} {fmt(s["vy"])} {s["prop_rot"]})',
                "\t\t\t(effects",
                "\t\t\t\t(font (size 1.27 1.27))",
                f"\t\t\t\t(justify left){val_hide}",
                "\t\t\t)",
                "\t\t)",
                f'\t\t(property "Footprint" "{s["footprint"]}"',
                f'\t\t\t(at {fmt(s["x"])} {fmt(s["y"])} 0)',
                "\t\t\t(effects (font (size 1.27 1.27)) (hide yes))",
                "\t\t)",
                '\t\t(property "Datasheet" "~"',
                f'\t\t\t(at {fmt(s["x"])} {fmt(s["y"])} 0)',
                "\t\t\t(effects (font (size 1.27 1.27)) (hide yes))",
                "\t\t)",
                "\t\t(instances",
                f'\t\t\t(project "{PROJ_NAME}"',
                f'\t\t\t\t(path "/{ROOT_SCH_UUID}"',
                f'\t\t\t\t\t(reference "{s["ref"]}")',
                "\t\t\t\t\t(unit 1)",
                "\t\t\t\t)",
                "\t\t\t)",
                "\t\t)",
                "\t)",
            ])

        lines.extend([
            "\t(sheet_instances",
            '\t\t(path "/"',
            '\t\t\t(page "1")',
            "\t\t)",
            "\t)",
            ")",
        ])
        return "\n".join(lines) + "\n"


def build_schematic() -> str:
    sch = UnifiedSchematic()
    sch.require_symbol("Connector_Generic.kicad_sym", "Connector_Generic", "Conn_01x06")
    sch.require_symbol("Connector_Generic.kicad_sym", "Connector_Generic", "Conn_01x03")
    sch.require_symbol("Connector.kicad_sym", "Connector", "TestPoint")
    sch.require_symbol("Device.kicad_sym", "Device", "R")
    sch.require_symbol("Device.kicad_sym", "Device", "C")
    sch.require_symbol("Device.kicad_sym", "Device", "C_Polarized")
    sch.require_symbol("Device.kicad_sym", "Device", "LED")
    sch.require_symbol("Mechanical.kicad_sym", "Mechanical", "MountingHole")
    sch.require_symbol("power.kicad_sym", "power", "+5V")
    sch.require_symbol("power.kicad_sym", "power", "+3V3")
    sch.require_symbol("power.kicad_sym", "power", "GND")
    sch.require_symbol("power.kicad_sym", "power", "PWR_FLAG")

    # Unified Wire-Connected Schematic (all components wired directly onto shared buses!)
    sch.box(22.86, 27.94, 368.30, 195.58)
    sch.text("THARIT-IoT RS485 ISOLATED EXPANSION — UNIFIED SCHEMATIC (WeAct ISORS485 V1)", 27.94, 30.48, size=1.8, bold=True)

    # Main Horizontal Buses (2-Layer PCB, clean continuous buses!)
    Y_5V = 43.18
    Y_3V3 = 50.80
    Y_TX = 144.78
    Y_RX = 152.40
    Y_DIR = 160.02
    Y_GND = 175.26

    sch.w(58.42, Y_5V, 304.80, Y_5V)
    sch.w(63.50, Y_3V3, 314.96, Y_3V3)
    sch.w(76.20, Y_TX, 320.04, Y_TX)
    sch.w(71.12, Y_RX, 325.12, Y_RX)
    sch.w(66.04, Y_DIR, 284.48, Y_DIR)
    sch.w(58.42, Y_GND, 335.28, Y_GND)

    sch.pwr("power:+5V", "+5V", 208.28, Y_5V, 0)
    sch.pwr("power:PWR_FLAG", "PWR_FLAG", 58.42, Y_5V, 0)
    sch.junc(208.28, Y_5V)

    sch.pwr("power:+3V3", "+3V3", 127.00, Y_3V3, 0)
    sch.pwr("power:PWR_FLAG", "PWR_FLAG", 63.50, Y_3V3, 0)
    sch.junc(127.00, Y_3V3)

    sch.label("TX", 80.01, Y_TX, 0)
    sch.label("RX", 80.01, Y_RX, 0)
    sch.label("DIR", 80.01, Y_DIR, 0)

    sch.pwr("power:GND", "GND", 58.42, Y_GND + 5.08, 0)
    sch.w(58.42, Y_GND, 58.42, Y_GND + 5.08)
    sch.pwr("power:PWR_FLAG", "PWR_FLAG", 63.50, Y_GND, 0)
    sch.junc(63.50, Y_GND)

    # 1. J1 (Host ESP32-S3, 1x6, pins at x=50.80, y=86.36..99.06)
    sch.comp(
        "Connector_Generic:Conn_01x06", "J1", "HOST_ESP32",
        45.72, 91.44, 0, mirror="y",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical",
        ref_off=(-5.08, -11.43), val_off=(-5.08, 10.16), comp_uuid=COMP_UUIDS["J1"]
    )
    # Connect J1 pins directly to buses
    sch.pw([(50.80, 86.36), (58.42, 86.36), (58.42, Y_5V)])
    sch.pw([(50.80, 88.90), (63.50, 88.90), (63.50, Y_3V3)])
    sch.pw([(50.80, 91.44), (76.20, 91.44), (76.20, Y_TX)])
    sch.pw([(50.80, 93.98), (71.12, 93.98), (71.12, Y_RX)])
    sch.pw([(50.80, 96.52), (66.04, 96.52), (66.04, Y_DIR)])
    sch.pw([(50.80, 99.06), (58.42, 99.06), (58.42, Y_GND)])

    # 2. Power Decoupling C1 (10uF) & C2 (100nF) between +5V and GND buses
    sch.comp(
        "Device:C_Polarized", "C1", "10uF",
        86.36, 101.60, 0,
        footprint="Capacitor_THT:CP_Radial_D5.0mm_P2.50mm",
        ref_off=(2.54, -1.27), val_off=(2.54, 1.27), comp_uuid=COMP_UUIDS["C1"]
    )
    sch.w(86.36, Y_5V, 86.36, 97.79)
    sch.junc(86.36, Y_5V)
    sch.w(86.36, 105.41, 86.36, Y_GND)
    sch.junc(86.36, Y_GND)

    sch.comp(
        "Device:C", "C2", "100nF",
        99.06, 101.60, 0,
        footprint="Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm",
        ref_off=(2.54, -1.27), val_off=(2.54, 1.27), comp_uuid=COMP_UUIDS["C2"]
    )
    sch.w(99.06, Y_5V, 99.06, 97.79)
    sch.junc(99.06, Y_5V)
    sch.w(99.06, 105.41, 99.06, Y_GND)
    sch.junc(99.06, Y_GND)

    # 3. Status LEDs D1..D4 & Resistors R1..R4 wired directly to buses
    led_specs = [
        ("R1", "1.5k", "D1", "PWR_5V", Y_5V, Y_GND, 114.30),
        ("R2", "1k", "D2", "VIO_3V3", Y_3V3, Y_GND, 127.00),
        ("R3", "1k", "D3", "TX_LED", Y_3V3, Y_TX, 139.70),
        ("R4", "1k", "D4", "RX_LED", Y_3V3, Y_RX, 152.40),
    ]
    for r_ref, r_val, d_ref, d_val, top_y, bot_y, lx in led_specs:
        sch.w(lx, top_y, lx, 68.58)
        sch.junc(lx, top_y)
        sch.comp(
            "Device:R", r_ref, r_val,
            lx, 72.39, 0,
            footprint="Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
            ref_off=(2.0, -1.0), val_off=(2.0, 1.5), comp_uuid=COMP_UUIDS[r_ref]
        )
        sch.w(lx, 76.20, lx, 81.28)
        sch.comp(
            "Device:LED", d_ref, d_val,
            lx, 85.09, 270,
            footprint="LED_THT:LED_D3.0mm",
            ref_off=(2.5, -1.0), val_off=(2.5, 1.5), prop_rot=0, comp_uuid=COMP_UUIDS[d_ref]
        )
        sch.w(lx, 88.90, lx, bot_y)
        sch.junc(lx, bot_y)

    # 4. R5 (10k Pulldown on DIR) & JP2 (DIR Selector)
    sch.comp(
        "Device:R", "R5", "10k",
        167.64, 167.64, 0,
        footprint="Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
        ref_off=(2.54, -1.27), val_off=(2.54, 1.27), comp_uuid=COMP_UUIDS["R5"]
    )
    sch.w(167.64, Y_DIR, 167.64, 163.83)
    sch.junc(167.64, Y_DIR)
    sch.w(167.64, 171.45, 167.64, Y_GND)
    sch.junc(167.64, Y_GND)

    sch.comp(
        "Connector_Generic:Conn_01x03", "JP2", "DIR_SEL",
        180.34, 111.76, 0, mirror="y",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
        ref_off=(-5.08, -6.35), val_off=(-5.08, 6.35), comp_uuid=COMP_UUIDS["JP2"]
    )
    # JP2 pins at x=185.42, y=109.22 (1:DIR), 111.76 (2:MOD_DE_RE), 114.30 (3:NC)
    sch.pw([(185.42, 109.22), (195.58, 109.22), (195.58, Y_DIR)])
    sch.junc(195.58, Y_DIR)
    sch.nc(185.42, 114.30)

    # 5. U1 ISORS485 Module V1 (Real WeAct Pinout: 1:RO, 2:DE/RE, 3:DI, 4:G, 5:VIO, 6:5V)
    sch.comp(
        "Connector_Generic:Conn_01x06", "U1", "ISORS485_Module_V1",
        241.30, 114.30, 0,
        footprint="Connector_PinSocket_2.54mm:PinSocket_1x06_P2.54mm_Vertical",
        ref_off=(-2.54, -11.43), val_off=(-2.54, 10.16), comp_uuid=COMP_UUIDS["U1"]
    )
    # U1 pins at x=236.22, y=109.22, 111.76, 114.30, 116.84, 119.38, 121.92
    # Pin 1: RO (RX) -> RX bus
    sch.pw([(236.22, 109.22), (228.60, 109.22), (228.60, Y_RX)])
    sch.junc(228.60, Y_RX)
    # Pin 2: DE/RE -> JP2:2
    sch.w(185.42, 111.76, 236.22, 111.76)
    sch.label("MOD_DE_RE", 210.82, 111.76, 0)
    # Pin 3: DI (TX) -> TX bus
    sch.pw([(236.22, 114.30), (223.52, 114.30), (223.52, Y_TX)])
    sch.junc(223.52, Y_TX)
    # Pin 4: G (GND) -> GND bus
    sch.pw([(236.22, 116.84), (218.44, 116.84), (218.44, Y_GND)])
    sch.junc(218.44, Y_GND)
    # Pin 5: VIO (+3V3) -> +3V3 bus
    sch.pw([(236.22, 119.38), (213.36, 119.38), (213.36, Y_3V3)])
    sch.junc(213.36, Y_3V3)
    # Pin 6: 5V (+5V) -> +5V bus
    sch.pw([(236.22, 121.92), (208.28, 121.92), (208.28, Y_5V)])
    sch.junc(208.28, Y_5V)

    # 6. J2 AUX (1x6, pins at x=287.02, y=86.36..99.06) wired directly to buses
    sch.comp(
        "Connector_Generic:Conn_01x06", "J2", "J2_AUX",
        281.94, 91.44, 0, mirror="y",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical",
        ref_off=(-5.08, -11.43), val_off=(-5.08, 10.16), comp_uuid=COMP_UUIDS["J2"]
    )
    sch.pw([(287.02, 86.36), (294.64, 86.36), (294.64, Y_3V3)])
    sch.junc(294.64, Y_3V3)
    sch.pw([(287.02, 88.90), (299.72, 88.90), (299.72, Y_GND)])
    sch.junc(299.72, Y_GND)
    sch.pw([(287.02, 91.44), (294.64, 91.44), (294.64, Y_TX)])
    sch.junc(294.64, Y_TX)
    sch.pw([(287.02, 93.98), (289.56, 93.98), (289.56, Y_RX)])
    sch.junc(289.56, Y_RX)
    sch.pw([(287.02, 96.52), (284.48, 96.52), (284.48, Y_DIR)])
    sch.junc(284.48, Y_DIR)
    sch.w(287.02, 99.06, 292.10, 99.06)
    sch.label("AUX_GPIO", 292.10, 99.06, 0)
    sch.nc(292.10, 99.06)

    # 7. Test Points (TP1-TP6) wired directly to buses
    tps = [
        ("TP1", "5V", Y_5V, 304.80, 66.04),
        ("TP2", "3V3", Y_3V3, 314.96, 66.04),
        ("TP3", "TX", Y_TX, 320.04, 129.54),
        ("TP4", "RX", Y_RX, 325.12, 129.54),
        ("TP5", "DIR", Y_DIR, 265.43, 144.78),
        ("TP6", "GND", Y_GND, 335.28, 129.54),
    ]
    for tp_ref, tp_val, bus_y, tx, ty in tps:
        sch.comp(
            "Connector:TestPoint", tp_ref, tp_val,
            tx, ty, 0,
            footprint="TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm",
            ref_off=(1.5, -1.27), val_off=(1.5, 1.27), prop_rot=0, comp_uuid=COMP_UUIDS[tp_ref]
        )
        sch.w(tx, ty, tx, bus_y)
        if tp_ref == "TP5":
            sch.junc(tx, bus_y)

    # 8. Mounting Holes (H1-H4)
    for idx, href in enumerate(["H1", "H2", "H3", "H4"]):
        sch.comp(
            "Mechanical:MountingHole", href, "M3",
            312.42 + idx * 12.70, 185.42, 0,
            footprint="MountingHole:MountingHole_3.2mm_M3",
            ref_off=(0, -3.81), val_off=(0, 3.81), comp_uuid=COMP_UUIDS[href]
        )

    return sch.render()


# ==============================================================================
# PART 2: SINGLE-LAYER (B.Cu ONLY) THT PCB (.kicad_pcb) - 70.0 x 50.0 mm
# ==============================================================================
X0, Y0 = 100.0, 100.0
BW, BH = 70.0, 50.0

LOGO1_PATH = pathlib.Path(r"C:\Users\chatc\.gemini\antigravity\brain\4280fd1f-db92-4e91-9cd8-081d1756a25d\.user_uploaded\media_1797248101775_3e9da0b3.jpg")
LOGO2_PATH = pathlib.Path(r"C:\Users\chatc\.gemini\antigravity\brain\4280fd1f-db92-4e91-9cd8-081d1756a25d\.user_uploaded\media_1797248110585_8dec9c56.jpg")


def image_to_silk_rects(img_path: pathlib.Path, cx: float, cy: float, target_w_mm: float, mode: str = "luma", layer: str = "F.SilkS", px_res: int = 110) -> list:
    from PIL import Image
    im = Image.open(img_path).convert("RGB")
    w, h = im.size
    new_w = px_res
    new_h = max(1, int(round(px_res * h / w)))
    im = im.resize((new_w, new_h), Image.Resampling.LANCZOS)
    pix = im.load()

    grid = [[False] * new_w for _ in range(new_h)]
    for y in range(new_h):
        for x in range(new_w):
            r, g, b = pix[x, y]
            if mode == "luma":
                # Circular THARIT badge: keep silver/white ring, text & traces
                luma = 0.299 * r + 0.587 * g + 0.114 * b
                grid[y][x] = luma > 145
            else:
                # IT CTC banner: keep red IT, navy INFORMATION, gray TECHNOLOGY, white text, and green/blue/red bars
                mx = max(r, g, b)
                grid[y][x] = (mx > 60) or (b > 45)

    pw = target_w_mm / new_w
    ph = pw
    target_h_mm = new_h * ph
    ox = cx - target_w_mm / 2.0
    oy = cy - target_h_mm / 2.0

    rects = []
    for y in range(new_h):
        x = 0
        while x < new_w:
            if grid[y][x]:
                x_start = x
                while x < new_w and grid[y][x]:
                    x += 1
                x1 = ox + x_start * pw
                x2 = ox + x * pw
                y1 = oy + y * ph
                y2 = oy + (y + 1) * ph
                rects.append(
                    f'\t(gr_rect (start {fmt(x1)} {fmt(y1)}) (end {fmt(x2)} {fmt(y2)}) '
                    f'(stroke (width 0.01) (type solid)) (fill yes) (layer "{layer}") (uuid "{det_uuid()}"))'
                )
            else:
                x += 1
    return rects


def load_footprint_instance(
    lib_dir: str,
    mod_file: str,
    lib_prefix: str,
    ref: str,
    val: str,
    dx: float,
    dy: float,
    rot: float,
    pad_nets: dict,
    comp_uuid: str = None,
):
    mod_path = FP_DIR / lib_dir / mod_file
    raw = mod_path.read_text(encoding="utf-8")
    mod_name = mod_file.replace(".kicad_mod", "")

    wx, wy = X0 + dx, Y0 + dy
    rad = math.radians(rot)
    cos_a, sin_a = math.cos(rad), math.sin(rad)

    pad_coords = {}
    for pm in re.finditer(r'\(pad\s+"([^"]+)"\s+\w+\s+\w+\s+\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)', raw):
        pnum = pm.group(1)
        lx, ly = float(pm.group(2)), float(pm.group(3))
        px = wx + lx * cos_a + ly * sin_a
        py = wy - lx * sin_a + ly * cos_a
        if pnum and pnum not in pad_coords:
            pad_coords[pnum] = (round(px, 4), round(py, 4))

    inner_start = raw.find("\n") + 1
    inner = raw[inner_start:].rstrip()
    if inner.endswith(")"):
        inner = inner[:-1].rstrip()
    inner = re.sub(r"^\s*\(version\s+\d+\)\s*\n", "", inner, flags=re.M)
    inner = re.sub(r'^\s*\(generator\s+"[^"]*"\)\s*\n', "", inner, flags=re.M)
    inner = re.sub(r'^\s*\(generator_version\s+"[^"]*"\)\s*\n', "", inner, flags=re.M)
    inner = re.sub(r'^\s*\(layer\s+"F\.Cu"\)\s*\n', "", inner, flags=re.M)

    inner = re.sub(
        r'(\(property\s+"Reference"\s+")[^"]*(")',
        rf"\g<1>{ref}\g<2>",
        inner,
        count=1,
    )
    inner = re.sub(
        r'(\(property\s+"Value"\s+")[^"]*(")',
        rf"\g<1>{val}\g<2>",
        inner,
        count=1,
    )

    rm = re.search(r'\(property\s+"Reference"\s+', inner)
    if rm:
        old_rblk = extract_block(inner, rm.start())
        if "(hide yes)" not in old_rblk:
            new_rblk = old_rblk[:-1].rstrip() + "\n\t\t(hide yes)\n\t)"
            inner = inner[: rm.start()] + new_rblk + inner[rm.start() + len(old_rblk) :]

    if ref.startswith("H"):
        inner = re.sub(r'\(fp_text\s+user\s+"\$\{REFERENCE\}".*?\n\t\)', "", inner, flags=re.S)

    pos = 0
    out_chunks = []
    for pm in re.finditer(r'\(pad\s+"([^"]*)"\s+', inner):
        if pm.start() < pos:
            continue
        out_chunks.append(inner[pos : pm.start()])
        pblk = extract_block(inner, pm.start())
        pnum = pm.group(1)

        def rot_pad_at(am):
            plx, ply = am.group(1), am.group(2)
            orig_ang = float(am.group(3)) if am.group(3) else 0.0
            new_ang = (orig_ang + rot) % 360.0
            if new_ang != 0.0:
                return f"(at {plx} {ply} {fmt(new_ang)})"
            return f"(at {plx} {ply})"

        pblk = re.sub(
            r'\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)',
            rot_pad_at,
            pblk,
            count=1,
        )
        net_name = pad_nets.get(pnum, "")
        if net_name:
            nid = NET_IDS[net_name]
            net_line = f'\n\t\t\t(net {nid} "{net_name}")'
            pblk = pblk[:-1].rstrip() + f"{net_line}\n\t\t\t(uuid \"{det_uuid()}\")\n\t\t)"
        else:
            pblk = pblk[:-1].rstrip() + f'\n\t\t\t(uuid "{det_uuid()}")\n\t\t)'
        out_chunks.append(pblk)
        pos = pm.start() + len(extract_block(inner, pm.start()))
    out_chunks.append(inner[pos:])
    inner_patched = "".join(out_chunks)

    uid = comp_uuid if comp_uuid else det_uuid()
    fp_str = (
        f'\t(footprint "{lib_prefix}:{mod_name}"\n'
        f'\t\t(layer "F.Cu")\n'
        f'\t\t(uuid "{uid}")\n'
        f'\t\t(at {fmt(wx)} {fmt(wy)} {fmt(rot)})\n'
        f'\t\t(path "/{ROOT_SCH_UUID}/{uid}")\n'
        f"{inner_patched}\n"
        f"\t)"
    )
    return fp_str, pad_coords


def build_pcb() -> str:
    fps = []
    pads = {}

    def add_fp(lib_dir, mod_file, lib_prefix, ref, val, dx, dy, rot):
        fp_s, pc = load_footprint_instance(
            lib_dir, mod_file, lib_prefix, ref, val, dx, dy, rot,
            PAD_NETS[ref], COMP_UUIDS[ref]
        )
        fps.append(fp_s)
        pads[ref] = pc

    # Mounting Holes (M3, 3.2mm drill) for 70x50mm board
    add_fp("MountingHole.pretty", "MountingHole_3.2mm_M3.kicad_mod", "MountingHole", "H1", "M3", 3.5, 3.5, 0)
    add_fp("MountingHole.pretty", "MountingHole_3.2mm_M3.kicad_mod", "MountingHole", "H2", "M3", 66.5, 3.5, 0)
    add_fp("MountingHole.pretty", "MountingHole_3.2mm_M3.kicad_mod", "MountingHole", "H3", "M3", 3.5, 46.5, 0)
    add_fp("MountingHole.pretty", "MountingHole_3.2mm_M3.kicad_mod", "MountingHole", "H4", "M3", 66.5, 46.5, 0)

    # J1 Host Header (left)
    add_fp("Connector_PinHeader_2.54mm.pretty", "PinHeader_1x06_P2.54mm_Vertical.kicad_mod", "Connector_PinHeader_2.54mm", "J1", "HOST_ESP32", 7.5, 13.0, 0)

    # JP2 Selector (1x3 horizontal at x=15.0, y=23.16)
    add_fp("Connector_PinHeader_2.54mm.pretty", "PinHeader_1x03_P2.54mm_Vertical.kicad_mod", "Connector_PinHeader_2.54mm", "JP2", "DIR_SEL", 15.0, 23.16, 90)

    # U1 ISORS485 Module V1 Socket
    add_fp("Connector_PinSocket_2.54mm.pretty", "PinSocket_1x06_P2.54mm_Vertical.kicad_mod", "Connector_PinSocket_2.54mm", "U1", "ISORS485_Module_V1", 28.5, 13.0, 0)

    # C1 & C2 above +5V rail
    add_fp("Capacitor_THT.pretty", "CP_Radial_D5.0mm_P2.50mm.kicad_mod", "Capacitor_THT", "C1", "10uF", 14.5, 9.0, 0)
    add_fp("Capacitor_THT.pretty", "C_Disc_D5.0mm_W2.5mm_P5.00mm.kicad_mod", "Capacitor_THT", "C2", "100nF", 20.5, 9.0, 0)

    # R1 horizontal at y=39.0, R2..R5 vertical at y=29.2 (20.6, 26.6, 32.6, 38.6), D2, D4(RX), D3(TX) at y=44.6
    add_fp("Resistor_THT.pretty", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal.kicad_mod", "Resistor_THT", "R1", "1.5k", 3.2, 39.0, 0)
    add_fp("Resistor_THT.pretty", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal.kicad_mod", "Resistor_THT", "R2", "1k", 20.6, 29.2, 270)
    add_fp("Resistor_THT.pretty", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal.kicad_mod", "Resistor_THT", "R4", "1k", 26.6, 29.2, 270)
    add_fp("Resistor_THT.pretty", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal.kicad_mod", "Resistor_THT", "R3", "1k", 32.6, 29.2, 270)

    add_fp("LED_THT.pretty", "LED_D3.0mm.kicad_mod", "LED_THT", "D1", "PWR_5V", 8.0, 43.5, 0)
    add_fp("LED_THT.pretty", "LED_D3.0mm.kicad_mod", "LED_THT", "D2", "VIO_3V3", 20.6, 44.6, 90)
    add_fp("LED_THT.pretty", "LED_D3.0mm.kicad_mod", "LED_THT", "D4", "RX_LED", 26.6, 44.6, 90)
    add_fp("LED_THT.pretty", "LED_D3.0mm.kicad_mod", "LED_THT", "D3", "TX_LED", 32.6, 44.6, 90)

    # R5 10k Pulldown on DIR
    add_fp("Resistor_THT.pretty", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal.kicad_mod", "Resistor_THT", "R5", "10k", 38.6, 29.2, 270)

    # TP1..TP6
    tp_specs = [
        ("TP5", "DIR", 43.4, 35.0),
        ("TP1", "5V", 46.6, 35.0),
        ("TP2", "3V3", 49.8, 35.0),
        ("TP6", "GND", 53.0, 35.0),
        ("TP3", "TX", 56.2, 35.0),
        ("TP4", "RX", 59.4, 35.0),
    ]
    for tp_ref, tp_val, tx, ty in tp_specs:
        add_fp("TestPoint.pretty", "TestPoint_THTPad_D2.0mm_Drill1.0mm.kicad_mod", "TestPoint", tp_ref, tp_val, tx, ty, 0)

    # J2 AUX (1x6 horizontal at bottom-right, rot=90)
    add_fp("Connector_PinHeader_2.54mm.pretty", "PinHeader_1x06_P2.54mm_Vertical.kicad_mod", "Connector_PinHeader_2.54mm", "J2", "J2_AUX", 46.80, 42.5, 90)

    # 2-Layer Tracks (B.Cu + F.Cu, zero jumpers!)
    tracks = []

    def seg(pts, net_name, width=0.5, layer="B.Cu"):
        nid = NET_IDS[net_name]
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
                continue
            tracks.append(
                f'\t(segment (start {fmt(x1)} {fmt(y1)}) (end {fmt(x2)} {fmt(y2)}) '
                f'(width {fmt(width)}) (layer "{layer}") (net {nid}) (uuid "{det_uuid()}"))'
            )

    def via(dx, dy, net_name, size=0.8, drill=0.4):
        nid = NET_IDS[net_name]
        tracks.append(
            f'\t(via (at {fmt(X0 + dx)} {fmt(Y0 + dy)}) (size {fmt(size)}) (drill {fmt(drill)}) '
            f'(layers "F.Cu" "B.Cu") (net {nid}) (uuid "{det_uuid()}"))'
        )

    def pt(ref, pnum):
        return pads[ref][pnum]

    # 1. +5V
    seg([pt("J1", "1"), (X0 + 14.5, Y0 + 13.0), pt("C1", "1")], "+5V", 0.55, "B.Cu")
    seg([pt("C1", "1"), (X0 + 14.5, Y0 + 11.2), (X0 + 20.5, Y0 + 11.2), pt("C2", "1")], "+5V", 0.55, "B.Cu")
    seg([pt("J1", "1"), (X0 + 2.2, Y0 + 13.0), (X0 + 2.2, Y0 + 39.0), pt("R1", "1")], "+5V", 0.55, "B.Cu")
    seg([pt("J1", "1"), (X0 + 3.8, Y0 + 13.0), (X0 + 3.8, Y0 + 33.4), (X0 + 46.6, Y0 + 33.4), pt("TP1", "1")], "+5V", 0.45, "F.Cu")
    seg([pt("TP1", "1"), (X0 + 46.6, Y0 + 25.70), pt("U1", "6")], "+5V", 0.55, "F.Cu")

    # 2. +3V3
    seg([pt("J1", "2"), (X0 + 5.6, Y0 + 15.54), (X0 + 5.6, Y0 + 29.2), pt("R2", "1")], "+3V3", 0.45, "F.Cu")
    seg([pt("R2", "1"), pt("R4", "1"), pt("R3", "1")], "+3V3", 0.45, "B.Cu")
    seg([pt("R3", "1"), (X0 + 32.6, Y0 + 26.65)], "+3V3", 0.45, "F.Cu")
    via(32.6, 26.65, "+3V3")
    seg([(X0 + 32.6, Y0 + 26.65), (X0 + 32.6, Y0 + 23.16), pt("U1", "5")], "+3V3", 0.45, "B.Cu")
    seg([pt("U1", "5"), (X0 + 49.8, Y0 + 23.16), pt("TP2", "1")], "+3V3", 0.45, "B.Cu")
    seg([pt("TP2", "1"), (X0 + 49.8, Y0 + 36.6), (X0 + 46.80, Y0 + 36.6), pt("J2", "1")], "+3V3", 0.45, "B.Cu")

    # 3. TX
    seg([pt("J1", "3"), pt("U1", "3")], "TX", 0.45, "B.Cu")
    seg([pt("U1", "3"), (X0 + 56.2, Y0 + 18.08), pt("TP3", "1")], "TX", 0.45, "B.Cu")
    seg([pt("TP3", "1"), (X0 + 56.2, Y0 + 39.4), (X0 + 51.88, Y0 + 39.4), pt("J2", "3")], "TX", 0.45, "B.Cu")
    seg([pt("J2", "3"), (X0 + 51.88, Y0 + 45.4), (X0 + 32.6, Y0 + 45.4), pt("D3", "1")], "TX", 0.45, "B.Cu")

    # 4. RX
    seg([pt("J1", "4"), (X0 + 12.0, Y0 + 20.62), (X0 + 12.0, Y0 + 46.8), (X0 + 26.6, Y0 + 46.8), pt("D4", "1")], "RX", 0.45, "B.Cu")
    seg([pt("D4", "1"), (X0 + 26.6, Y0 + 46.8), (X0 + 54.42, Y0 + 46.8), pt("J2", "4")], "RX", 0.45, "B.Cu")
    seg([pt("J2", "4"), (X0 + 54.42, Y0 + 40.8), (X0 + 59.4, Y0 + 40.8), pt("TP4", "1")], "RX", 0.45, "B.Cu")
    seg([pt("TP4", "1"), (X0 + 59.4, Y0 + 13.00), pt("U1", "1")], "RX", 0.45, "B.Cu")

    # 5. DIR & MOD_DE_RE
    seg([pt("J1", "5"), pt("JP2", "1")], "DIR", 0.45, "F.Cu")
    seg([pt("JP2", "2"), (X0 + 17.54, Y0 + 24.5), (X0 + 23.5, Y0 + 24.5), (X0 + 23.5, Y0 + 15.54), pt("U1", "2")], "MOD_DE_RE", 0.45, "F.Cu")
    seg([pt("JP2", "1"), (X0 + 15.0, Y0 + 27.8), (X0 + 38.6, Y0 + 27.8), pt("R5", "1")], "DIR", 0.4, "B.Cu")
    seg([pt("R5", "1"), (X0 + 43.4, Y0 + 29.2), pt("TP5", "1")], "DIR", 0.45, "B.Cu")
    seg([pt("TP5", "1"), (X0 + 43.4, Y0 + 48.2), (X0 + 56.96, Y0 + 48.2), pt("J2", "5")], "DIR", 0.45, "F.Cu")

    # 6. LEDs (R1..R4 pin 2 -> D1..D4 pin 2 (A))
    seg([pt("R1", "2"), (X0 + 13.36, Y0 + 43.5), pt("D1", "2")], "Net-(D1-A)", 0.45, "F.Cu")
    seg([pt("R2", "2"), pt("D2", "2")], "Net-(D2-A)", 0.45, "B.Cu")
    seg([pt("R4", "2"), pt("D4", "2")], "Net-(D4-A)", 0.45, "B.Cu")
    seg([pt("R3", "2"), pt("D3", "2")], "Net-(D3-A)", 0.45, "B.Cu")

    # 7. GND
    seg([pt("C2", "2"), (X0 + 25.5, Y0 + 6.2), (X0 + 17.0, Y0 + 6.2), pt("C1", "2")], "GND", 0.55, "B.Cu")
    seg([(X0 + 17.0, Y0 + 6.2), (X0 + 1.2, Y0 + 6.2), (X0 + 1.2, Y0 + 43.5), pt("D1", "1")], "GND", 0.55, "B.Cu")
    seg([pt("J1", "6"), (X0 + 7.5, Y0 + 35.2), (X0 + 9.5, Y0 + 35.2)], "GND", 0.5, "B.Cu")
    seg([pt("D1", "1"), (X0 + 8.0, Y0 + 35.2), (X0 + 9.5, Y0 + 35.2)], "GND", 0.5, "B.Cu")
    via(9.5, 35.2, "GND")
    seg([(X0 + 9.5, Y0 + 35.2), (X0 + 38.6, Y0 + 35.2), pt("R5", "2")], "GND", 0.5, "F.Cu")
    seg([pt("D2", "1"), (X0 + 18.6, Y0 + 44.6), (X0 + 18.6, Y0 + 35.2)], "GND", 0.5, "F.Cu")
    seg([pt("R5", "2"), (X0 + 38.6, Y0 + 41.2), (X0 + 42.0, Y0 + 41.2), (X0 + 42.0, Y0 + 44.2), (X0 + 49.34, Y0 + 44.2), pt("J2", "2")], "GND", 0.5, "B.Cu")
    seg([pt("J2", "2"), (X0 + 49.34, Y0 + 38.0), (X0 + 53.0, Y0 + 38.0), pt("TP6", "1")], "GND", 0.5, "B.Cu")
    seg([pt("TP6", "1"), (X0 + 53.0, Y0 + 20.62), pt("U1", "4")], "GND", 0.55, "B.Cu")

    # Silkscreen Labels & Logos
    silk_items = []

    def silk(txt, dx, dy, size=1.0, rot=0, layer="F.SilkS", bold=True, just=""):
        b = " (bold yes)" if bold else ""
        j = f" (justify {just})" if just else ""
        silk_items.append(
            f'\t(gr_text "{txt}" (at {fmt(X0 + dx)} {fmt(Y0 + dy)} {rot}) (layer "{layer}") '
            f'(uuid "{det_uuid()}") (effects (font (size {fmt(size)} {fmt(size)}) (thickness 0.18){b}){j}))'
        )

    # Header Text (Top Left/Center)
    silk("THARIT-IoT", 18.0, 2.5, size=1.25)
    silk("EXPANSION SERIES", 18.0, 4.3, size=0.75, bold=False)

    # Logo 2 (IT Engineering CTC Banner) at Top Right (x=48.5, y=4.6, width=24mm)
    if LOGO2_PATH.exists():
        silk_items.extend(image_to_silk_rects(LOGO2_PATH, X0 + 48.5, Y0 + 4.8, 24.0, mode="banner", layer="F.SilkS", px_res=120))

    # Pin labels for J1
    for idx, lbl in enumerate(["5V", "3V3", "TX", "RX", "DIR", "GND"]):
        silk(lbl, 10.8, 13.0 + idx * 2.54, size=0.72)
    silk("J1", 7.5, 10.0, size=0.9)

    # U1 dashed outline + Product Info + Logo 1 (Circular THARIT Badge)
    silk_items.append(
        f'\t(gr_rect (start {fmt(X0+26.8)} {fmt(Y0+11.0)}) (end {fmt(X0+66.0)} {fmt(Y0+27.2)}) '
        f'(stroke (width 0.15) (type dash)) (fill no) (layer "F.SilkS") (uuid "{det_uuid()}"))'
    )
    for idx, lbl in enumerate(["RO", "DE", "DI", "G", "VIO", "5V"]):
        silk(lbl, 31.3, 13.0 + idx * 2.54, size=0.65)
    silk("ISOLATED RS485", 43.0, 14.5, size=1.05)
    silk("THARIT-EXP-RS485-01", 43.0, 17.0, size=0.75)
    silk("REV 1.0", 43.0, 19.3, size=0.78)
    silk("U1: ISORS485 V1", 43.0, 22.0, size=0.70, bold=False)

    if LOGO1_PATH.exists():
        silk_items.extend(image_to_silk_rects(LOGO1_PATH, X0 + 58.6, Y0 + 19.1, 13.0, mode="luma", layer="F.SilkS", px_res=105))

    silk("JP2", 17.0, 20.3, size=0.8)
    silk("C1", 11.2, 9.0, size=0.75)
    silk("C2", 24.5, 8.8, size=0.75)
    silk("R1", 9.5, 36.6, size=0.72)
    silk("R2", 18.6, 33.8, size=0.72, rot=90)
    silk("R4", 24.6, 33.8, size=0.72, rot=90)
    silk("R3", 30.6, 33.8, size=0.72, rot=90)
    silk("R5", 36.6, 33.8, size=0.72, rot=90)
    silk("5V", 8.8, 46.2, size=0.72)
    silk("VIO", 20.6, 46.8, size=0.72)
    silk("RX", 26.6, 46.8, size=0.72)
    silk("TX", 32.6, 46.8, size=0.72)
    for lbl, tx in [("DIR", 43.4), ("5V", 46.6), ("3V3", 49.8), ("GND", 53.0), ("TX", 56.2), ("RX", 59.4)]:
        silk(lbl, tx, 32.8, size=0.65)
    silk("J2 AUX", 53.1, 46.2, size=0.85)

    # Footer Text (Bottom)
    silk("IT ENGINEERING - GROUP 01  |  CHIANG MAI TECHNICAL COLLEGE  |  2026", 35.0, 48.6, size=0.68, bold=False)

    # Board outline
    outline = (
        f'\t(gr_rect (start {fmt(X0)} {fmt(Y0)}) (end {fmt(X0 + BW)} {fmt(Y0 + BH)}) '
        f'(stroke (width 0.15) (type solid)) (fill no) (layer "Edge.Cuts") (uuid "{det_uuid()}"))'
    )

    nets_txt = "\n".join(f'\t(net {i} "{name}")' for i, name in enumerate(NET_LIST))

    pcb_lines = [
        "(kicad_pcb",
        "\t(version 20241229)",
        '\t(generator "pcbnew")',
        '\t(generator_version "10.0")',
        "\t(general",
        "\t\t(thickness 1.6)",
        "\t\t(legacy_teardrops no)",
        "\t)",
        '\t(paper "A4")',
        "\t(layers",
        '\t\t(0 "F.Cu" signal)',
        '\t\t(2 "B.Cu" signal)',
        '\t\t(9 "F.Adhes" user "F.Adhesive")',
        '\t\t(11 "B.Adhes" user "B.Adhesive")',
        '\t\t(13 "F.Paste" user)',
        '\t\t(15 "B.Paste" user)',
        '\t\t(5 "F.SilkS" user "F.Silkscreen")',
        '\t\t(7 "B.SilkS" user "B.Silkscreen")',
        '\t\t(1 "F.Mask" user)',
        '\t\t(3 "B.Mask" user)',
        '\t\t(17 "Dwgs.User" user "User.Drawings")',
        '\t\t(19 "Cmts.User" user "User.Comments")',
        '\t\t(21 "Eco1.User" user "User.Eco1")',
        '\t\t(23 "Eco2.User" user "User.Eco2")',
        '\t\t(25 "Edge.Cuts" user)',
        '\t\t(27 "Margin" user)',
        '\t\t(31 "F.CrtYd" user "F.Courtyard")',
        '\t\t(29 "B.CrtYd" user "B.Courtyard")',
        '\t\t(33 "F.Fab" user)',
        '\t\t(35 "B.Fab" user)',
        "\t)",
        "\t(setup",
        "\t\t(pad_to_mask_clearance 0)",
        "\t\t(allow_soldermask_bridges_in_footprints no)",
        "\t\t(pcbplotparams",
        '\t\t\t(layerselection 0x00000000_00000001_55555555_5755f5ff)',
        "\t\t)",
        "\t)",
        nets_txt,
        *fps,
        outline,
        *silk_items,
        *tracks,
        ")",
    ]
    return "\n".join(pcb_lines) + "\n"


def build_kicad_pro() -> str:
    pro = {
        "board": {
            "design_settings": {
                "defaults": {"board_outline_line_width": 0.15, "copper_line_width": 0.5},
                "rules": {
                    "min_clearance": 0.25,
                    "min_track_width": 0.3,
                    "min_via_annular_width": 0.2,
                    "min_via_diameter": 0.6,
                },
            }
        },
        "meta": {"filename": f"{PROJ_NAME}.kicad_pro", "version": 1},
        "pcbnew": {"last_paths": {}},
        "sheets": [[ROOT_SCH_UUID, "Root"]],
    }
    return json.dumps(pro, indent=2) + "\n"


def main():
    PROJ_DIR.mkdir(parents=True, exist_ok=True)
    OUT_PRO.write_text(build_kicad_pro(), encoding="utf-8")
    OUT_SCH.write_text(build_schematic(), encoding="utf-8")
    OUT_PCB.write_text(build_pcb(), encoding="utf-8")
    print(f"Created KiCad 10 project at: {PROJ_DIR}")

    # 1. Run Schematic ERC
    r_erc = subprocess.run(
        [str(KICAD_CLI), "sch", "erc", str(OUT_SCH), "--output", str(OUT_ERC)],
        capture_output=True, text=True, encoding="utf-8",
    )
    print("SCH ERC exit:", r_erc.returncode)
    if OUT_ERC.exists():
        print(OUT_ERC.read_text(encoding="utf-8"))

    # 2. Run PCB DRC + Schematic Parity
    r_drc = subprocess.run(
        [
            str(KICAD_CLI), "pcb", "drc",
            "--schematic-parity", "--severity-error",
            str(OUT_PCB), "--output", str(OUT_DRC),
        ],
        capture_output=True, text=True, encoding="utf-8",
    )
    print("PCB DRC exit:", r_drc.returncode)
    if OUT_DRC.exists():
        print(OUT_DRC.read_text(encoding="utf-8"))

    # 3. Export Schematic PDF
    subprocess.run(
        [str(KICAD_CLI), "sch", "export", "pdf", str(OUT_SCH), "--output", str(OUT_SCH_PDF)],
        capture_output=True,
    )
    # 4. Export PCB SVG (F.Cu + B.Cu + Edge.Cuts + F.SilkS)
    subprocess.run(
        [
            str(KICAD_CLI), "pcb", "export", "svg",
            "--layers", "F.Cu,B.Cu,Edge.Cuts,F.SilkS",
            "--page-size-mode", "2",
            str(OUT_PCB), "--output", str(OUT_PCB_SVG),
        ],
        capture_output=True,
    )
    import sys
    if "--render" in sys.argv:
        # 5. Render 3D KiCad Board Views
        subprocess.run(
            [
                str(KICAD_CLI), "pcb", "render",
                "--width", "1600", "--height", "1000", "--quality", "high",
                "--perspective", "--floor", "--use-board-stackup-colors",
                "--background", "opaque", "--rotate", "-42,0,28", "--zoom", "1.05",
                "-o", str(OUT_3D_ISO), str(OUT_PCB),
            ],
            capture_output=True,
        )
        subprocess.run(
            [
                str(KICAD_CLI), "pcb", "render",
                "--width", "1600", "--height", "1000", "--quality", "high",
                "--use-board-stackup-colors", "--background", "opaque",
                "--side", "top", "--zoom", "1.0",
                "-o", str(OUT_3D_TOP), str(OUT_PCB),
            ],
            capture_output=True,
        )
        print("3D Renders:", OUT_3D_ISO.exists(), OUT_3D_TOP.exists())


if __name__ == "__main__":
    main()

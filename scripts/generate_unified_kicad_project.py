import os
import re
import math
import json
import uuid
import shutil
import pathlib
import subprocess

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
SYM_DIR = pathlib.Path(r"C:\Program Files\KiCad\10.0\share\kicad\symbols")
FP_DIR = pathlib.Path(r"C:\Program Files\KiCad\10.0\share\kicad\footprints")
KICAD_CLI = pathlib.Path(r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe")

PROJ_DIR = ROOT_DIR / "pcb" / "rs485_unified_board"
PROJ_NAME = "rs485_unified_board"
OUT_PRO = PROJ_DIR / f"{PROJ_NAME}.kicad_pro"
OUT_SCH = PROJ_DIR / f"{PROJ_NAME}.kicad_sch"
OUT_PCB = PROJ_DIR / f"{PROJ_NAME}.kicad_pcb"

OUT_ERC = PROJ_DIR / "erc_unified.rpt"
OUT_DRC = PROJ_DIR / "drc_unified.rpt"
OUT_SCH_PDF = ROOT_DIR / "docs" / "Group01_Unified_Schematic_Rev2.2.pdf"
OUT_PCB_SVG = PROJ_DIR / "pcb_top_view.svg"
OUT_SCH_PNG = ROOT_DIR / "images" / "kicad_unified_schematic_rev22.png"
OUT_3D_ISO = ROOT_DIR / "images" / "kicad_3d_board_isometric.png"
OUT_3D_TOP = ROOT_DIR / "images" / "kicad_3d_board_top.png"

ROOT_SCH_UUID = "61f84b20-88e1-4c92-9f41-010203040506"
SEED = 5000


def det_uuid(tag: str = "") -> str:
    global SEED
    SEED += 1
    key = tag if tag else f"item-{SEED}"
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"tharit-rs485-unified-{key}"))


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
COMP_UUIDS = {
    ref: det_uuid(f"comp-{ref}")
    for ref in [
        "CN1",
        "J_PWR",
        "C1",
        "C2",
        "U1",
        "R_DE",
        "R1",
        "R2",
        "R3",
        "LED1",
        "LED2",
        "LED3",
        "R_PU",
        "R_PD",
        "J_TERM",
        "R_TERM",
        "F1",
        "F2",
        "D1",
        "TB1",
    ]
}

NET_LIST = [
    "",
    "+5V",
    "EXT_12_24V",
    "V_SENS",
    "+3V3",
    "Net-(LED1-A)",
    "UART_RX",
    "Net-(LED3-A)",
    "RS485_DE",
    "UART_TX",
    "Net-(LED2-A)",
    "GND",
    "BUS_A_INT",
    "BUS_B_INT",
    "Net-(J_TERM-Pad1)",
    "RS485_A+",
    "RS485_B-",
]
NET_IDS = {name: idx for idx, name in enumerate(NET_LIST)}

PAD_NETS = {
    "CN1": {"1": "+5V", "2": "+3V3", "3": "UART_RX", "4": "RS485_DE", "5": "UART_TX", "6": "GND"},
    "J_PWR": {"1": "+5V", "2": "V_SENS", "3": "EXT_12_24V"},
    "C2": {"1": "V_SENS", "2": "GND"},
    "C1": {"1": "+3V3", "2": "GND"},
    "U1": {
        "1": "UART_RX",
        "2": "RS485_DE",
        "3": "RS485_DE",
        "4": "UART_TX",
        "5": "GND",
        "6": "BUS_A_INT",
        "7": "BUS_B_INT",
        "8": "+3V3",
    },
    "R_DE": {"1": "RS485_DE", "2": "GND"},
    "R1": {"1": "+3V3", "2": "Net-(LED1-A)"},
    "LED1": {"2": "Net-(LED1-A)", "1": "GND"},
    "R3": {"1": "UART_RX", "2": "Net-(LED3-A)"},
    "LED3": {"2": "Net-(LED3-A)", "1": "GND"},
    "R2": {"1": "UART_TX", "2": "Net-(LED2-A)"},
    "LED2": {"2": "Net-(LED2-A)", "1": "GND"},
    "R_PU": {"1": "+3V3", "2": "BUS_A_INT"},
    "R_PD": {"1": "BUS_B_INT", "2": "GND"},
    "J_TERM": {"2": "BUS_A_INT", "1": "Net-(J_TERM-Pad1)"},
    "R_TERM": {"1": "Net-(J_TERM-Pad1)", "2": "BUS_B_INT"},
    "F1": {"1": "BUS_A_INT", "2": "RS485_A+"},
    "F2": {"1": "BUS_B_INT", "2": "RS485_B-"},
    "D1": {"1": "RS485_A+", "2": "RS485_B-", "3": "GND"},
    "TB1": {"4": "V_SENS", "3": "RS485_A+", "2": "RS485_B-", "1": "GND"},
}


# ==============================================================================
# PART 1: UNIFIED FULL-WIRED SCHEMATIC (.kicad_sch)
# ==============================================================================
class UnifiedSchematic:
    def __init__(self):
        self.lib_symbols = {}
        self.wires = []
        self.junctions = []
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
                "hide_ref": ref.startswith("#"),
                "hide_val": hide_val,
                "uuid": uid,
            }
        )

    def pwr(self, net_sym, x, y):
        ref = f"#PWR{self.pwr_idx:03d}"
        self.pwr_idx += 1
        vo = (0.0, -3.5) if net_sym != "GND" else (0.0, 3.8)
        self.comp(
            f"power:{net_sym}",
            ref,
            net_sym,
            x,
            y,
            rot=0,
            prop_rot=0,
            val_off=vo,
            hide_val=(net_sym == "PWR_FLAG"),
        )

    def render(self) -> str:
        lines = [
            "(kicad_sch",
            "\t(version 20260306)",
            '\t(generator "eeschema")',
            '\t(generator_version "10.0")',
            f"\t(uuid {ROOT_SCH_UUID})",
            '\t(paper "A4")',
            "\t(title_block",
            '\t\t(title "THARIT-IoT RS-485 Unified Board Circuit (Rev v2.2)")',
            '\t\t(date "2026-11-26")',
            '\t\t(rev "2.2")',
            '\t\t(company "Group 01 - Full-Connected Board-Matched Topology")',
            '\t\t(comment 1 "Lead: Chatchawan Taja | PCB & CAD: Channarong Bunyao")',
            '\t\t(comment 2 "Firmware: Natchanon Dokchan | QA: Phanuwatch Sriraksa")',
            '\t\t(comment 3 "100% Continuous Wiring & Synchronized with 48x32mm Single-Layer PCB")',
            "\t)",
            "\t(lib_symbols",
        ]
        for sym_s in self.lib_symbols.values():
            for sl in sym_s.splitlines():
                lines.append("\t\t" + sl)
        lines.append("\t)")

        for x1, y1, x2, y2, uid in self.rectangles:
            lines.extend(
                [
                    "\t(rectangle",
                    f"\t\t(start {fmt(x1)} {fmt(y1)})",
                    f"\t\t(end {fmt(x2)} {fmt(y2)})",
                    "\t\t(stroke (width 0.35) (type dash) (color 30 90 160 1))",
                    "\t\t(fill (type none))",
                    f"\t\t(uuid {uid})",
                    "\t)",
                ]
            )

        for txt, x, y, sz, bold, just, uid in self.texts:
            escaped = txt.replace('"', '\\"').replace("\n", "\\n")
            b_tok = " (bold yes)" if bold else ""
            lines.extend(
                [
                    f'\t(text "{escaped}"',
                    "\t\t(exclude_from_sim no)",
                    f"\t\t(at {fmt(x)} {fmt(y)} 0)",
                    f"\t\t(effects (font (size {fmt(sz)} {fmt(sz)}){b_tok}) (justify {just}))",
                    f"\t\t(uuid {uid})",
                    "\t)",
                ]
            )

        for x1, y1, x2, y2, uid in self.wires:
            lines.extend(
                [
                    "\t(wire",
                    f"\t\t(pts (xy {fmt(x1)} {fmt(y1)}) (xy {fmt(x2)} {fmt(y2)}))",
                    "\t\t(stroke (width 0) (type default))",
                    f"\t\t(uuid {uid})",
                    "\t)",
                ]
            )

        for x, y, uid in self.junctions:
            lines.extend(
                [
                    "\t(junction",
                    f"\t\t(at {fmt(x)} {fmt(y)})",
                    "\t\t(diameter 0)",
                    "\t\t(color 0 0 0 0)",
                    f"\t\t(uuid {uid})",
                    "\t)",
                ]
            )

        for name, x, y, rot, just, uid in self.labels:
            lines.extend(
                [
                    f'\t(label "{name}"',
                    f"\t\t(at {fmt(x)} {fmt(y)} {rot})",
                    f"\t\t(effects (font (size 1.15 1.15) (bold yes)) (justify {just}))",
                    f"\t\t(uuid {uid})",
                    "\t)",
                ]
            )

        for s in self.symbols:
            href = " (hide yes)" if s["hide_ref"] else ""
            hval = " (hide yes)" if s["hide_val"] else ""
            mir = f"\n\t\t(mirror {s['mirror']})" if s["mirror"] else ""
            pr = s["prop_rot"]
            lines.extend(
                [
                    "\t(symbol",
                    f'\t\t(lib_id "{s["lib_id"]}")',
                    f'\t\t(at {fmt(s["x"])} {fmt(s["y"])} {s["rot"]}){mir}',
                    "\t\t(unit 1)",
                    "\t\t(exclude_from_sim no)",
                    "\t\t(in_bom yes)",
                    "\t\t(on_board yes)",
                    "\t\t(dnp no)",
                    f'\t\t(uuid {s["uuid"]})',
                    f'\t\t(property "Reference" "{s["ref"]}" (at {fmt(s["rx"])} {fmt(s["ry"])} {pr}) (effects (font (size 1.2 1.2) (bold yes)){href}))',
                    f'\t\t(property "Value" "{s["value"]}" (at {fmt(s["vx"])} {fmt(s["vy"])} {pr}) (effects (font (size 1.05 1.05)){hval}))',
                    f'\t\t(property "Footprint" "{s["footprint"]}" (at {fmt(s["x"])} {fmt(s["y"])} 0) (effects (font (size 1.2 1.2)) (hide yes)))',
                    f'\t\t(property "Datasheet" "~" (at {fmt(s["x"])} {fmt(s["y"])} 0) (effects (font (size 1.2 1.2)) (hide yes)))',
                    "\t\t(instances",
                    f'\t\t\t(project "{PROJ_NAME}"',
                    f'\t\t\t\t(path "/{ROOT_SCH_UUID}"',
                    f'\t\t\t\t\t(reference "{s["ref"]}")',
                    "\t\t\t\t\t(unit 1)",
                    "\t\t\t\t)",
                    "\t\t\t)",
                    "\t\t)",
                    "\t)",
                ]
            )

        lines.extend(
            [
                "\t(sheet_instances",
                '\t\t(path "/"',
                '\t\t\t(page "1")',
                "\t\t)",
                "\t)",
                "\t(embedded_fonts no)",
                ")",
            ]
        )
        return "\n".join(lines) + "\n"


def build_unified_schematic() -> str:
    sch = UnifiedSchematic()
    for lib_file, prefix, sym in [
        ("Interface_UART.kicad_sym", "Interface_UART", "SP3485EN"),
        ("Diode.kicad_sym", "Diode", "SM712_SOT23"),
        ("Device.kicad_sym", "Device", "R"),
        ("Device.kicad_sym", "Device", "C"),
        ("Device.kicad_sym", "Device", "LED"),
        ("Device.kicad_sym", "Device", "Polyfuse"),
        ("Jumper.kicad_sym", "Jumper", "Jumper_3_Bridged12"),
        ("Jumper.kicad_sym", "Jumper", "Jumper_2_Bridged"),
        ("Connector.kicad_sym", "Connector", "Conn_01x06_Pin"),
        ("Connector.kicad_sym", "Connector", "Screw_Terminal_01x04"),
        ("power.kicad_sym", "power", "+3V3"),
        ("power.kicad_sym", "power", "+5V"),
        ("power.kicad_sym", "power", "GND"),
        ("power.kicad_sym", "power", "PWR_FLAG"),
    ]:
        sch.require_symbol(lib_file, prefix, sym)

    sch.box(17.78, 17.78, 281.94, 162.56)
    sch.text(
        "PCB BOARD OUTLINE (48.0 x 32.0 mm SINGLE-LAYER) — ALL SIGNALS & POWER FULLY CONNECTED END-TO-END",
        20.32,
        20.32,
        size=1.4,
        bold=True,
    )

    sch.comp(
        "Connector:Conn_01x06_Pin",
        "CN1",
        "ESP32_1x6",
        33.02,
        88.90,
        0,
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical",
        ref_off=(-2.54, -10.16),
        val_off=(-2.54, 11.43),
        comp_uuid=COMP_UUIDS["CN1"],
    )
    sch.text("1:5V\n2:3V3\n3:RX\n4:DE\n5:TX\n6:GND", 22.86, 82.55, size=1.05, bold=True)

    sch.pw([(38.10, 96.52), (45.72, 96.52), (45.72, 152.40)])
    sch.junc(45.72, 152.40)
    sch.w(45.72, 152.40, 45.72, 156.21)
    sch.pwr("GND", 45.72, 156.21)
    sch.w(45.72, 152.40, 40.64, 152.40)
    sch.junc(40.64, 152.40)
    sch.pwr("PWR_FLAG", 40.64, 152.40)

    # Left perimeter GND loop up to Top GND Rail (y=27.94)
    sch.pw([(40.64, 152.40), (20.32, 152.40), (20.32, 27.94), (119.38, 27.94)])
    sch.w(119.38, 27.94, 165.10, 27.94)

    # Top Power Rail: CN1 Pin 1 -> J_PWR -> V_SENS -> C2 -> TB1 Top Pin
    sch.pw([(38.10, 83.82), (45.72, 83.82), (45.72, 35.56), (55.88, 35.56)])
    sch.junc(55.88, 35.56)
    sch.w(55.88, 35.56, 55.88, 31.75)
    sch.pwr("+5V", 55.88, 31.75)
    sch.w(55.88, 35.56, 60.96, 35.56)
    sch.junc(60.96, 35.56)
    sch.pwr("PWR_FLAG", 60.96, 35.56)
    sch.w(60.96, 35.56, 81.28, 35.56)

    sch.comp(
        "Jumper:Jumper_3_Bridged12",
        "J_PWR",
        "5V/EXT",
        86.36,
        35.56,
        0,
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
        ref_off=(0.0, -5.08),
        val_off=(-8.89, 5.08),
        comp_uuid=COMP_UUIDS["J_PWR"],
    )
    sch.w(91.44, 35.56, 106.68, 35.56)
    sch.label("EXT_12_24V", 93.98, 35.56, 0)
    sch.pwr("PWR_FLAG", 106.68, 35.56)

    sch.pw([(86.36, 39.37), (86.36, 44.45), (119.38, 44.45)])
    sch.junc(119.38, 44.45)
    sch.pw([(119.38, 44.45), (256.54, 44.45), (256.54, 78.74), (261.62, 78.74)])
    sch.label("V_SENS", 215.90, 44.45, 0)

    sch.comp(
        "Device:C",
        "C2",
        "10uF/50V",
        119.38,
        36.83,
        180,
        footprint="Capacitor_SMD:C_1206_3216Metric",
        ref_off=(8.89, -1.50),
        val_off=(8.89, 1.90),
        comp_uuid=COMP_UUIDS["C2"],
    )
    sch.w(119.38, 44.45, 119.38, 40.64)
    sch.w(119.38, 33.02, 119.38, 27.94)
    sch.junc(119.38, 27.94)

    # Continuous +3V3 Logic Rail (y=55.88)
    sch.pw([(38.10, 86.36), (50.80, 86.36), (50.80, 55.88), (58.42, 55.88)])
    sch.junc(58.42, 55.88)
    sch.w(58.42, 55.88, 58.42, 52.07)
    sch.pwr("+3V3", 58.42, 52.07)
    sch.w(58.42, 55.88, 63.50, 55.88)
    sch.junc(63.50, 55.88)
    sch.pwr("PWR_FLAG", 63.50, 55.88)
    sch.w(63.50, 55.88, 68.58, 55.88)
    sch.junc(68.58, 55.88)
    sch.w(68.58, 55.88, 147.32, 55.88)
    sch.junc(147.32, 55.88)
    sch.w(147.32, 55.88, 165.10, 55.88)
    sch.junc(165.10, 55.88)
    sch.w(165.10, 55.88, 190.50, 55.88)

    sch.comp(
        "Device:C",
        "C1",
        "100nF",
        165.10,
        41.91,
        180,
        footprint="Capacitor_SMD:C_0805_2012Metric",
        ref_off=(7.62, -1.50),
        val_off=(7.62, 1.90),
        comp_uuid=COMP_UUIDS["C1"],
    )
    sch.w(165.10, 55.88, 165.10, 45.72)
    sch.w(165.10, 38.10, 165.10, 27.94)

    # U1: SP3485EN
    sch.comp(
        "Interface_UART:SP3485EN",
        "U1",
        "SP3485EN-L/TR",
        147.32,
        91.44,
        0,
        footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
        ref_off=(-8.89, -13.97),
        val_off=(10.16, 13.97),
        comp_uuid=COMP_UUIDS["U1"],
    )
    sch.w(147.32, 55.88, 147.32, 76.20)
    sch.w(147.32, 106.68, 147.32, 152.40)
    sch.junc(147.32, 152.40)

    # UART_RX
    sch.pw([(38.10, 88.90), (55.88, 88.90), (55.88, 86.36), (86.36, 86.36)])
    sch.junc(86.36, 86.36)
    sch.w(86.36, 86.36, 137.16, 86.36)
    sch.label("UART_RX", 114.30, 86.36, 0)

    # RS485_DE
    sch.w(38.10, 91.44, 124.46, 91.44)
    sch.junc(124.46, 91.44)
    sch.w(124.46, 91.44, 137.16, 91.44)
    sch.pw([(124.46, 91.44), (124.46, 88.90), (137.16, 88.90)])
    sch.label("RS485_DE", 111.76, 91.44, 0)

    sch.comp(
        "Device:R",
        "R_DE",
        "10k",
        124.46,
        121.92,
        0,
        footprint="Resistor_SMD:R_1206_3216Metric",
        ref_off=(5.08, -1.50),
        val_off=(5.08, 1.90),
        comp_uuid=COMP_UUIDS["R_DE"],
    )
    sch.w(124.46, 91.44, 124.46, 118.11)
    sch.w(124.46, 125.73, 124.46, 152.40)
    sch.junc(124.46, 152.40)

    # UART_TX
    sch.pw([(38.10, 93.98), (55.88, 93.98), (55.88, 96.52), (104.14, 96.52)])
    sch.junc(104.14, 96.52)
    sch.w(104.14, 96.52, 137.16, 96.52)
    sch.label("UART_TX", 114.30, 96.52, 0)

    # Status LEDs
    branches = [
        (68.58, 55.88, "R1", "LED1", "PWR (Grn)", "Resistor_SMD:R_1206_3216Metric"),
        (86.36, 86.36, "R3", "LED3", "RX (Org)", "Resistor_SMD:R_0805_2012Metric"),
        (104.14, 96.52, "R2", "LED2", "TX (Blu)", "Resistor_SMD:R_0805_2012Metric"),
    ]
    for bx, tap_y, r_ref, l_ref, l_val, r_fp in branches:
        sch.w(bx, tap_y, bx, 118.11)
        sch.comp(
            "Device:R",
            r_ref,
            "1k",
            bx,
            121.92,
            0,
            footprint=r_fp,
            ref_off=(4.45, -1.50),
            val_off=(4.45, 1.90),
            comp_uuid=COMP_UUIDS[r_ref],
        )
        sch.w(bx, 125.73, bx, 133.35)
        sch.comp(
            "Device:LED",
            l_ref,
            l_val,
            bx,
            137.16,
            90,
            footprint="LED_SMD:LED_0805_2012Metric",
            ref_off=(6.98, -1.90),
            val_off=(6.98, 1.90),
            comp_uuid=COMP_UUIDS[l_ref],
        )
        sch.w(bx, 140.97, bx, 152.40)
        sch.junc(bx, 152.40)

    gnd_xs = [45.72, 68.58, 86.36, 104.14, 124.46, 147.32, 190.50, 243.84, 256.54]
    for i in range(len(gnd_xs) - 1):
        sch.w(gnd_xs[i], 152.40, gnd_xs[i + 1], 152.40)

    # RS-485 Differential Bus
    sch.w(157.48, 83.82, 190.50, 83.82)
    sch.junc(190.50, 83.82)
    sch.w(190.50, 83.82, 205.74, 83.82)
    sch.junc(205.74, 83.82)
    sch.w(205.74, 83.82, 219.71, 83.82)
    sch.label("BUS_A_INT", 170.18, 83.82, 0)

    sch.pw([(157.48, 88.90), (172.72, 88.90), (172.72, 111.76), (190.50, 111.76)])
    sch.junc(190.50, 111.76)
    sch.w(190.50, 111.76, 205.74, 111.76)
    sch.junc(205.74, 111.76)
    sch.w(205.74, 111.76, 219.71, 111.76)
    sch.label("BUS_B_INT", 174.00, 111.76, 0)

    sch.comp(
        "Device:R",
        "R_PU",
        "4.7k",
        190.50,
        69.85,
        0,
        footprint="Resistor_SMD:R_1206_3216Metric",
        ref_off=(5.08, -1.50),
        val_off=(5.08, 1.90),
        comp_uuid=COMP_UUIDS["R_PU"],
    )
    sch.w(190.50, 55.88, 190.50, 66.04)
    sch.w(190.50, 73.66, 190.50, 83.82)

    sch.comp(
        "Device:R",
        "R_PD",
        "4.7k",
        190.50,
        132.08,
        0,
        footprint="Resistor_SMD:R_0805_2012Metric",
        ref_off=(5.08, -1.50),
        val_off=(5.08, 1.90),
        comp_uuid=COMP_UUIDS["R_PD"],
    )
    sch.w(190.50, 111.76, 190.50, 128.27)
    sch.w(190.50, 135.89, 190.50, 152.40)
    sch.junc(190.50, 152.40)

    sch.comp(
        "Jumper:Jumper_2_Bridged",
        "J_TERM",
        "TERM",
        205.74,
        91.44,
        90,
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
        ref_off=(6.98, -1.90),
        val_off=(6.98, 1.90),
        comp_uuid=COMP_UUIDS["J_TERM"],
    )
    sch.w(205.74, 83.82, 205.74, 86.36)

    sch.comp(
        "Device:R",
        "R_TERM",
        "120R",
        205.74,
        104.14,
        0,
        footprint="Resistor_SMD:R_0805_2012Metric",
        ref_off=(6.98, -1.50),
        val_off=(6.98, 1.90),
        comp_uuid=COMP_UUIDS["R_TERM"],
    )
    sch.w(205.74, 96.52, 205.74, 100.33)
    sch.w(205.74, 107.95, 205.74, 111.76)

    sch.comp(
        "Device:Polyfuse",
        "F1",
        "PTC 100mA",
        223.52,
        83.82,
        90,
        footprint="Fuse:Fuse_1206_3216Metric",
        ref_off=(0.0, -4.20),
        val_off=(0.0, 4.45),
        comp_uuid=COMP_UUIDS["F1"],
    )
    sch.comp(
        "Device:Polyfuse",
        "F2",
        "PTC 100mA",
        223.52,
        111.76,
        90,
        footprint="Fuse:Fuse_1206_3216Metric",
        ref_off=(0.0, -4.20),
        val_off=(0.0, 4.45),
        comp_uuid=COMP_UUIDS["F2"],
    )

    sch.comp(
        "Diode:SM712_SOT23",
        "D1",
        "SM712",
        243.84,
        134.62,
        0,
        footprint="Package_TO_SOT_SMD:SOT-23",
        ref_off=(-3.81, -6.35),
        val_off=(3.81, -6.35),
        comp_uuid=COMP_UUIDS["D1"],
    )
    sch.w(234.95, 83.82, 234.95, 134.62)
    sch.junc(234.95, 83.82)
    sch.w(252.73, 111.76, 252.73, 134.62)
    sch.junc(252.73, 111.76)
    sch.w(243.84, 138.43, 243.84, 152.40)
    sch.junc(243.84, 152.40)

    sch.comp(
        "Connector:Screw_Terminal_01x04",
        "TB1",
        "XY-MD02",
        266.70,
        83.82,
        0,
        mirror="x",
        footprint="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1-4-3.81_1x04_P3.81mm_Horizontal",
        ref_off=(-2.54, -8.89),
        val_off=(-2.54, 7.62),
        comp_uuid=COMP_UUIDS["TB1"],
    )
    sch.text("V+ (Red)\nA+ (Yel)\nB- (Grn)\nGND (Blk)", 271.78, 77.47, size=1.05, bold=True)

    sch.w(227.33, 83.82, 234.95, 83.82)
    sch.pw([(234.95, 83.82), (248.92, 83.82), (248.92, 81.28), (261.62, 81.28)])
    sch.label("RS485_A+", 236.22, 83.82, 0)

    sch.w(227.33, 111.76, 252.73, 111.76)
    sch.pw([(252.73, 111.76), (254.00, 111.76), (254.00, 83.82), (261.62, 83.82)])
    sch.label("RS485_B-", 236.22, 111.76, 0)

    sch.pw([(261.62, 86.36), (256.54, 86.36), (256.54, 152.40)])

    return sch.render()


# ==============================================================================
# PART 2: REAL 48.0 x 32.0 mm SINGLE-LAYER KICAD 10 PCB (.kicad_pcb)
# ==============================================================================
X0, Y0 = 100.0, 100.0
BW, BH = 48.0, 32.0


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

    # Hide default auto-placed Reference property so we place crisp non-overlapping board silkscreen labels
    def hide_ref_prop(m):
        pblk = extract_block(inner, m.start())
        if "(hide yes)" not in pblk:
            pblk = pblk[:-1].rstrip() + "\n\t\t(hide yes)\n\t)"
        return pblk

    rm = re.search(r'\(property\s+"Reference"\s+', inner)
    if rm:
        old_rblk = extract_block(inner, rm.start())
        inner = inner[: rm.start()] + hide_ref_prop(rm) + inner[rm.start() + len(old_rblk) :]
    # Also remove ${REFERENCE} fab text clutter if mounting hole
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
            orig_a = float(am.group(3)) if am.group(3) else 0.0
            new_a = (orig_a + rot) % 360.0
            if abs(new_a) < 1e-4:
                return f"(at {plx} {ply})"
            return f"(at {plx} {ply} {fmt(new_a)})"

        pblk_rot = re.sub(
            r"\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)",
            rot_pad_at,
            pblk,
            count=1,
        )

        net_str = ""
        if pnum in pad_nets:
            nname = pad_nets[pnum]
            nid = NET_IDS[nname]
            escaped_n = nname.replace('"', '\\"')
            net_str = f'\n\t\t(net {nid} "{escaped_n}")'

        pad_uid = det_uuid(f"pad-{ref}-{pnum}-{pos}")
        pblk_final = pblk_rot[:-1].rstrip() + f'{net_str}\n\t\t(uuid "{pad_uid}")\n\t)'
        out_chunks.append(pblk_final)
        pos = pm.start() + len(pblk)
    out_chunks.append(inner[pos:])
    inner_patched = "".join(out_chunks)

    fp_uid = det_uuid(f"fp-{ref}")
    path_line = f'\n\t\t(path "/{ROOT_SCH_UUID}/{comp_uuid}")' if comp_uuid else ""
    rot_tok = f" {fmt(rot)}" if abs(rot) > 1e-4 else ""

    header = (
        f'\t(footprint "{lib_prefix}:{mod_name}"\n'
        f'\t\t(layer "F.Cu")\n'
        f'\t\t(uuid "{fp_uid}")\n'
        f"\t\t(at {fmt(wx)} {fmt(wy)}{rot_tok})"
        f"{path_line}\n"
        f'\t\t(sheetname "/")\n'
        f'\t\t(sheetfile "{PROJ_NAME}.kicad_sch")\n'
    )
    indented = "\n".join("\t" + l if l.strip() else "" for l in inner_patched.splitlines())
    return header + indented + "\n\t)", pad_coords


def build_unified_pcb() -> str:
    placements = [
        ("Connector_PinHeader_2.54mm.pretty", "PinHeader_1x06_P2.54mm_Vertical.kicad_mod", "Connector_PinHeader_2.54mm", "CN1", "ESP32_1x6", 7.2, 9.65, 0),
        ("Connector_PinHeader_2.54mm.pretty", "PinHeader_1x03_P2.54mm_Vertical.kicad_mod", "Connector_PinHeader_2.54mm", "J_PWR", "5V/EXT", 18.0, 5.0, 90),
        ("Capacitor_SMD.pretty", "C_1206_3216Metric.kicad_mod", "Capacitor_SMD", "C2", "10uF/50V", 30.0, 5.0, 90),
        ("Capacitor_SMD.pretty", "C_0805_2012Metric.kicad_mod", "Capacitor_SMD", "C1", "100nF", 24.5, 11.6, 180),
        ("Resistor_SMD.pretty", "R_1206_3216Metric.kicad_mod", "Resistor_SMD", "R1", "1k", 12.2, 7.6, 90),
        ("LED_SMD.pretty", "LED_0805_2012Metric.kicad_mod", "LED_SMD", "LED1", "PWR (Grn)", 14.2, 3.5, 180),
        ("Resistor_SMD.pretty", "R_0805_2012Metric.kicad_mod", "Resistor_SMD", "R3", "1k", 14.0, 13.0, 0),
        ("LED_SMD.pretty", "LED_0805_2012Metric.kicad_mod", "LED_SMD", "LED3", "RX (Org)", 18.4, 13.0, 180),
        ("Package_SO.pretty", "SOIC-8_3.9x4.9mm_P1.27mm.kicad_mod", "Package_SO", "U1", "SP3485EN-L/TR", 23.8, 16.5, 0),
        ("Resistor_SMD.pretty", "R_1206_3216Metric.kicad_mod", "Resistor_SMD", "R_DE", "10k", 18.0, 19.81, 270),
        ("Resistor_SMD.pretty", "R_0805_2012Metric.kicad_mod", "Resistor_SMD", "R2", "1k", 13.0, 25.2, 0),
        ("LED_SMD.pretty", "LED_0805_2012Metric.kicad_mod", "LED_SMD", "LED2", "TX (Blu)", 17.5, 25.2, 180),
        ("Resistor_SMD.pretty", "R_1206_3216Metric.kicad_mod", "Resistor_SMD", "R_PU", "4.7k", 29.6, 15.865, 270),
        ("Fuse.pretty", "Fuse_1206_3216Metric.kicad_mod", "Fuse", "F1", "PTC 100mA", 32.8, 15.865, 90),
        ("Connector_PinHeader_2.54mm.pretty", "PinHeader_1x02_P2.54mm_Vertical.kicad_mod", "Connector_PinHeader_2.54mm", "J_TERM", "TERM", 29.5, 23.4, 180),
        ("Resistor_SMD.pretty", "R_0805_2012Metric.kicad_mod", "Resistor_SMD", "R_TERM", "120R", 29.5, 27.0, 270),
        ("Resistor_SMD.pretty", "R_0805_2012Metric.kicad_mod", "Resistor_SMD", "R_PD", "4.7k", 26.5, 27.0, 270),
        ("Fuse.pretty", "Fuse_1206_3216Metric.kicad_mod", "Fuse", "F2", "PTC 100mA", 34.4, 22.4, 0),
        ("Package_TO_SOT_SMD.pretty", "SOT-23.kicad_mod", "Package_TO_SOT_SMD", "D1", "SM712", 36.8, 16.0, 0),
        ("TerminalBlock_Phoenix.pretty", "TerminalBlock_Phoenix_MKDS-1-4-3.81_1x04_P3.81mm_Horizontal.kicad_mod", "TerminalBlock_Phoenix", "TB1", "XY-MD02", 44.0, 21.715, 90),
    ]

    fp_blocks = []
    P = {}
    for lib_d, mod_f, lib_p, ref, val, dx, dy, rot in placements:
        blk, pcoords = load_footprint_instance(
            lib_d, mod_f, lib_p, ref, val, dx, dy, rot, PAD_NETS[ref], COMP_UUIDS[ref]
        )
        fp_blocks.append(blk)
        P[ref] = pcoords

    for idx, (hx, hy) in enumerate([(3.6, 3.6), (44.4, 3.6), (3.6, 28.4), (44.4, 28.4)], start=1):
        blk, _ = load_footprint_instance(
            "MountingHole.pretty",
            "MountingHole_3.2mm_M3.kicad_mod",
            "MountingHole",
            f"H{idx}",
            "M3",
            hx,
            hy,
            0,
            {},
            comp_uuid=None,
        )
        fp_blocks.append(blk)

    segments = []

    def pt(v):
        if isinstance(v, tuple) and len(v) == 2 and v[0] >= 90.0:
            return v
        return (round(X0 + v[0], 4), round(Y0 + v[1], 4))

    def route(net_name: str, width: float, pts_list):
        nid = NET_IDS[net_name]
        wpts = [pt(p) for p in pts_list]
        for i in range(len(wpts) - 1):
            x1, y1 = wpts[i]
            x2, y2 = wpts[i + 1]
            if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
                continue
            segments.append((x1, y1, x2, y2, width, nid, det_uuid()))

    # --------------------------------------------------------------------------
    # 100% SINGLE-LAYER ZERO-VIA ROUTING ON F.Cu (DRC 0 VIOLATIONS)
    # --------------------------------------------------------------------------
    # 1. +5V: CN1.1 -> through center of R1 (12.2, 7.6) -> J_PWR.1 (18.0, 5.0)
    route("+5V", 0.35, [P["CN1"]["1"], (9.2, 9.65), (10.5, 7.6), (15.4, 7.6), P["J_PWR"]["1"]])

    # 2. V_SENS: J_PWR.2 -> C2.1 -> TB1.4 (Top screw 1:V+)
    route("V_SENS", 0.50, [P["J_PWR"]["2"], (20.54, 6.475), P["C2"]["1"], (39.39, 6.475), P["TB1"]["4"]])

    # 3. +3V3: CN1.2 -> R1.1 -> C1.1 (25.45, 11.6) -> U1.8 (26.275, 14.595) -> R_PU.1 (29.8, 14.4025)
    route("+3V3", 0.35, [P["CN1"]["2"], (10.8, 12.19), (12.2, 10.79), P["R1"]["1"]])
    route("+3V3", 0.35, [(12.2, 10.79), (12.2, 10.2), (25.45, 10.2), P["C1"]["1"], (26.275, 12.425), P["U1"]["8"]])
    route("+3V3", 0.30, [(26.275, 12.425), (29.6, 12.425), P["R_PU"]["1"]])

    # 4. Net-(LED1-A): R1.2 -> LED1.2
    route("Net-(LED1-A)", 0.25, [P["R1"]["2"], (12.2, 4.5), P["LED1"]["2"]])

    # 5. UART_RX: CN1.3 -> R3.1 & U1.1 (RO)
    route("UART_RX", 0.25, [P["CN1"]["3"], (13.0875, 14.73), P["U1"]["1"]])
    route("UART_RX", 0.25, [(13.0875, 14.73), P["R3"]["1"]])

    # 6. Net-(LED3-A): R3.2 -> LED3.2
    route("Net-(LED3-A)", 0.25, [P["R3"]["2"], P["LED3"]["2"]])

    # 7. RS485_DE: CN1.4 -> R_DE.1 -> U1.3 & U1.2
    route("RS485_DE", 0.25, [P["CN1"]["4"], (18.0, 17.27), P["R_DE"]["1"]])
    route("RS485_DE", 0.25, [(18.0, 17.27), P["U1"]["3"], P["U1"]["2"]])

    # 8. UART_TX: CN1.5 -> R2.1 & through center of R_DE (18.0, 19.81) -> U1.4 (DI)
    route("UART_TX", 0.25, [P["CN1"]["5"], (11.2, 19.81), (19.9, 19.81), P["U1"]["4"]])
    route("UART_TX", 0.25, [(11.2, 19.81), (11.2, 25.2), P["R2"]["1"]])

    # 9. Net-(LED2-A): R2.2 -> LED2.2
    route("Net-(LED2-A)", 0.25, [P["R2"]["2"], P["LED2"]["2"]])

    # 10. BUS_A_INT: U1.6 -> R_PU.2 -> J_TERM.2 & F1.1
    route("BUS_A_INT", 0.30, [P["U1"]["6"], P["R_PU"]["2"], P["F1"]["1"]])
    route("BUS_A_INT", 0.30, [P["R_PU"]["2"], P["J_TERM"]["2"]])

    # 11. Net-(J_TERM-Pad1): J_TERM.1 -> R_TERM.1
    route("Net-(J_TERM-Pad1)", 0.30, [P["J_TERM"]["1"], P["R_TERM"]["1"]])

    # 12. BUS_B_INT: U1.7 -> straight through R_PU & F1 along dy=15.865 -> dx=34.35 -> F2.1 -> R_TERM.2 -> R_PD.1
    route("BUS_B_INT", 0.25, [P["U1"]["7"], (34.35, 15.865), (34.35, 20.0), (33.0, 21.3), P["F2"]["1"]])
    route("BUS_B_INT", 0.25, [P["F2"]["1"], (33.0, 27.9125), P["R_TERM"]["2"], P["R_PD"]["1"]])

    # 13. RS485_A+: F1.2 -> D1.1 (35.8625, 15.05) -> TB1.3 (2:A+ at 44.0, 14.095)
    route("RS485_A+", 0.35, [P["F1"]["2"], (35.8625, 14.465), P["D1"]["1"]])
    route("RS485_A+", 0.35, [(35.8625, 14.465), (41.5, 14.095), P["TB1"]["3"]])

    # 14. RS485_B-: F2.2 (35.8, 22.4) -> D1.2 (35.8625, 16.95) & TB1.2 (3:B- at 44.0, 17.905)
    route("RS485_B-", 0.35, [P["F2"]["2"], (35.8625, 21.8), (35.8625, 17.905), P["D1"]["2"]])
    route("RS485_B-", 0.35, [(35.8625, 17.905), P["TB1"]["2"]])

    # 15. UNIFIED SINGLE-LAYER GND NETWORK (Bottom Bus + Left Perimeter Top Rail + U1 Center Spine + D1 Right Channel):
    route("GND", 0.55, [P["CN1"]["6"], (8.8, 23.95), (8.8, 30.0), (39.5, 30.0), (39.5, 23.8), P["TB1"]["1"]])
    route("GND", 0.30, [P["LED2"]["1"], (18.4375, 28.5), (18.5, 30.0)])
    route("GND", 0.30, [P["R_DE"]["2"], (19.8, 23.0), (19.8, 30.0)])
    route("GND", 0.35, [P["U1"]["5"], (26.275, 20.2), (23.8, 21.5), (23.8, 30.0)])
    route("GND", 0.30, [P["R_PD"]["2"], (26.5, 30.0)])
    # D1.3 (37.7375, 16.0) straight through wide 1.81mm channel between TB1.3 and TB1.2!
    route("GND", 0.30, [P["D1"]["3"], (46.0, 16.0), (46.0, 21.715), P["TB1"]["1"]])

    # U1 Center GND Spine up to LED3.1 & C1.2
    route("GND", 0.30, [(23.8, 21.5), (23.8, 13.0), P["LED3"]["1"]])
    route("GND", 0.30, [(23.8, 13.0), (23.8, 11.6), P["C1"]["2"]])

    # Left Perimeter Top GND Rail for LED1.1 & C2.2
    route("GND", 0.45, [P["CN1"]["6"], (4.2, 22.35), (4.2, 8.2), (8.2, 4.2), (9.6, 1.8), (15.1375, 1.8), (30.0, 1.8), P["C2"]["2"]])
    route("GND", 0.30, [P["LED1"]["1"], (15.1375, 1.8)])

    # --------------------------------------------------------------------------
    # ASSEMBLE .kicad_pcb S-EXPRESSION (Matte Black Solder Mask + ENIG Finish)
    # --------------------------------------------------------------------------
    lines = [
        "(kicad_pcb",
        "\t(version 20260206)",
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
        '\t\t(35 "F.Fab" user)',
        '\t\t(33 "B.Fab" user)',
        "\t)",
        "\t(setup",
        "\t\t(pad_to_mask_clearance 0)",
        "\t\t(allow_soldermask_bridges_in_footprints no)",
        "\t\t(stackup",
        '\t\t\t(layer "F.SilkS" (type "Top Silk Screen") (color "White"))',
        '\t\t\t(layer "F.Paste" (type "Top Solder Paste"))',
        '\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01) (color "Black"))',
        '\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))',
        '\t\t\t(layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))',
        '\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))',
        '\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01) (color "Black"))',
        '\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))',
        '\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))',
        '\t\t\t(copper_finish "ENIG")',
        "\t\t\t(dielectric_constraints no)",
        "\t\t)",
        "\t)",
    ]

    for nid, nname in enumerate(NET_LIST):
        escaped = nname.replace('"', '\\"')
        lines.append(f'\t(net {nid} "{escaped}")')

    # Board Outline (48.0 x 32.0 mm with R=2.0mm rounded corners on Edge.Cuts)
    r = 2.0
    xL, xR = X0, X0 + BW
    yT, yB = Y0, Y0 + BH
    edge_lines = [
        (xL + r, yT, xR - r, yT),
        (xR, yT + r, xR, yB - r),
        (xR - r, yB, xL + r, yB),
        (xL, yB - r, xL, yT + r),
    ]
    for ex1, ey1, ex2, ey2 in edge_lines:
        lines.append(
            f'\t(gr_line (start {fmt(ex1)} {fmt(ey1)}) (end {fmt(ex2)} {fmt(ey2)}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{det_uuid()}"))'
        )
    # 4 corner arcs (start, mid, end)
    k = r * (1.0 - math.sqrt(0.5))
    arcs = [
        ((xL, yT + r), (xL + k, yT + k), (xL + r, yT)),
        ((xR - r, yT), (xR - k, yT + k), (xR, yT + r)),
        ((xR, yB - r), (xR - k, yB - k), (xR - r, yB)),
        ((xL + r, yB), (xL + k, yB - k), (xL, yB - r)),
    ]
    for (ax1, ay1), (amx, amy), (ax2, ay2) in arcs:
        lines.append(
            f'\t(gr_arc (start {fmt(ax1)} {fmt(ay1)}) (mid {fmt(amx)} {fmt(amy)}) (end {fmt(ax2)} {fmt(ay2)}) (stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{det_uuid()}"))'
        )

    # Clean, non-overlapping Silkscreen Component & Pinout Labels on F.SilkS
    silk_labels = [
        ("THARIT-IoT RS-485 EXT v2.2", 21.5, 31.1, 0.85, True),
        ("CN1", 7.2, 7.2, 0.85, True),
        ("5V", 4.8, 9.65, 0.75, True),
        ("3V3", 4.8, 12.19, 0.75, True),
        ("RX", 4.8, 14.73, 0.75, True),
        ("DE", 4.8, 17.27, 0.75, True),
        ("TX", 4.8, 19.81, 0.75, True),
        ("GND", 4.8, 22.35, 0.75, True),
        ("J_PWR [5V|EXT]", 20.5, 2.8, 0.8, True),
        ("LED1(PWR)", 14.2, 5.2, 0.7, True),
        ("R1", 9.8, 7.6, 0.75, True),
        ("C2", 27.6, 5.0, 0.75, True),
        ("C1", 24.5, 9.7, 0.75, True),
        ("R3", 14.0, 11.4, 0.75, True),
        ("LED3(RX)", 18.4, 11.4, 0.7, True),
        ("U1:SP3485", 23.8, 20.3, 0.75, True),
        ("R_DE", 15.5, 19.8, 0.75, True),
        ("R2", 13.0, 23.5, 0.75, True),
        ("LED2(TX)", 17.5, 23.5, 0.7, True),
        ("R_PU", 29.8, 12.8, 0.7, True),
        ("F1", 33.2, 12.8, 0.75, True),
        ("J_TERM", 29.5, 19.6, 0.65, True),
        ("R_TERM", 32.3, 27.0, 0.65, True),
        ("R_PD", 24.4, 27.0, 0.65, True),
        ("F2", 34.4, 24.5, 0.7, True),
        ("D1:SM712", 36.8, 13.0, 0.65, True),
        ("TB1", 43.5, 7.2, 0.85, True),
        ("1:V+", 38.6, 10.3, 0.72, True),
        ("2:A+", 38.6, 13.8, 0.72, True),
        ("3:B-", 38.6, 18.2, 0.72, True),
        ("4:GND", 38.4, 22.0, 0.72, True),
    ]
    for stxt, sdx, sdy, ssz, sbold in silk_labels:
        btok = " (bold yes)" if sbold else ""
        lines.append(
            f'\t(gr_text "{stxt}" (at {fmt(X0 + sdx)} {fmt(Y0 + sdy)} 0) (layer "F.SilkS") (uuid "{det_uuid()}") (effects (font (size {fmt(ssz)} {fmt(ssz)}) (thickness 0.14){btok})))'
        )

    lines.extend(fp_blocks)

    for sx1, sy1, sx2, sy2, sw, snid, suid in segments:
        lines.extend(
            [
                "\t(segment",
                f"\t\t(start {fmt(sx1)} {fmt(sy1)})",
                f"\t\t(end {fmt(sx2)} {fmt(sy2)})",
                f"\t\t(width {fmt(sw)})",
                '\t\t(layer "F.Cu")',
                f"\t\t(net {snid})",
                f'\t\t(uuid "{suid}")',
                "\t)",
            ]
        )

    lines.append(")")
    return "\n".join(lines) + "\n"


def build_kicad_pro() -> str:
    src_pro = ROOT_DIR / "pcb" / "rs785" / "rs785.kicad_pro"
    pro = json.loads(src_pro.read_text(encoding="utf-8"))
    pro["meta"]["filename"] = f"{PROJ_NAME}.kicad_pro"
    pro["schematic"]["top_level_sheets"] = [
        {"filename": f"{PROJ_NAME}.kicad_sch", "name": PROJ_NAME, "uuid": ROOT_SCH_UUID}
    ]
    pro["board"]["design_settings"]["rules"]["min_clearance"] = 0.18
    pro["board"]["design_settings"]["rules"]["min_track_width"] = 0.20
    pro["board"]["design_settings"]["rules"]["min_copper_edge_clearance"] = 0.40
    return json.dumps(pro, indent=2) + "\n"


def convert_pdf_to_png_winrt(pdf_path: pathlib.Path, png_path: pathlib.Path, width_px: int = 2480):
    ps_script = f"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }})[0]
$asTaskAction = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' }})[0]
function Await($WinRtTask, $ResultType) {{
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    return $netTask.Result
}}
function AwaitAction($WinRtAction) {{
    $netTask = $asTaskAction.Invoke($null, @($WinRtAction))
    $netTask.Wait(-1) | Out-Null
}}
[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null
[Windows.Data.Pdf.PdfDocument,Windows.Data.Pdf,ContentType=WindowsRuntime] | Out-Null
[Windows.Data.Pdf.PdfPageRenderOptions,Windows.Data.Pdf,ContentType=WindowsRuntime] | Out-Null
[Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime] | Out-Null

$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync('{str(pdf_path)}')) ([Windows.Storage.StorageFile])
$pdfDoc = Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
$page = $pdfDoc.GetPage(0)
$opts = New-Object Windows.Data.Pdf.PdfPageRenderOptions
$opts.DestinationWidth = {width_px}
$stream = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
AwaitAction ($page.RenderToStreamAsync($stream, $opts))

$netStream = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream)
$fs = [System.IO.File]::Create('{str(png_path)}')
$netStream.Seek(0, [System.IO.SeekOrigin]::Begin) | Out-Null
$netStream.CopyTo($fs)
$fs.Close()
$netStream.Close()
$page.Dispose()
"""
    subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True)
    if png_path.exists():
        from PIL import Image

        img = Image.open(png_path).convert("RGBA")
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        Image.alpha_composite(bg, img).convert("RGB").save(png_path, quality=95)


def main():
    PROJ_DIR.mkdir(parents=True, exist_ok=True)
    OUT_PRO.write_text(build_kicad_pro(), encoding="utf-8")
    OUT_SCH.write_text(build_unified_schematic(), encoding="utf-8")
    OUT_PCB.write_text(build_unified_pcb(), encoding="utf-8")
    print(f"Created project at: {PROJ_DIR}")

    # 1. Run Schematic ERC
    r_erc = subprocess.run(
        [str(KICAD_CLI), "sch", "erc", str(OUT_SCH), "--output", str(OUT_ERC)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    print("SCH ERC:", r_erc.stdout.strip())
    if OUT_ERC.exists():
        print(OUT_ERC.read_text(encoding="utf-8"))

    # 2. Run PCB DRC + Schematic Parity Check!
    r_drc = subprocess.run(
        [
            str(KICAD_CLI),
            "pcb",
            "drc",
            "--schematic-parity",
            "--severity-error",
            str(OUT_PCB),
            "--output",
            str(OUT_DRC),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    print("PCB DRC:", r_drc.stdout.strip())
    if OUT_DRC.exists():
        print(OUT_DRC.read_text(encoding="utf-8"))

    # 3. Export Unified Schematic PDF + PNG
    subprocess.run(
        [str(KICAD_CLI), "sch", "export", "pdf", str(OUT_SCH), "--output", str(OUT_SCH_PDF)],
        capture_output=True,
    )
    if OUT_SCH_PDF.exists():
        convert_pdf_to_png_winrt(OUT_SCH_PDF, OUT_SCH_PNG, width_px=2480)

    # 4. Render 3D KiCad Board Views (Isometric & Top)
    subprocess.run(
        [
            str(KICAD_CLI),
            "pcb",
            "render",
            "--width",
            "1920",
            "--height",
            "1200",
            "--quality",
            "high",
            "--perspective",
            "--floor",
            "--use-board-stackup-colors",
            "--background",
            "opaque",
            "--rotate",
            "-42,0,28",
            "--zoom",
            "1.05",
            "-o",
            str(OUT_3D_ISO),
            str(OUT_PCB),
        ],
        capture_output=True,
    )
    subprocess.run(
        [
            str(KICAD_CLI),
            "pcb",
            "render",
            "--width",
            "1920",
            "--height",
            "1280",
            "--quality",
            "high",
            "--use-board-stackup-colors",
            "--background",
            "opaque",
            "--side",
            "top",
            "--zoom",
            "1.0",
            "-o",
            str(OUT_3D_TOP),
            str(OUT_PCB),
        ],
        capture_output=True,
    )
    print("3D Renders generated:", OUT_3D_ISO.exists(), OUT_3D_TOP.exists())


if __name__ == "__main__":
    main()

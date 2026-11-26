import os
import re
import uuid
import shutil
import pathlib
import subprocess

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
SYM_DIR = pathlib.Path(r"C:\Program Files\KiCad\10.0\share\kicad\symbols")
KICAD_CLI = pathlib.Path(r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe")

OUT_PRO_SCH = ROOT_DIR / "pcb" / "rs785" / "rs785.kicad_sch"
OUT_DOC_SCH = ROOT_DIR / "docs" / "Group01_Schematic_Rev0.1.kicad_sch"
OUT_DOC_PDF = ROOT_DIR / "docs" / "Group01_Schematic_Rev0.1.pdf"
OUT_ERC_RPT = ROOT_DIR / "docs" / "Group01_ERC_Rev0.1.rpt"
OUT_IMG_PNG = ROOT_DIR / "images" / "schematic_rev01_kicad.png"

DET_UUID_SEED = 1000


def next_uuid() -> str:
    global DET_UUID_SEED
    DET_UUID_SEED += 1
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"group01-rs485-rev01-{DET_UUID_SEED}"))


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
        if not pm:
            raise KeyError(f"Parent symbol {parent_name} not found in {lib_file}")
        parent_blk = extract_block(txt, pm.start())

        # Extract child properties to override parent properties accurately
        child_props = {}
        for cp in re.finditer(r'\(property "([^"]+)"', blk):
            pname = cp.group(1)
            child_props[pname] = extract_block(blk, cp.start())

        def replace_prop(match):
            pname = match.group(1)
            pfull = extract_block(parent_blk, match.start())
            return pfull

        # Replace properties in parent_blk with child's exact property blocks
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


def fmt(val: float) -> str:
    s = f"{val:.2f}".rstrip("0").rstrip(".")
    return s if s else "0"


class SchematicBuilder:
    def __init__(self):
        self.root_uuid = "0d34a8e4-4fa7-4f96-8ab1-f0927a4caab9"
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

    def add_wire(self, x1: float, y1: float, x2: float, y2: float):
        if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
            return
        self.wires.append((x1, y1, x2, y2, next_uuid()))

    def add_polywire(self, pts):
        for i in range(len(pts) - 1):
            self.add_wire(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])

    def add_junction(self, x: float, y: float):
        self.junctions.append((x, y, next_uuid()))

    def add_label(self, name: str, x: float, y: float, rot: int = 0, just: str = "left bottom"):
        self.labels.append((name, x, y, rot, just, next_uuid()))

    def add_text(
        self,
        text: str,
        x: float,
        y: float,
        size: float = 1.5,
        bold: bool = False,
        just: str = "left top",
    ):
        self.texts.append((text, x, y, size, bold, just, next_uuid()))

    def add_box(self, x1: float, y1: float, x2: float, y2: float):
        self.rectangles.append((x1, y1, x2, y2, next_uuid()))

    def add_component(
        self,
        lib_id: str,
        ref: str,
        value: str,
        x: float,
        y: float,
        rot: int = 0,
        footprint: str = "",
        datasheet: str = "~",
        ref_offset=(0.0, -6.35),
        val_offset=(0.0, 6.35),
        prop_rot: int = None,
        hide_val: bool = False,
        in_bom: str = "yes",
    ):
        uid = next_uuid()
        rx, ry = x + ref_offset[0], y + ref_offset[1]
        vx, vy = x + val_offset[0], y + val_offset[1]
        # Keep text horizontal on page: if symbol rot is 90, 90 in property keeps it horizontal in KiCad 10
        actual_prop_rot = (90 if rot == 90 else 0) if prop_rot is None else prop_rot
        self.symbols.append(
            {
                "lib_id": lib_id,
                "ref": ref,
                "value": value,
                "x": x,
                "y": y,
                "rot": rot,
                "prop_rot": actual_prop_rot,
                "footprint": footprint,
                "datasheet": datasheet,
                "rx": rx,
                "ry": ry,
                "vx": vx,
                "vy": vy,
                "hide_ref": ref.startswith("#"),
                "hide_val": hide_val,
                "in_bom": in_bom,
                "uuid": uid,
            }
        )

    def add_power(self, net_sym: str, x: float, y: float, rot: int = 0):
        ref = f"#PWR{self.pwr_idx:03d}"
        self.pwr_idx += 1
        vo = (0.0, -3.5) if net_sym != "GND" else (0.0, 3.8)
        self.add_component(
            lib_id=f"power:{net_sym}",
            ref=ref,
            value=net_sym,
            x=x,
            y=y,
            rot=rot,
            prop_rot=0,
            hide_val=(net_sym == "PWR_FLAG"),
            val_offset=vo,
            in_bom="yes",
        )

    def render(self) -> str:
        lines = [
            "(kicad_sch",
            "\t(version 20260306)",
            '\t(generator "eeschema")',
            '\t(generator_version "10.0")',
            f"\t(uuid {self.root_uuid})",
            '\t(paper "A4")',
            "\t(title_block",
            '\t\t(title "RS-485 Extension Module for THARIT-IoT (XY-MD02)")',
            '\t\t(date "2026-11-26")',
            '\t\t(rev "0.1")',
            '\t\t(company "Group 01 - IoT-B.Sc.2-69 (Engineering Design Review Draft)")',
            '\t\t(comment 1 "Lead: Chatchawan Taja | Schematic: Channarong Bunyao")',
            '\t\t(comment 2 "Firmware: Natchanon Dokchan | QA & Docs: Phanuwatch Sriraksa")',
            '\t\t(comment 3 "Note: THARIT-IoT GPIO17/16/04 & Power Rail Current = TBR")',
            '\t\t(comment 4 "Status: Schematic Rev.0.1 - Draft for Review Only")',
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
                    "\t\t(stroke (width 0.2) (type dash) (color 80 110 160 1))",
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
                    f"\t\t(effects (font (size 1.25 1.25) (bold yes)) (justify {just}))",
                    f"\t\t(uuid {uid})",
                    "\t)",
                ]
            )

        for s in self.symbols:
            href = " (hide yes)" if s["hide_ref"] else ""
            hval = " (hide yes)" if s["hide_val"] else ""
            pr = s["prop_rot"]
            lines.extend(
                [
                    "\t(symbol",
                    f'\t\t(lib_id "{s["lib_id"]}")',
                    f'\t\t(at {fmt(s["x"])} {fmt(s["y"])} {s["rot"]})',
                    "\t\t(unit 1)",
                    "\t\t(exclude_from_sim no)",
                    f'\t\t(in_bom {s["in_bom"]})',
                    "\t\t(on_board yes)",
                    "\t\t(dnp no)",
                    f'\t\t(uuid {s["uuid"]})',
                    f'\t\t(property "Reference" "{s["ref"]}" (at {fmt(s["rx"])} {fmt(s["ry"])} {pr}) (effects (font (size 1.2 1.2) (bold yes)){href}))',
                    f'\t\t(property "Value" "{s["value"]}" (at {fmt(s["vx"])} {fmt(s["vy"])} {pr}) (effects (font (size 1.1 1.1)){hval}))',
                    f'\t\t(property "Footprint" "{s["footprint"]}" (at {fmt(s["x"])} {fmt(s["y"])} 0) (effects (font (size 1.2 1.2)) (hide yes)))',
                    f'\t\t(property "Datasheet" "{s["datasheet"]}" (at {fmt(s["x"])} {fmt(s["y"])} 0) (effects (font (size 1.2 1.2)) (hide yes)))',
                    "\t\t(instances",
                    '\t\t\t(project "rs785"',
                    f'\t\t\t\t(path "/{self.root_uuid}"',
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


def build_rev01_schematic() -> SchematicBuilder:
    sch = SchematicBuilder()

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

    # ------------------------------------------------------------------
    # BLOCK 1: THARIT-IoT MCU INTERFACE (CN1)
    # ------------------------------------------------------------------
    sch.add_box(16.51, 20.32, 93.98, 91.44)
    sch.add_text("1. THARIT-IoT MCU INTERFACE [TBR]", 19.05, 22.86, size=1.55, bold=True)
    sch.add_text(
        "CN1: 1x6 Header (2.54mm)\n1:5V | 2:3V3 | 3:RX(IO16*) | 4:DE(IO04*) | 5:TX(IO17*) | 6:GND\n*GPIO & Rail Current = TBR vs THARIT-IoT Schematic",
        19.05,
        80.01,
        size=1.08,
    )

    sch.add_component(
        "Connector:Conn_01x06_Pin",
        "CN1",
        "THARIT_IoT_1x6",
        38.10,
        55.88,
        0,
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical",
        ref_offset=(-2.54, -10.16),
        val_offset=(-2.54, 11.43),
    )
    # Pin 1 -> +5V + PWR_FLAG
    sch.add_wire(43.18, 50.80, 55.88, 50.80)
    sch.add_wire(55.88, 50.80, 55.88, 43.18)
    sch.add_junction(55.88, 50.80)
    sch.add_power("+5V", 55.88, 43.18, 0)
    sch.add_wire(55.88, 50.80, 63.50, 50.80)
    sch.add_power("PWR_FLAG", 63.50, 50.80, 0)

    # Pin 2 -> +3V3 + PWR_FLAG
    sch.add_wire(43.18, 53.34, 73.66, 53.34)
    sch.add_wire(73.66, 53.34, 73.66, 43.18)
    sch.add_junction(73.66, 53.34)
    sch.add_power("+3V3", 73.66, 43.18, 0)
    sch.add_wire(73.66, 53.34, 81.28, 53.34)
    sch.add_power("PWR_FLAG", 81.28, 53.34, 0)

    # Pin 3 -> UART_RX (terminate wire directly at label endpoint 73.66!)
    sch.add_wire(43.18, 55.88, 73.66, 55.88)
    sch.add_label("UART_RX", 73.66, 55.88, 0, just="right bottom")

    # Pin 4 -> RS485_DE
    sch.add_wire(43.18, 58.42, 73.66, 58.42)
    sch.add_label("RS485_DE", 73.66, 58.42, 0, just="right bottom")

    # Pin 5 -> UART_TX
    sch.add_wire(43.18, 60.96, 73.66, 60.96)
    sch.add_label("UART_TX", 73.66, 60.96, 0, just="right bottom")

    # Pin 6 -> GND + PWR_FLAG
    sch.add_wire(43.18, 63.50, 55.88, 63.50)
    sch.add_wire(55.88, 63.50, 55.88, 71.12)
    sch.add_junction(55.88, 63.50)
    sch.add_power("GND", 55.88, 71.12, 0)
    sch.add_wire(55.88, 63.50, 63.50, 63.50)
    sch.add_power("PWR_FLAG", 63.50, 63.50, 0)

    # ------------------------------------------------------------------
    # BLOCK 2: DUAL-SOURCE SENSOR POWER DOMAIN (5V / EXT 12-24V)
    # ------------------------------------------------------------------
    sch.add_box(16.51, 96.52, 93.98, 193.04)
    sch.add_text("2. SENSOR POWER SELECTOR (J_PWR)", 19.05, 99.06, size=1.55, bold=True)
    sch.add_text(
        "Power Domain Separation:\n• Pos 1-2: +5V from THARIT-IoT (<10m Lab)\n• Pos 2-3: EXT 12-24V DC (Long Cable)\n• Rev.0.2 Open Action: Add TB_EXT + Reverse Diode",
        19.05,
        172.72,
        size=1.08,
    )

    sch.add_component(
        "Jumper:Jumper_3_Bridged12",
        "J_PWR",
        "1x3_5V_EXT",
        50.80,
        121.92,
        0,
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
        ref_offset=(0.0, -7.62),
        val_offset=(-13.97, 5.08),
    )
    sch.add_polywire([(45.72, 121.92), (35.56, 121.92), (35.56, 114.30)])
    sch.add_power("+5V", 35.56, 114.30, 0)

    sch.add_wire(55.88, 121.92, 81.28, 121.92)
    sch.add_label("EXT_12_24V", 60.96, 121.92, 0)
    sch.add_power("PWR_FLAG", 81.28, 121.92, 0)

    # Pin 2 -> V_SENS + C2 (end wire cleanly at 83.82 with label at 83.82!)
    sch.add_polywire([(50.80, 125.73), (50.80, 134.62), (68.58, 134.62)])
    sch.add_wire(68.58, 134.62, 85.09, 134.62)
    sch.add_label("V_SENS", 85.09, 134.62, 0, just="right bottom")

    sch.add_component(
        "Device:C",
        "C2",
        "10uF / 50V",
        68.58,
        147.32,
        0,
        footprint="Capacitor_SMD:C_1206_3216Metric",
        ref_offset=(8.89, -1.90),
        val_offset=(8.89, 1.90),
    )
    sch.add_wire(68.58, 134.62, 68.58, 143.51)
    sch.add_junction(68.58, 134.62)
    sch.add_wire(68.58, 151.13, 68.58, 157.48)
    sch.add_power("GND", 68.58, 157.48, 0)

    # ------------------------------------------------------------------
    # BLOCK 3: 3.3V RS-485 TRANSCEIVER (U1: SP3485EN) & DIRECTION CTRL
    # ------------------------------------------------------------------
    sch.add_box(97.79, 20.32, 181.61, 111.76)
    sch.add_text("3. 3.3V RS-485 TRANSCEIVER (LOGIC DOMAIN)", 100.33, 22.86, size=1.55, bold=True)

    sch.add_component(
        "Interface_UART:SP3485EN",
        "U1",
        "SP3485EN-L/TR",
        142.24,
        66.04,
        0,
        footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
        datasheet="https://www.maxlinear.com/ds/sp3485.pdf",
        ref_offset=(-8.89, -13.97),
        val_offset=(10.16, 13.97),
    )

    sch.add_wire(142.24, 50.80, 142.24, 38.10)
    sch.add_power("+3V3", 142.24, 38.10, 0)

    sch.add_component(
        "Device:C",
        "C1",
        "100nF / 50V",
        160.02,
        46.99,
        0,
        footprint="Capacitor_SMD:C_0805_2012Metric",
        ref_offset=(9.52, -1.90),
        val_offset=(9.52, 1.90),
    )
    sch.add_polywire([(142.24, 41.91), (160.02, 41.91), (160.02, 43.18)])
    sch.add_junction(142.24, 41.91)
    sch.add_wire(160.02, 50.80, 160.02, 53.34)
    sch.add_power("GND", 160.02, 53.34, 0)

    sch.add_wire(142.24, 81.28, 142.24, 91.44)
    sch.add_power("GND", 142.24, 91.44, 0)

    # Start wires directly at label endpoint 105.41!
    sch.add_wire(105.41, 60.96, 132.08, 60.96)
    sch.add_label("UART_RX", 105.41, 60.96, 0, just="left bottom")

    sch.add_polywire([(132.08, 63.50), (124.46, 63.50), (124.46, 66.04)])
    sch.add_wire(105.41, 66.04, 124.46, 66.04)
    sch.add_wire(124.46, 66.04, 132.08, 66.04)
    sch.add_junction(124.46, 66.04)
    sch.add_label("RS485_DE", 105.41, 66.04, 0, just="left bottom")

    sch.add_component(
        "Device:R",
        "R_DE",
        "10k",
        124.46,
        82.55,
        0,
        footprint="Resistor_SMD:R_0805_2012Metric",
        ref_offset=(-6.35, -1.90),
        val_offset=(-6.35, 1.90),
    )
    sch.add_wire(124.46, 66.04, 124.46, 78.74)
    sch.add_wire(124.46, 86.36, 124.46, 91.44)
    sch.add_power("GND", 124.46, 91.44, 0)

    sch.add_wire(105.41, 71.12, 132.08, 71.12)
    sch.add_label("UART_TX", 105.41, 71.12, 0, just="left bottom")

    # ------------------------------------------------------------------
    # BLOCK 4: STATUS LED INDICATORS (BRANCH TAP TO GND)
    # ------------------------------------------------------------------
    sch.add_box(97.79, 115.57, 175.26, 193.04)
    sch.add_text("4. STATUS LEDs (BRANCH TAP)", 100.33, 118.11, size=1.5, bold=True)

    led_branches = [
        (110.49, "+3V3", True, "R1", "1k", "LED1", "PWR (Grn)"),
        (134.62, "UART_TX", False, "R2", "1k", "LED2", "TX (Blu)"),
        (158.75, "UART_RX", False, "R3", "1k", "LED3", "RX (Org)"),
    ]
    for bx, net_name, is_pwr, r_ref, r_val, l_ref, l_val in led_branches:
        if is_pwr:
            sch.add_power(net_name, bx, 132.08, 0)
            sch.add_wire(bx, 132.08, bx, 138.43)
        else:
            sch.add_polywire([(bx - 6.35, 132.08), (bx, 132.08), (bx, 138.43)])
            sch.add_label(net_name, bx - 6.35, 132.08, 0, just="left bottom")

        sch.add_component(
            "Device:R",
            r_ref,
            r_val,
            bx,
            142.24,
            0,
            footprint="Resistor_SMD:R_0805_2012Metric",
            ref_offset=(4.45, -1.50),
            val_offset=(4.45, 1.90),
        )
        sch.add_wire(bx, 146.05, bx, 153.67)

        sch.add_component(
            "Device:LED",
            l_ref,
            l_val,
            bx,
            157.48,
            90,
            footprint="LED_SMD:LED_0805_2012Metric",
            ref_offset=(6.98, -1.90),
            val_offset=(6.98, 1.90),
        )
        sch.add_wire(bx, 161.29, bx, 166.37)
        sch.add_power("GND", bx, 166.37, 0)

    sch.add_text("I_LED = (3.3V-2.0V)/1k = 1.3mA (No UART Load Drop)", 100.33, 184.15, size=1.05)

    # ------------------------------------------------------------------
    # BLOCK 5: FAIL-SAFE BIAS, 120R TERM, PTC + TVS PROTECTION & TB1
    # ------------------------------------------------------------------
    sch.add_box(185.42, 20.32, 284.48, 158.75)
    sch.add_text("5. RS-485 PROTECTION, BIAS & SENSOR TB1", 187.96, 22.86, size=1.55, bold=True)

    # Segmented bus wires between junctions
    sch.add_wire(152.40, 58.42, 195.58, 58.42)
    sch.add_wire(195.58, 58.42, 210.82, 58.42)
    sch.add_wire(210.82, 58.42, 224.79, 58.42)

    sch.add_polywire([(152.40, 63.50), (172.72, 63.50), (172.72, 88.90), (195.58, 88.90)])
    sch.add_wire(195.58, 88.90, 210.82, 88.90)
    sch.add_wire(210.82, 88.90, 224.79, 88.90)

    sch.add_component(
        "Device:R",
        "R_PU",
        "4.7k",
        195.58,
        45.72,
        0,
        footprint="Resistor_SMD:R_0805_2012Metric",
        ref_offset=(4.80, -1.50),
        val_offset=(4.80, 1.90),
    )
    sch.add_wire(195.58, 36.83, 195.58, 41.91)
    sch.add_power("+3V3", 195.58, 36.83, 0)
    sch.add_wire(195.58, 49.53, 195.58, 58.42)
    sch.add_junction(195.58, 58.42)

    sch.add_component(
        "Device:R",
        "R_PD",
        "4.7k",
        195.58,
        101.60,
        0,
        footprint="Resistor_SMD:R_0805_2012Metric",
        ref_offset=(4.80, -1.50),
        val_offset=(4.80, 1.90),
    )
    sch.add_wire(195.58, 88.90, 195.58, 97.79)
    sch.add_junction(195.58, 88.90)
    sch.add_wire(195.58, 105.41, 195.58, 110.49)
    sch.add_power("GND", 195.58, 110.49, 0)

    sch.add_component(
        "Jumper:Jumper_2_Bridged",
        "J_TERM",
        "TERM_EN",
        210.82,
        66.04,
        90,
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
        ref_offset=(7.62, -1.90),
        val_offset=(7.62, 1.90),
    )
    sch.add_wire(210.82, 58.42, 210.82, 60.96)
    sch.add_junction(210.82, 58.42)

    sch.add_component(
        "Device:R",
        "R_TERM",
        "120R 1%",
        210.82,
        78.74,
        0,
        footprint="Resistor_SMD:R_0805_2012Metric",
        ref_offset=(6.98, -1.50),
        val_offset=(6.98, 1.90),
    )
    sch.add_wire(210.82, 71.12, 210.82, 74.93)
    sch.add_wire(210.82, 82.55, 210.82, 88.90)
    sch.add_junction(210.82, 88.90)

    sch.add_component(
        "Device:Polyfuse",
        "F1",
        "PTC 100mA",
        228.60,
        58.42,
        90,
        footprint="Fuse:Fuse_1206_3216Metric",
        ref_offset=(0.0, -4.20),
        val_offset=(0.0, 4.45),
    )

    sch.add_component(
        "Device:Polyfuse",
        "F2",
        "PTC 100mA",
        228.60,
        88.90,
        90,
        footprint="Fuse:Fuse_1206_3216Metric",
        ref_offset=(0.0, -4.20),
        val_offset=(0.0, 4.45),
    )

    sch.add_component(
        "Diode:SM712_SOT23",
        "D1",
        "SM712",
        246.38,
        114.30,
        0,
        footprint="Package_TO_SOT_SMD:SOT-23",
        datasheet="https://www.littelfuse.com/assetdocs/tvs-diode-arrays-sm712-datasheet",
        ref_offset=(-3.81, -6.35),
        val_offset=(3.81, -6.35),
    )
    sch.add_wire(237.49, 58.42, 237.49, 114.30)
    sch.add_junction(237.49, 58.42)
    sch.add_wire(255.27, 88.90, 255.27, 114.30)
    sch.add_junction(255.27, 88.90)
    sch.add_wire(246.38, 118.11, 246.38, 124.46)
    sch.add_power("GND", 246.38, 124.46, 0)

    sch.add_component(
        "Connector:Screw_Terminal_01x04",
        "TB1",
        "XY-MD02_4P",
        274.32,
        58.42,
        0,
        footprint="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1-4-3.81_1x04_P3.81mm_Horizontal",
        ref_offset=(-2.54, -7.62),
        val_offset=(-3.81, 10.16),
    )

    # TB1 Pin 1 (1:V+) <- V_SENS (start wire at 254.00 with label at 254.00!)
    sch.add_polywire([(254.00, 43.18), (264.16, 43.18), (264.16, 55.88), (269.24, 55.88)])
    sch.add_label("V_SENS", 254.00, 43.18, 0, just="left bottom")

    # TB1 Pin 2 (2:A+) <- F1 Pin 2 (232.41, 58.42)
    sch.add_wire(232.41, 58.42, 237.49, 58.42)
    sch.add_wire(237.49, 58.42, 269.24, 58.42)
    sch.add_label("RS485_A+", 241.30, 58.42, 0)

    # TB1 Pin 3 (3:B-) <- F2 Pin 2 (232.41, 88.90)
    sch.add_wire(232.41, 88.90, 255.27, 88.90)
    sch.add_polywire([(255.27, 88.90), (261.62, 88.90), (261.62, 60.96), (269.24, 60.96)])
    sch.add_label("RS485_B-", 238.76, 88.90, 0)

    # TB1 Pin 4 (4:GND) -> GND
    sch.add_polywire([(269.24, 63.50), (265.43, 63.50), (265.43, 76.20)])
    sch.add_power("GND", 265.43, 76.20, 0)

    sch.add_text(
        "TB1 Order (IPC-2141 Differential Pair):\n1: V+ (Red) | 2: A+ (Yellow) | 3: B- (Green/White) | 4: GND (Black)\nTVS SM712: -7V/+12V Asymmetric, ±8kV ESD",
        187.96,
        142.24,
        size=1.08,
    )

    return sch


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
Write-Output 'Rendered PNG successfully'
"""
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    print("PNG render:", res.returncode, res.stdout.strip(), res.stderr.strip())
    if png_path.exists():
        from PIL import Image
        img = Image.open(png_path).convert("RGBA")
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        flat = Image.alpha_composite(bg, img).convert("RGB")
        flat.save(png_path, quality=95)


def main():
    sch = build_rev01_schematic()
    content = sch.render()

    OUT_PRO_SCH.parent.mkdir(parents=True, exist_ok=True)
    OUT_DOC_SCH.parent.mkdir(parents=True, exist_ok=True)
    OUT_IMG_PNG.parent.mkdir(parents=True, exist_ok=True)

    OUT_PRO_SCH.write_text(content, encoding="utf-8")
    shutil.copyfile(OUT_PRO_SCH, OUT_DOC_SCH)
    print(f"Wrote KiCad 10 Schematic to:\n  - {OUT_PRO_SCH}\n  - {OUT_DOC_SCH}")

    if KICAD_CLI.exists():
        erc_cmd = [
            str(KICAD_CLI),
            "sch",
            "erc",
            str(OUT_PRO_SCH),
            "--output",
            str(OUT_ERC_RPT),
        ]
        res_erc = subprocess.run(erc_cmd, capture_output=True, text=True, encoding="utf-8")
        print("ERC stdout:", res_erc.stdout.strip())
        if OUT_ERC_RPT.exists():
            print("=== ERC REPORT ===")
            print(OUT_ERC_RPT.read_text(encoding="utf-8"))

        pdf_cmd = [
            str(KICAD_CLI),
            "sch",
            "export",
            "pdf",
            str(OUT_PRO_SCH),
            "--output",
            str(OUT_DOC_PDF),
        ]
        res_pdf = subprocess.run(pdf_cmd, capture_output=True, text=True, encoding="utf-8")
        print("PDF export:", res_pdf.returncode, res_pdf.stdout.strip(), res_pdf.stderr.strip())

        if OUT_DOC_PDF.exists():
            convert_pdf_to_png_winrt(OUT_DOC_PDF, OUT_IMG_PNG, width_px=2480)


if __name__ == "__main__":
    main()

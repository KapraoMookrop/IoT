THARIT-IoT RS485 Isolated Expansion Board — Rev.0.1
วันที่ 14 ธันวาคม 2569 | แบบร่างเพื่อการเรียนการสอน — ห้ามส่งผลิต

วิธีเปิด: แตก ZIP ทั้งชุดในโฟลเดอร์เดียวกัน เปิด THARIT_RS485_Rev01.kicad_pro ใน KiCad 10 แล้วเปิด Schematic Editor หรือเปิด .kicad_sch โดยตรงผ่าน Schematic Editor ของโครงการ เก็บ sym-lib-table และ THARIT_RS485.kicad_sym ไว้ด้วยกัน

วงจร: J1 เป็น Host Connector 6 ขา (ลำดับที่เสนอ ไม่ใช่ pin mapping ของ THARIT-IoT ที่ยืนยันแล้ว); U1 เป็นสัญลักษณ์เชิงหน้าที่ ใช้ชื่อขาแทนหมายเลขจริงและตั้ง on_board=no จนกว่าจะวัดโมดูลจริง; ไฟ HOST_5V และ VIO_3V3 แยก Net ไม่ต่อถึงกัน; D1/D2 แสดงไฟเลี้ยง, U2 SN74LVC2G04DBV ขับ D3/D4 แบบ active-low input, C4 วางใกล้ U2, R5 pull-down ด้าน MODULE_DIR; JP2 เลือก 1-2 MCU ตามค่าเริ่มต้น, 2-3 AUTO ยังไม่มีวงจร; TP1–TP6 สำหรับฝั่ง MCU; J2 AUX_GPIO_TBR ยังไม่กำหนดแหล่งสัญญาณ; J3/JP1/R6 DNP เป็นวงจร termination สำรองแบบต่อสายภายนอก ไม่ใช่ socket ของ U1 และไม่ควรติดตั้งจนตรวจ termination เดิม

ก่อนผลิต: ยืนยันลำดับขา DE/RE และขนาดโมดูลจากสินค้าจริง; กำหนด socket/footprint ของ U1 และตั้ง on_board=yes เมื่อพร้อม; ตรวจว่าขา RO มีสถานะ high impedance ระหว่างส่งหรือไม่ (หากลอย ให้พิจารณา pull-up ฝั่ง logic ตามข้อมูลจริง); ตรวจขนาดและชนิด capacitor, LED, connector และ footprint ทั้งหมด; ตรวจพิกัดแหล่งจ่าย 5V/3.3V, startup state, isolation clearance และการเชื่อมต่อกราวด์; ตรวจ ERC/DRC และทดสอบจริง ห้ามนำกราวด์เครื่องมือวัดมาต่อข้าม isolation barrier

แหล่งข้อมูล:
ArtronShop product 843: https://www.artronshop.co.th/product/843/isors485-module-v1
TI SN74LVC2G04: https://www.ti.com/product/SN74LVC2G04
TI datasheet: https://www.ti.com/lit/ds/symlink/sn74lvc2g04.pdf

การตรวจไฟล์: ตรวจวงเล็บ S-expression, รายการสัญลักษณ์และความสอดคล้อง Net บางรายการด้วยสคริปต์แล้ว แต่สภาพแวดล้อมไม่มี KiCad/CLI จึงยังไม่ได้เปิดด้วย KiCad หรือรัน ERC จริง ไม่รับรองความเข้ากันได้จนทดสอบบนเครื่องจริง ไม่มี PCB/Gerber เพื่อป้องกันการนำแบบร่างไปผลิตก่อนตรวจสอบ

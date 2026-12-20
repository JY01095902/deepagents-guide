"""只依赖标准库，可在 python:3.12-slim 内运行。"""

import json
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED

NS = "http://schemas.openxmlformats.org/"
SHEET = NS + "spreadsheetml/2006/main"
REL = NS + "officeDocument/2006/relationships"


def workbook(rows):
    def cell(value):
        if isinstance(value, int):
            return f'<c><v>{value}</v></c>'
        return f'<c t="inlineStr"><is><t>{escape(value)}</t></is></c>'

    body = "".join("<row>" + "".join(map(cell, row)) + "</row>" for row in rows)
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", f'''<Types xmlns="{NS}package/2006/content-types">
        <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
        <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
        <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
        </Types>''')
        for path, kind, target in [("_rels/.rels", "officeDocument", "xl/workbook.xml"),
                                  ("xl/_rels/workbook.xml.rels", "worksheet", "worksheets/sheet1.xml")]:
            z.writestr(path, f'<Relationships xmlns="{NS}package/2006/relationships">'
                       f'<Relationship Id="rId1" Type="{REL}/{kind}" Target="{target}"/></Relationships>')
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{SHEET}" xmlns:r="{REL}"><sheets>'
                   '<sheet name="杭州差旅预算" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{SHEET}"><cols>'
                   '<col min="1" max="4" width="18" customWidth="1"/>'
                   '<col min="5" max="5" width="78" customWidth="1"/></cols>'
                   f'<sheetData>{body}</sheetData></worksheet>')
    return buf.getvalue()


def generate(data):
    rows = [["杭州两日出差预估", "单价（元）", "数量", "金额（元）", "教学模拟 · 依据与说明"]]
    total = 0
    for title, unit, qty, source in data["items"]:
        total += unit * qty
        rows.append([title, unit, qty, unit * qty, source])
    rows.extend([["合计", "", "", total, "单人两天一晚，按上限估算，未统一供餐"],
                 ["预算", "", "", data["budget"], "人民币元"],
                 ["余额", "", "", data["budget"] - total, data["weather"]],
                 ["往返班次", "", "", "", data["train"]],
                 ["第一天", "", "", "", "上午抵杭，下午拜访客户，晚间入住"],
                 ["第二天", "", "", "", "上午复盘，下午整理材料，傍晚返沪"]])
    return workbook(rows), total


if __name__ == "__main__":
    content, cost = generate(json.loads(Path("input.json").read_text(encoding="utf-8")))
    Path("trip.xlsx").write_bytes(content)
    print("预计合计", cost, "元")

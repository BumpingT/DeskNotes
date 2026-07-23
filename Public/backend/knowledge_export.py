"""
DeskNotes — Knowledge Base export functions (TXT, DOCX, XLSX, PPTX)
知识库导出功能
"""
import json
import base64
import io
import zipfile
import html



def build_xlsx(title, content, tags, created_at):
    """Generate XLSX file data from raw content. Returns (file_data_b64, filename)."""
    try:
        from openpyxl import Workbook
    except ImportError:
        return json.dumps({"success": False, "error": "openpyxl not installed"}, ensure_ascii=False)
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws.append(["Field", "Value"])
    ws.append(["Title", title])
    ws.append(["Tags", tags or ""])
    ws.append(["Created", created_at or ""])
    ws.append([])
    ws.append(["Content"])
    for line in (content or "").split(chr(10)):
        ws.append([line])
    buf = io.BytesIO()
    wb.save(buf)
    return json.dumps({
        "success": True,
        "file_data": base64.b64encode(buf.getvalue()).decode(),
        "filename": f"{title}.xlsx"
    }, ensure_ascii=False)


def build_docx_from_data(title, content):
    """Generate DOCX file data from raw content. Returns JSON string."""
    body_parts = ['<w:body>']
    body_parts.append(
        '<w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr>'
        '<w:r><w:rPr><w:b/><w:sz w:val="32"/></w:rPr>'
        '<w:t>' + title + '</w:t></w:r></w:p>'
    )
    for line in content.split(chr(10)):
        if line.startswith("# "):
            body_parts.append(
                '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>'
                '<w:r><w:t>' + line[2:] + '</w:t></w:r></w:p>'
            )
        elif line.startswith("## "):
            body_parts.append(
                '<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr>'
                '<w:r><w:t>' + line[3:] + '</w:t></w:r></w:p>'
            )
        elif line.strip():
            body_parts.append('<w:p><w:r><w:t>' + line + '</w:t></w:r></w:p>')
    body_parts.append('</w:body>')
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + chr(10)
        + '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">' + chr(10)
        + chr(10).join(body_parts) + chr(10) + '</w:document>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>')
        z.writestr("_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/>'
            '</Relationships>')
        z.writestr("word/document.xml", doc_xml)
    return json.dumps({
        "success": True,
        "file_data": base64.b64encode(buf.getvalue()).decode(),
        "filename": f"{title}.docx"
    }, ensure_ascii=False)


def build_pptx_from_data(title, content):
    """Generate PPTX file data from raw content. Returns JSON string."""
    slide_body_parts = []
    for line in content.split(chr(10)):
        if line.startswith("# "):
            slide_body_parts.append(
                '<p:sp><p:nvSpPr><p:cNvPr id="2"/><p:nvSpPrTy/></p:nvSpPr>'
                '<p:spPr><a:xfrm><a:off x="457200" y="1400000"/><a:ext cx="8229600" cy="600000"/></a:xfrm></p:spPr>'
                '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="2400" b="1"/>'
                '<a:t>' + line[2:] + '</a:t></a:r></a:p></p:txBody></p:sp>'
            )
        elif line.strip():
            slide_body_parts.append(
                '<p:sp><p:nvSpPr><p:cNvPr id="3"/><p:nvSpPrTy/></p:nvSpPr>'
                '<p:spPr><a:xfrm><a:off x="457200" y="2000000"/><a:ext cx="8229600" cy="400000"/></a:xfrm></p:spPr>'
                '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="1400"/>'
                '<a:t>' + line + '</a:t></a:r></a:p></p:txBody></p:sp>'
            )
    slide_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + chr(10)
        + '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
        ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">' + chr(10)
        + '  <p:cSld>' + chr(10) + '    <p:spTree>' + chr(10)
        + '      <p:nvGrpSpPr><p:cNvPr id="1"/><p:nvGrpSpPrTy/></p:nvGrpSpPr>' + chr(10)
        + '      <p:grpSpPr/>' + chr(10)
        + '      <p:sp><p:nvSpPr><p:cNvPr id="1"/><p:nvSpPrTy/></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="457200" y="360000"/><a:ext cx="8229600" cy="800000"/></a:xfrm></p:spPr>'
        '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="4400" b="1"/>'
        '<a:t>' + title + '</a:t></a:r></a:p></p:txBody></p:sp>' + chr(10)
        + chr(10).join(slide_body_parts) + chr(10)
        + '    </p:spTree>' + chr(10) + '  </p:cSld>' + chr(10) + '</p:sld>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/ppt/presentation.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
            '<Override PartName="/ppt/slideMasters/slideMaster1.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
            '<Override PartName="/ppt/slides/slide1.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
            '</Types>')
        z.writestr("_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="ppt/presentation.xml"/></Relationships>')
        z.writestr("ppt/_rels/presentation.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" '
            'Target="slideMasters/slideMaster1.xml"/>'
            '<Relationship Id="rId2" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" '
            'Target="slides/slide1.xml"/>'
            '</Relationships>')
        z.writestr("ppt/slideMasters/slideMaster1.xml",
            '<p:sldMaster xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:cSld><p:spTree><p:nvGrpSpPr><p:nvPr><p:cpholder/></p:nvPr></p:nvGrpSpPr>'
            '<p:grpSpPr/></p:spTree></p:cSld></p:sldMaster>')
        z.writestr("ppt/presentation.xml",
            '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:sldMasterIdLst><p:sldMasterId id="1" r:id="rId1"/></p:sldMasterIdLst>'
            '<p:sldIdLst><p:sldId id="256" r:id="rId2"/></p:sldIdLst>'
            '<p:sldSz cx="9144000" cy="6858000"/></p:presentation>')
        z.writestr("ppt/slides/slide1.xml", slide_xml)
    return json.dumps({
        "success": True,
        "file_data": base64.b64encode(buf.getvalue()).decode(),
        "filename": f"{title}.pptx"
    }, ensure_ascii=False)

def export_txt(conn_callback, id: int) -> str:
    """Export document as plain text."""
    conn = conn_callback()
    row = conn.execute("SELECT title, content FROM knowledge WHERE id=?", (id,)).fetchone()
    conn.close()
    if not row:
        return json.dumps({"success": False, "error": "Document not found"}, ensure_ascii=False)
    content = f"# {row['title']}\n\n{row['content'] or ''}"
    return json.dumps({
        "success": True,
        "content": content,
        "filename": f"{row['title']}.txt"
    }, ensure_ascii=False)


def export_docx(conn_callback, id: int) -> str:
    """Export document as DOCX using pure stdlib (ZIP+XML)."""
    conn = conn_callback()
    row = conn.execute("SELECT title, content FROM knowledge WHERE id=?", (id,)).fetchone()
    conn.close()
    if not row:
        return json.dumps({"success": False, "error": "Document not found"}, ensure_ascii=False)

    title = row["title"]
    content = row["content"] or ""

    body_parts = ['<w:body>']
    body_parts.append(
        '<w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr>'
        '<w:r><w:rPr><w:b/><w:sz w:val="32"/></w:rPr>'
        '<w:t>' + html.escape(title) + '</w:t></w:r></w:p>'
    )
    for line in content.split('\n'):
        safe = html.escape(line)
        if line.startswith('# '):
            body_parts.append(
                '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>'
                '<w:r><w:t>' + html.escape(line[2:]) + '</w:t></w:r></w:p>'
            )
        elif line.startswith('## '):
            body_parts.append(
                '<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr>'
                '<w:r><w:t>' + html.escape(line[3:]) + '</w:t></w:r></w:p>'
            )
        elif line.startswith('### '):
            body_parts.append(
                '<w:p><w:pPr><w:pStyle w:val="Heading3"/></w:pPr>'
                '<w:r><w:t>' + html.escape(line[4:]) + '</w:t></w:r></w:p>'
            )
        elif line.strip():
            body_parts.append('<w:p><w:r><w:t>' + safe + '</w:t></w:r></w:p>')
    body_parts.append('</w:body>')

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">\n'
        + '\n'.join(body_parts) + '\n</w:document>'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', (
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>'
        ))
        z.writestr('_rels/.rels', (
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/>'
            '</Relationships>'
        ))
        z.writestr('word/document.xml', doc_xml)

    return json.dumps({
        "success": True,
        "file_data": base64.b64encode(buf.getvalue()).decode(),
        "filename": f"{title}.docx"
    }, ensure_ascii=False)


def export_xlsx(conn_callback, id: int) -> str:
    """Export document as XLSX using openpyxl."""
    try:
        from openpyxl import Workbook
    except ImportError:
        return json.dumps({"success": False, "error": "openpyxl not installed"}, ensure_ascii=False)

    conn = conn_callback()
    row = conn.execute("SELECT title, content, tags, created_at FROM knowledge WHERE id=?", (id,)).fetchone()
    conn.close()
    if not row:
        return json.dumps({"success": False, "error": "Document not found"}, ensure_ascii=False)

    wb = Workbook()
    ws = wb.active
    ws.title = row["title"][:31]
    ws.append(["Field", "Value"])
    ws.append(["Title", row["title"]])
    ws.append(["Tags", row["tags"] or ""])
    ws.append(["Created", row["created_at"] or ""])
    ws.append([])
    ws.append(["Content"])
    for line in (row["content"] or "").split('\n'):
        ws.append([line])

    buf = io.BytesIO()
    wb.save(buf)
    return json.dumps({
        "success": True,
        "file_data": base64.b64encode(buf.getvalue()).decode(),
        "filename": f"{row['title']}.xlsx"
    }, ensure_ascii=False)


def export_pptx(conn_callback, id: int) -> str:
    """Export document as PPTX using pure stdlib (ZIP+XML)."""
    conn = conn_callback()
    row = conn.execute("SELECT title, content FROM knowledge WHERE id=?", (id,)).fetchone()
    conn.close()
    if not row:
        return json.dumps({"success": False, "error": "Document not found"}, ensure_ascii=False)

    title = row["title"]
    content = row["content"] or ""

    slide_body_parts = []
    for line in content.split('\n'):
        if line.startswith('# '):
            slide_body_parts.append(
                '<p:sp><p:nvSpPr><p:cNvPr id="2"/><p:nvSpPrTy/></p:nvSpPr>'
                '<p:spPr><a:xfrm><a:off x="457200" y="1400000"/><a:ext cx="8229600" cy="600000"/></a:xfrm></p:spPr>'
                '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="2400" b="1"/>'
                '<a:t>' + html.escape(line[2:]) + '</a:t></a:r></a:p></p:txBody></p:sp>'
            )
        elif line.strip():
            slide_body_parts.append(
                '<p:sp><p:nvSpPr><p:cNvPr id="3"/><p:nvSpPrTy/></p:nvSpPr>'
                '<p:spPr><a:xfrm><a:off x="457200" y="2000000"/><a:ext cx="8229600" cy="400000"/></a:xfrm></p:spPr>'
                '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="1400"/>'
                '<a:t>' + html.escape(line) + '</a:t></a:r></a:p></p:txBody></p:sp>'
            )
    if not slide_body_parts:
        slide_body_parts.append(
            '<p:sp><p:nvSpPr><p:cNvPr id="2"/><p:nvSpPrTy/></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="457200" y="1500000"/><a:ext cx="8229600" cy="400000"/></a:xfrm></p:spPr>'
            '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="1800"/>'
            '<a:t>(empty)</a:t></a:r></a:p></p:txBody></p:sp>'
        )

    slide_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
        ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">\n'
        '  <p:cSld>\n    <p:spTree>\n'
        '      <p:nvGrpSpPr><p:cNvPr id="1"/><p:nvGrpSpPrTy/></p:nvGrpSpPr>\n'
        '      <p:grpSpPr/>\n'
        '      <p:sp><p:nvSpPr><p:cNvPr id="1"/><p:nvSpPrTy/></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="457200" y="360000"/><a:ext cx="8229600" cy="800000"/></a:xfrm></p:spPr>'
        '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="4400" b="1"/>'
        '<a:t>' + html.escape(title) + '</a:t></a:r></a:p></p:txBody></p:sp>\n'
        + '\n'.join(slide_body_parts) + '\n'
        '    </p:spTree>\n  </p:cSld>\n</p:sld>'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', (
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/ppt/presentation.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
            '<Override PartName="/ppt/slideMasters/slideMaster1.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
            '<Override PartName="/ppt/slides/slide1.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
            '</Types>'
        ))
        z.writestr('_rels/.rels', (
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="ppt/presentation.xml"/></Relationships>'
        ))
        z.writestr('ppt/_rels/presentation.xml.rels', (
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" '
            'Target="slideMasters/slideMaster1.xml"/>'
            '<Relationship Id="rId2" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" '
            'Target="slides/slide1.xml"/>'
            '</Relationships>'
        ))
        z.writestr('ppt/slideMasters/slideMaster1.xml',
            '<p:sldMaster xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:cSld><p:spTree><p:nvGrpSpPr><p:nvPr><p:cpholder/></p:nvPr></p:nvGrpSpPr>'
            '<p:grpSpPr/></p:spTree></p:cSld></p:sldMaster>'
        )
        z.writestr('ppt/presentation.xml',
            '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:sldMasterIdLst><p:sldMasterId id="1" r:id="rId1"/></p:sldMasterIdLst>'
            '<p:sldIdLst><p:sldId id="256" r:id="rId2"/></p:sldIdLst>'
            '<p:sldSz cx="9144000" cy="6858000"/></p:presentation>'
        )
        z.writestr('ppt/slides/slide1.xml', slide_xml)

    return json.dumps({
        "success": True,
        "file_data": base64.b64encode(buf.getvalue()).decode(),
        "filename": f"{title}.pptx"
    }, ensure_ascii=False)


# ─── Import functions（导入功能） ───
def _import_text(filename: str, file_data: bytes) -> str:
    """Import TXT file content."""
    """导入 TXT 文件内容。"""
    return file_data.decode('utf-8', errors='replace')


def _import_docx(filename: str, file_data: bytes) -> str:
    """Import DOCX file: extract text from word/document.xml."""
    """导入 DOCX 文件：从 word/document.xml 提取文本。"""
    import xml.etree.ElementTree as ET
    text_parts = []
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    try:
        with zipfile.ZipFile(io.BytesIO(file_data)) as z:
            if 'word/document.xml' in z.namelist():
                root = ET.fromstring(z.read('word/document.xml'))
                for t in root.findall('.//w:t', ns):
                    if t.text:
                        text_parts.append(t.text)
    except Exception:
        pass
    return '\n'.join(text_parts)


def _import_xlsx(filename: str, file_data: bytes) -> str:
    """Import XLSX file: extract text from cells."""
    """导入 XLSX 文件：从单元格提取文本。"""
    text_parts = []
    try:
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(file_data), data_only=True)
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                for cell in row:
                    if cell is not None:
                        text_parts.append(str(cell))
        wb.close()
    except Exception:
        pass
    return '\n'.join(text_parts)


def _import_pptx(filename: str, file_data: bytes) -> str:
    """Import PPTX file: extract text from slide xml."""
    """导入 PPTX 文件：从幻灯片 XML 提取文本。"""
    import xml.etree.ElementTree as ET
    text_parts = []
    ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
    try:
        with zipfile.ZipFile(io.BytesIO(file_data)) as z:
            for name in z.namelist():
                if name.startswith('ppt/slides/slide') and name.endswith('.xml'):
                    root = ET.fromstring(z.read(name))
                    for t in root.findall('.//a:t', ns):
                        if t.text:
                            text_parts.append(t.text)
    except Exception:
        pass
    return '\n'.join(text_parts)


IMPORT_HANDLERS = {
    '.txt': _import_text,
    '.docx': _import_docx,
    '.xlsx': _import_xlsx,
    '.pptx': _import_pptx,
}


def import_file(filename: str, file_data: bytes) -> dict:
    """Import a file into knowledge base. Returns {success, title, content}."""
    """导入文件到知识库。返回 {success, title, content}。"""
    import os
    ext = os.path.splitext(filename)[1].lower()
    handler = IMPORT_HANDLERS.get(ext)
    if not handler:
        return {"success": False, "error": f"不支持的文件格式: {ext}"}
    try:
        content = handler(filename, file_data)
        title = os.path.splitext(filename)[0]
        if not content.strip():
            content = f"[从 {filename} 导入，未提取到文本内容]"
        return {"success": True, "title": title, "content": content}
    except Exception as e:
        return {"success": False, "error": str(e)}

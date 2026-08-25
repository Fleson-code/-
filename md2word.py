#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""md2word.py - 极简 Markdown -> .docx 转换器（仅用 Python 标准库，离线可用）

维护：AIland OPC · AI编程工程师
支持：# ## ### 标题、段落、**加粗**、`代码`、管道表格、> 引用、- 列表、--- 分隔线。
用法：python md2word.py 输入.md [输出.docx]
"""
import sys, os, re, html, zipfile

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def esc(t):
    return html.escape(t, quote=False)


def inline_runs(text, base_bold=False):
    """把一行文本解析为 run 的 XML（处理 **加粗**、`代码`、[文字](链接)）。"""
    # 链接 [text](url) -> text（保留可读文字）
    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'\1', text)
    parts = re.split(r'(\*\*.+?\*\*|`[^`]+`)', text)
    xml = []
    for p in parts:
        if not p:
            continue
        bold = base_bold
        code = False
        if p.startswith('**') and p.endswith('**'):
            bold = True
            p = p[2:-2]
        elif p.startswith('`') and p.endswith('`'):
            code = True
            p = p[1:-1]
        rpr = []
        if bold:
            rpr.append('<w:b/>')
        if code:
            rpr.append('<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/>')
        rpr_xml = '<w:rPr>%s</w:rPr>' % ''.join(rpr) if rpr else ''
        xml.append('<w:r>%s<w:t xml:space="preserve">%s</w:t></w:r>' % (rpr_xml, esc(p)))
    return ''.join(xml) or '<w:r><w:t/></w:r>'
def para(text, style=None, bold=False, size=None):
    ppr = []
    if style:
        ppr.append('<w:pStyle w:val="%s"/>' % style)
    rpr_extra = ''
    if size:
        rpr_extra = '<w:rPr><w:sz w:val="%d"/></w:rPr>' % size
    ppr_xml = '<w:pPr>%s</w:pPr>' % ''.join(ppr) if ppr else ''
    # size 通过整体 rPr 影响时，简单处理：仅标题用 style
    return '<w:p>%s%s</w:p>' % (ppr_xml, inline_runs(text, bold))


def heading(text, level):
    return '<w:p><w:pPr><w:pStyle w:val="Heading%d"/></w:pPr>%s</w:p>' % (
        level, inline_runs(text, base_bold=False))


def hr():
    return ('<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="6" '
            'w:space="1" w:color="999999"/></w:pBdr></w:pPr></w:p>')


def table_xml(rows):
    """rows: list of list[str]，第一行为表头。"""
    out = ['<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/>'
           '<w:tblW w:w="0" w:type="auto"/>'
           '<w:tblBorders>'
           '<w:top w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
           '<w:left w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
           '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
           '<w:right w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
           '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
           '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
           '</w:tblBorders></w:tblPr>']
    for i, row in enumerate(rows):
        out.append('<w:tr>')
        for cell in row:
            shd = '<w:shd w:val="clear" w:color="auto" w:fill="D9E2F3"/>' if i == 0 else ''
            out.append('<w:tc><w:tcPr>%s</w:tcPr><w:p>%s</w:p></w:tc>' % (
                shd, inline_runs(cell.strip(), base_bold=(i == 0))))
        out.append('</w:tr>')
    out.append('</w:tbl>')
    # 表后加空段，避免连续表格粘连
    out.append('<w:p/>')
    return ''.join(out)
def is_table_sep(line):
    return bool(re.match(r'^\s*\|?[\s:\-|]+\|?\s*$', line)) and '-' in line


def split_row(line):
    line = line.strip()
    if line.startswith('|'):
        line = line[1:]
    if line.endswith('|'):
        line = line[:-1]
    return line.split('|')


def convert_md(md_text):
    lines = md_text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    body = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()

        # 表格：当前行含 |，下一行是分隔行
        if '|' in line and i + 1 < n and is_table_sep(lines[i + 1]):
            header = split_row(line)
            rows = [header]
            i += 2
            while i < n and '|' in lines[i] and lines[i].strip():
                rows.append(split_row(lines[i]))
                i += 1
            body.append(table_xml(rows))
            continue

        if not stripped:
            i += 1
            continue

        if stripped.startswith('### '):
            body.append(heading(stripped[4:], 3))
        elif stripped.startswith('## '):
            body.append(heading(stripped[3:], 2))
        elif stripped.startswith('# '):
            body.append(heading(stripped[2:], 1))
        elif re.match(r'^(-{3,}|\*{3,}|_{3,})$', stripped):
            body.append(hr())
        elif stripped.startswith('> '):
            body.append(para(stripped[2:], style='Quote'))
        elif re.match(r'^[-*+]\s+', stripped):
            body.append(para('• ' + re.sub(r'^[-*+]\s+', '', stripped)))
        elif re.match(r'^\d+\.\s+', stripped):
            body.append(para(stripped))
        else:
            body.append(para(stripped))
        i += 1
    return '\n'.join(body)
CONTENT_TYPES = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>'''

RELS = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''

DOC_RELS = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>'''

STYLES = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:eastAsia="Microsoft YaHei" w:hAnsi="Calibri"/><w:sz w:val="21"/></w:rPr></w:rPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:before="240" w:after="120"/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:rFonts w:eastAsia="Microsoft YaHei"/><w:b/><w:sz w:val="36"/><w:color w:val="1F3864"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:before="200" w:after="100"/><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:rFonts w:eastAsia="Microsoft YaHei"/><w:b/><w:sz w:val="30"/><w:color w:val="2E5496"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:before="160" w:after="80"/><w:outlineLvl w:val="2"/></w:pPr><w:rPr><w:rFonts w:eastAsia="Microsoft YaHei"/><w:b/><w:sz w:val="25"/><w:color w:val="2E5496"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Quote"><w:name w:val="Quote"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="360"/></w:pPr><w:rPr><w:i/><w:color w:val="595959"/></w:rPr></w:style>
<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/><w:tblPr><w:tblBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="808080"/><w:left w:val="single" w:sz="4" w:space="0" w:color="808080"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="808080"/><w:right w:val="single" w:sz="4" w:space="0" w:color="808080"/><w:insideH w:val="single" w:sz="4" w:space="0" w:color="808080"/><w:insideV w:val="single" w:sz="4" w:space="0" w:color="808080"/></w:tblBorders></w:tblPr></w:style>
</w:styles>'''


def build_document_xml(body_xml):
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<w:document xmlns:w="%s"><w:body>%s'
            '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" '
            'w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'
            '</w:body></w:document>') % (W, body_xml)


def write_docx(md_path, out_path):
    with open(md_path, encoding='utf-8') as f:
        md = f.read()
    body = convert_md(md)
    doc_xml = build_document_xml(body)
    with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', CONTENT_TYPES)
        z.writestr('_rels/.rels', RELS)
        z.writestr('word/document.xml', doc_xml)
        z.writestr('word/styles.xml', STYLES)
        z.writestr('word/_rels/document.xml.rels', DOC_RELS)


def main():
    if len(sys.argv) < 2:
        print('用法: python md2word.py 输入.md [输出.docx]')
        sys.exit(1)
    md_path = sys.argv[1]
    out_path = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(md_path)[0] + '.docx'
    write_docx(md_path, out_path)
    print('已生成:', out_path)


if __name__ == '__main__':
    main()

"""Plain, single-column résumé exports with escaped content and no active objects.

Two modes:
- ATS: simple, text-extractable, clear hierarchy, single column, no graphics
- Human: more visual/editorial, with subtle formatting, still ATS-friendly
"""

from html import escape
from io import BytesIO
from xml.sax.saxutils import escape as xml_escape
from zipfile import ZIP_DEFLATED, ZipFile

HEADINGS = {"COMPETÊNCIAS", "EXPERIÊNCIA", "PROJETOS", "FORMAÇÃO", "CERTIFICAÇÕES"}


def _build_resume_lines(text, mode="ats"):
    """Build structured lines from plain text resume."""
    lines = text.splitlines()
    structured = []
    for line in lines:
        if not line.strip():
            structured.append({"type": "blank", "text": ""})
        elif line in HEADINGS:
            structured.append({"type": "heading", "text": line})
        elif not structured or structured[-1]["type"] in {"heading", "blank"}:
            if not structured or structured[-1]["type"] != "blank":
                structured.append({"type": "heading", "text": line})
            else:
                structured[-1] = {"type": "heading", "text": line}
        else:
            structured.append({"type": "body", "text": line})
    return structured


def resume_html(text, mode="ats"):
    """Generate HTML resume. ATS mode is minimal; Human mode adds subtle styling."""
    structured = _build_resume_lines(text, mode)

    if mode == "ats":
        # ATS: minimal, single column, no graphics, high contrast, clear hierarchy
        style = """
        body{font:11pt Arial,sans-serif;line-height:1.5;max-width:180mm;margin:20mm auto;color:#000;padding:0 8mm;background:#fff}
        h1{font-size:18pt;font-weight:700;margin:0 0 4pt;color:#000}
        h2{font-size:12pt;font-weight:700;margin:16pt 0 4pt;color:#000;border-bottom:1px solid #000;padding-bottom:2pt}
        p{white-space:pre-wrap;overflow-wrap:anywhere;margin:4pt 0;color:#000}
        .contact{font-size:10pt;color:#333;margin-bottom:8pt}
        @page{margin:20mm}
        @media print{body{margin:0;padding:0}}
        """
        title = "Currículo (ATS)"
    else:
        # Human: slightly more visual, still ATS-friendly
        style = """
        body{font:11pt system-ui,-apple-system,Arial,sans-serif;line-height:1.5;max-width:190mm;margin:20mm auto;color:#1a1a2e;padding:0 10mm;background:#fff}
        h1{font-size:20pt;font-weight:700;margin:0 0 2pt;color:#1a1a2e}
        h2{font-size:13pt;font-weight:600;margin:18pt 0 6pt;color:#1a1a2e;border-bottom:2px solid #2563eb;padding-bottom:4pt}
        p{white-space:pre-wrap;overflow-wrap:anywhere;margin:5pt 0;color:#1a1a2e}
        .contact{font-size:10pt;color:#4b5563;margin-bottom:10pt}
        .contact a{color:#2563eb;text-decoration:none}
        .section-gap{margin-top:8pt}
        @page{margin:20mm}
        @media print{body{margin:0;padding:0}}
        """
        title = "Currículo"

    paragraphs = []
    for item in structured:
        if item["type"] == "heading":
            tag = "h1" if not any(p.startswith("<h1") for p in paragraphs) else "h2"
            paragraphs.append(f"<{tag}>{escape(item['text'])}</{tag}>")
        elif item["type"] == "blank":
            if mode == "human":
                paragraphs.append('<p class="section-gap"></p>')
        else:
            cls = (
                ' class="contact"'
                if "·" in item["text"]
                and not paragraphs
                or (paragraphs and paragraphs[-1].startswith("<h1"))
                else ""
            )
            paragraphs.append(f"<p{cls}>{escape(item['text'])}</p>")

    return (
        f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>{title}</title>'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<style>{style}</style>"
        "<body>" + "\n".join(paragraphs) + "</body></html>"
    ).encode("utf-8")


def resume_docx(text, mode="ats"):
    """Generate DOCX resume. ATS mode uses standard styles; Human mode adds subtle formatting."""
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    structured = _build_resume_lines(text, mode)

    paragraphs = []
    for item in structured:
        if item["type"] == "heading":
            style = "Title" if not any('w:styleId="Title"' in p for p in paragraphs) else "Heading1"
            # XML 1.0 excludes control characters
            line = "".join(c for c in item["text"] if ord(c) >= 32 or c == "\t")
            paragraphs.append(
                f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr><w:r><w:t xml:space="preserve">{xml_escape(line)}</w:t></w:r></w:p>'
            )
        elif item["type"] == "blank":
            if mode == "human":
                paragraphs.append('<w:p><w:pPr><w:spacing w:after="120"/></w:pPr></w:p>')
        else:
            style = "Normal"
            # XML 1.0 excludes control characters
            line = "".join(c for c in item["text"] if ord(c) >= 32 or c == "\t")
            paragraphs.append(
                f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr><w:r><w:t xml:space="preserve">{xml_escape(line)}</w:t></w:r></w:p>'
            )

    if mode == "ats":
        # ATS: standard margins, simple styles
        page_size = '<w:pgSz w:w="12240" w:h="15840"/>'
        margins = '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/>'
        normal_style = """<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:pPr><w:spacing w:after="100" w:line="276" w:lineRule="auto"/></w:pPr><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial"/><w:sz w:val="22"/><w:color w:val="000000"/></w:rPr></w:style>"""
        title_style = """<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:after="180"/></w:pPr><w:rPr><w:b/><w:sz w:val="36"/><w:color w:val="000000"/></w:rPr></w:style>"""
        heading_style = """<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="100"/></w:pPr><w:rPr><w:b/><w:sz w:val="24"/></w:rPr></w:style>"""
    else:
        # Human: slightly wider margins, more readable styles
        page_size = '<w:pgSz w:w="12240" w:h="15840"/>'
        margins = '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/>'
        normal_style = """<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:pPr><w:spacing w:after="120" w:line="288" w:lineRule="auto"/></w:pPr><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="22"/><w:color w:val="1A1A2E"/></w:rPr></w:style>"""
        title_style = """<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:after="200"/></w:pPr><w:rPr><w:b/><w:sz w:val="40"/><w:color w:val="1A1A2E"/></w:rPr></w:style>"""
        heading_style = """<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="280" w:after="120"/></w:pPr><w:rPr><w:b/><w:sz w:val="26"/><w:color w:val="2563EB"/></w:rPr></w:style>"""

    document = (
        f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{ns}"><w:body>'
        + "".join(paragraphs)
        + f"<w:sectPr>{page_size}{margins}</w:sectPr></w:body></w:document>"
    )
    styles = f'''<?xml version="1.0" encoding="UTF-8"?><w:styles xmlns:w="{ns}">
{normal_style}
{title_style}
{heading_style}
</w:styles>'''
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>',
        )
        archive.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        )
        archive.writestr(
            "word/_rels/document.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        )
        archive.writestr("word/document.xml", document)
        archive.writestr("word/styles.xml", styles)
    return output.getvalue()


def resume_pdf_human(text):
    """Generate PDF via HTML (requires external renderer - placeholder for future).
    For now, returns HTML that can be printed to PDF."""
    return resume_html(text, mode="human")


# Backward compatibility
def resume_html_legacy(text):
    return resume_html(text, mode="ats")


def resume_docx_legacy(text):
    return resume_docx(text, mode="ats")

"""Markdown resume to a plain, single-column Word file that applicant systems can read."""
import re
import zipfile
from xml.sax.saxutils import escape

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
TYPES = HEAD + """<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>
</Types>"""
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
RELS = HEAD + f"""<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="{REL}/officeDocument" Target="word/document.xml"/></Relationships>"""
DOC_RELS = HEAD + f"""<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="{REL}/styles" Target="styles.xml"/>
<Relationship Id="rId2" Type="{REL}/numbering" Target="numbering.xml"/></Relationships>"""
NUMBERING = HEAD + f"""<w:numbering {W}><w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/>
<w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/>
<w:pPr><w:ind w:left="300" w:hanging="220"/></w:pPr></w:lvl></w:abstractNum>
<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>"""


def _style(sid, name, ppr, rpr, based=True):
    return (f'<w:style w:type="paragraph" w:styleId="{sid}"{"" if based else " w:default=" + chr(34) + "1" + chr(34)}>'
            f'<w:name w:val="{name}"/>{"<w:basedOn w:val=" + chr(34) + "Normal" + chr(34) + "/>" if based else ""}'
            f"<w:pPr>{ppr}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>")


STYLES = HEAD + f"<w:styles {W}>" + "".join([
    _style("Normal", "Normal", '<w:spacing w:after="60" w:line="259" w:lineRule="auto"/>',
           '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="22"/>', based=False),
    _style("Title", "Title", '<w:spacing w:after="20"/>', '<w:b/><w:sz w:val="36"/>'),
    _style("Heading1", "heading 1",
           '<w:keepNext/><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="808080"/></w:pBdr>'
           '<w:spacing w:before="200" w:after="80"/><w:outlineLvl w:val="0"/>', '<w:b/><w:sz w:val="25"/>'),
    _style("Heading2", "heading 2", '<w:keepNext/><w:spacing w:before="110" w:after="30"/><w:outlineLvl w:val="1"/>',
           '<w:b/><w:sz w:val="23"/>'),
    _style("ListBullet", "List Bullet",
           '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr><w:spacing w:after="40"/>', ""),
]) + "</w:styles>"


def _runs(s):
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: m[1] if m[1] in m[2] else f"{m[1]} ({m[2]})", s)
    out = []
    for part in re.split(r"(\*\*.+?\*\*|(?<!\w)[*_][^*_]+[*_](?!\w))", s):
        if not part:
            continue
        fmt = ""
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            fmt, part = "<w:rPr><w:b/></w:rPr>", part[2:-2]
        elif len(part) > 2 and part[0] == part[-1] and part[0] in "*_":
            fmt, part = "<w:rPr><w:i/></w:rPr>", part[1:-1]
        out.append(f'<w:r>{fmt}<w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
    return "".join(out)


def convert(markdown, out, page="letter"):
    body = []
    for line in re.sub(r"<!--.*?-->", "", markdown, flags=re.S).splitlines():
        line = line.strip()
        if not line or re.fullmatch(r"[-*_]{3,}", line):
            continue
        style = None
        for prefix, name in (("### ", "Heading2"), ("## ", "Heading1"), ("# ", "Title")):
            if line.startswith(prefix):
                style, line = name, line[len(prefix):]
                break
        else:
            if re.match(r"[-*•]\s+", line):
                style, line = "ListBullet", re.sub(r"^[-*•]\s+", "", line)
        ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        body.append(f"<w:p>{ppr}{_runs(line)}</w:p>")
    w, h = (11906, 16838) if page == "a4" else (12240, 15840)
    sect = (f'<w:sectPr><w:pgSz w:w="{w}" w:h="{h}"/><w:pgMar w:top="1000" w:right="1080" w:bottom="1000" '
            'w:left="1080" w:header="500" w:footer="500" w:gutter="0"/></w:sectPr>')
    doc = HEAD + f"<w:document {W}><w:body>{''.join(body)}{sect}</w:body></w:document>"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in (("[Content_Types].xml", TYPES), ("_rels/.rels", RELS), ("word/document.xml", doc),
                           ("word/_rels/document.xml.rels", DOC_RELS), ("word/styles.xml", STYLES),
                           ("word/numbering.xml", NUMBERING)):
            z.writestr(name, data)
    return out

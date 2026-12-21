"""Produce plain text or a single PDF page in a short-lived worker."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

TEXT = {".txt", ".md", ".markdown", ".csv", ".tsv", ".log"}
FORMATS = TEXT | {".pdf", ".doc", ".docx", ".xlsx", ".pptx", ".odt"}
MIB = 1024 * 1024


def extension(row):
    return Path(row["title"]).suffix.lower() if row["is_file"] else ""


def preview(path, ext, page):
    env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "LANG", "HOME", "ANTIWORDHOME")
           if key in os.environ}
    try:
        return subprocess.run(
            [sys.executable, "-m", "backend.reader", str(path), ext, str(page)],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            check=True, timeout=12,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def office(path, ext):
    from defusedxml import ElementTree

    with ZipFile(path) as archive:
        if sum(entry.file_size for entry in archive.infolist() if entry.filename.endswith(".xml")) > 24 * MIB:
            raise ValueError()

        def xml(name):
            return ElementTree.fromstring(archive.read(name), forbid_dtd=True)

        def runs(node):
            return "".join(t.text or "" for t in node.iterfind(".//{*}t"))

        if ext == ".docx":
            for p in xml("word/document.xml").iterfind(".//{*}p"):
                yield runs(p)
        elif ext == ".odt":
            for p in xml("content.xml").iter():
                if p.tag.split("}")[-1] in ("p", "h"):
                    yield "".join(p.itertext())
        else:
            folder = "ppt/slides/slide" if ext == ".pptx" else "xl/worksheets/sheet"
            names = [n for n in archive.namelist() if re.fullmatch(folder + r"[0-9]+\.xml", n)]
            if not names or len(names) > 500:
                raise ValueError()
            strings = []
            if ext == ".xlsx" and "xl/sharedStrings.xml" in archive.namelist():
                strings = [runs(si) for si in xml("xl/sharedStrings.xml")]
            for name in sorted(names, key=lambda n: int(re.search(r"\d+", n)[0])):
                number = re.search(r"\d+", name)[0]
                if ext == ".pptx":
                    yield f"\n第 {number} 页"
                    for p in xml(name).iterfind(".//{*}p"):
                        yield runs(p)
                else:
                    yield f"\n工作表 {number}"
                    for row in xml(name).iterfind(".//{*}row"):
                        cells = []
                        for cell in row.findall("{*}c"):
                            value = cell.findtext("{*}v", "")
                            if cell.get("t") == "s":
                                value = strings[int(value)]
                            elif cell.get("t") == "inlineStr":
                                value = runs(cell)
                            cells.append(value)
                        yield "\t".join(cells)


def document(path, ext):
    if ext in TEXT:
        data = path.read_bytes()
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            return data.decode("utf-16")
        if b"\0" in data:
            raise ValueError()
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return data.decode("gb18030")
    if ext == ".doc":
        return subprocess.check_output(["antiword", "-m", "UTF-8.txt", "-w", "0", str(path)],
                                       timeout=8).decode("utf-8")
    lines = []
    length = 0
    for line in office(path, ext):
        length += len(line) + 1
        if length > 2 * MIB:
            raise ValueError()
        lines.append(line)
    return "\n".join(lines)


def render(path, ext, page):
    if ext == ".pdf":
        import pypdfium2 as pdf
        with pdf.PdfDocument(path) as doc:
            if not page:
                return {"pages": len(doc)}
            sheet = doc[page - 1]
            width, height = sheet.get_size()
            if min(width, height) <= 0:
                raise ValueError()
            bitmap = sheet.render(scale=2200 / max(width, height))
            bitmap.to_pil().convert("RGB").save(sys.stdout.buffer, "JPEG", quality=92)
            return None
    text = document(path, ext)
    if len(text) > 2 * MIB:
        raise ValueError()
    return {"text": text}


if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (512 * MIB, 512 * MIB))
        resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    result = render(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]))
    if result is not None:
        sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode())

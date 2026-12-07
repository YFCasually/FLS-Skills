#!/usr/bin/env python3
"""Validate the documented v1 handoff structure. Does not inspect visual fidelity."""
import argparse
import csv
import hashlib
import json
import re
import zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

FIELDS = ["id", "name", "state", "coordinate_space", "geometry", "typography", "appearance", "constraints", "interaction"]
BASES = {"measured", "fitted", "recommended", "unknown"}

class LocalLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in {"src", "href", "poster"} and value:
                self.links.append((tag, key, value))
            if key == "srcset" or (key == "style" and "url(" in (value or "")):
                raise ValueError("Use ordinary relative image paths; inline CSS URLs/srcset need manual review")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def inside(root, relative):
    p = PurePosixPath(relative)
    require(not p.is_absolute() and ".." not in p.parts and "\\" not in relative, f"Unsafe relative path: {relative}")
    target = (root / relative).resolve()
    require(target.is_relative_to(root.resolve()), f"Path escapes handoff: {relative}")
    return target

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def properties(group):
    require(isinstance(group, dict), "Property group must be an object")
    if "not_applicable" in group:
        require(bool(group["not_applicable"]), "Missing not-applicable reason")
        return
    require(bool(group), "Empty property group must explain why not applicable")
    for key, prop in group.items():
        require(isinstance(prop, dict) and "value" in prop and prop.get("basis") in BASES and bool(prop.get("evidence")) and bool(prop.get("unit")), f"Missing evidence/basis/value: {key}")
        if prop["basis"] == "unknown":
            require(prop["value"] is None, f"Unknown property must use null: {key}")
        else:
            require(prop["value"] is not None, f"Known property cannot use null: {key}")

def validate(root, archive=None):
    root = root.resolve()
    for path in ["README.md", "交付查看器.html", "页面测量规范.md", "验收记录.md", "参数/元素.json", "参数/元素.csv", "参数/元素.md", "参数/资源映射.json", "提示词/SwiftUI开发提示词.md", "提示词/标注复现与验收提示词.md", "证据/测量方法.md", "证据/文件校验.json"]:
        require((root / path).is_file(), f"Missing required file: {path}")
    for name in ["原图", "标注图", "资源", "参考代码"]:
        require((root / name).is_dir() and any((root / name).iterdir()), f"Missing/nonempty directory required: {name}")
    for name in ["原图", "标注图"]:
        require(any(p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".tiff", ".heic", ".svg"} for p in (root / name).rglob("*")), f"No image in {name}")
    data = json.loads((root / "参数/元素.json").read_text())
    require(data.get("schema_version") == 1 and bool(data.get("scope")), "Missing schema version/scope")
    im = data["image"]
    require(im["width_px"] > 0 and im["height_px"] > 0 and bool(im["scale_basis"]), "Invalid source geometry/evidence")
    require(im["scale"] is None or (isinstance(im["scale"], (int, float)) and im["scale"] > 0), "Invalid scale")
    elements = data["elements"]
    require(bool(elements), "Empty elements")
    ids = set()
    for e in elements:
        require(all(k in e for k in FIELDS), "Element missing required fields")
        require(e["id"] and e["id"] not in ids, "Duplicate/empty element ID")
        ids.add(e["id"])
        for k in FIELDS[4:]:
            properties(e[k])
    with (root / "参数/元素.csv").open(newline="") as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == FIELDS, "CSV header mismatch")
        rows = list(reader)
    require(len(rows) == len(elements), "CSV/JSON count mismatch")
    for row, e in zip(rows, elements):
        for k in FIELDS:
            value = json.loads(row[k]) if k in FIELDS[4:] else row[k]
            require(value == e[k], f"CSV/JSON mismatch: {e['id']}.{k}")
    md = (root / "参数/元素.md").read_text()
    require(all(e["id"] in md for e in elements), "Markdown misses element IDs (values require manual review)")
    mappings = json.loads((root / "参数/资源映射.json").read_text())
    require(isinstance(mappings, list), "Resource mapping must be a list")
    for a in mappings:
        require(a.get("name") and a.get("action") in {"reuse", "new", "system", "not_used"} and isinstance(a.get("files"), list), "Invalid resource mapping")
        require(a["files"] or a["action"] in {"system", "not_used"}, "Local resource missing files")
        for f in a["files"]:
            p = inside(root, f["path"])
            require(p.is_file() and sha(p) == f["sha256"], f"Resource missing/hash mismatch: {p.name}")
            require(f["scale"] > 0 and f["width_px"] > 0 and f["height_px"] > 0, "Invalid resource dimensions")
    for catalog in (root / "资源").rglob("*.imageset"):
        contents = json.loads((catalog / "Contents.json").read_text())
        for item in contents["images"]:
            if "filename" in item:
                p = inside(root, str((catalog / item["filename"]).relative_to(root)))
                require(p.is_file(), f"Missing imageset file: {p.name}")
    markup = (root / "交付查看器.html").read_text()
    parser = LocalLinks()
    parser.feed(markup)
    require(not re.search(r"@import|url\s*\(", markup, re.I), "CSS network/local dependencies need explicit review; use inline styles without URLs")
    for tag, key, url in parser.links:
        if url.startswith("#"):
            continue
        parsed = urlsplit(url)
        if parsed.scheme or parsed.netloc:
            require(tag == "a" and key == "href" and parsed.scheme == "https", f"Nonlocal viewer dependency: {url}")
            continue  # Optional official-source link, not required to render offline.
        require(not parsed.path.startswith("/"), f"Absolute viewer path: {url}")
        require(inside(root, unquote(parsed.path)).is_file(), f"Broken viewer link: {url}")
    require(not any(p.is_symlink() for p in root.rglob("*")), "Handoff must not contain symlinks")
    manifest = json.loads((root / "证据/文件校验.json").read_text())
    actual = {str(p.relative_to(root)): sha(p) for p in root.rglob("*") if p.is_file() and p != root / "证据/文件校验.json"}
    require(manifest == actual, "Manifest file list/hash mismatch")
    if archive:
        with zipfile.ZipFile(archive) as z:
            names = z.namelist()
            require(len(names) == len(set(names)), "Duplicate ZIP entries")
            files = {}
            for info in z.infolist():
                path = PurePosixPath(info.filename)
                require(not path.is_absolute() and ".." not in path.parts and "\\" not in info.filename and path.parts and path.parts[0] == root.name, "Unsafe/wrong-root ZIP entry")
                require((info.external_attr >> 16) & 0o170000 != 0o120000, "ZIP symlink forbidden")
                if not info.is_dir():
                    files[str(path.relative_to(root.name))] = hashlib.sha256(z.read(info)).hexdigest()
            require(z.testzip() is None, "ZIP CRC failure")
        expected = {str(p.relative_to(root)): sha(p) for p in root.rglob("*") if p.is_file()}
        require(files == expected, "ZIP content differs from handoff")
    return {"elements": len(elements), "assets": len(mappings), "checks": "passed", "visual_validation": "not_performed_by_this_script"}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--zip", type=Path)
    args = p.parse_args()
    try:
        print(json.dumps(validate(args.directory, args.zip), ensure_ascii=False))
    except (ValueError, KeyError, OSError, TypeError, zipfile.BadZipFile) as e:
        p.exit(1, f"Validation failed: {e}\n")

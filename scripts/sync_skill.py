#!/usr/bin/env python3
"""Validate and push exactly one first-party skill plus its repository records."""
import argparse
import json
import re
import subprocess
from pathlib import Path
from update_readme import ROOT, render

SUSPICIOUS = re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{24,}")

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

def preflight(root, name):
    if not re.fullmatch(r"fls-[a-z0-9-]+", name):
        raise ValueError("Skill name must use lowercase fls- prefix")
    folder = root / "skills" / name
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Skill must be a real directory inside skills/")
    meta = json.loads((folder / "skill.json").read_text())
    if meta.get("name") != name or not re.fullmatch(r"\d+\.\d+\.\d+", meta.get("version", "")):
        raise ValueError("Invalid skill metadata/version")
    text = (folder / "SKILL.md").read_text()
    frontmatter = re.match(r"\A---\n(.*?)\n---(?:\n|$)", text, re.S)
    header = frontmatter.group(1) if frontmatter else ""
    if not re.search(rf"^name: {re.escape(name)}$", header, re.M) or not re.search(r"^description: \S", header, re.M):
        raise ValueError("SKILL.md frontmatter missing or inconsistent")
    if "TODO" in text or "[TODO" in text:
        raise ValueError("Unfinished skill scaffold")
    if git(root, "diff", "--cached", "--name-only"):
        raise ValueError("Staging area is not empty; preserve existing staged changes")
    if git(root, "branch", "--show-current") != "main":
        raise ValueError("Expected main; do not silently switch branches")
    if git(root, "diff", "--name-only", "--diff-filter=U"):
        raise ValueError("Unresolved merge conflict")
    remote = git(root, "remote", "get-url", "origin")
    if remote not in {"https://github.com/YFCasually/FLS-Skills.git", "https://github.com/YFCasually/FLS-Skills", "git@github.com:YFCasually/FLS-Skills.git"}:
        raise ValueError("Origin is not the configured FLS-Skills repository")
    candidates = [p for p in folder.rglob("*") if p.is_file() or p.is_symlink()] + [root / "CHANGELOG.md", root / "README.md"]
    for p in candidates:
        if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Symlink/outside repository: {p}")
        if p.name.startswith(".env") or p.suffix.lower() in {".zip", ".p12", ".p8", ".key", ".mobileprovision", ".png", ".jpg", ".jpeg", ".pdf"}:
            raise ValueError(f"Binary/private material needs separate review before publishing: {p.name}")
        if p.stat().st_size > 1024 * 1024:
            raise ValueError(f"Oversize file needs separate review: {p.name}")
        if SUSPICIOUS.search(p.read_bytes()):
            raise ValueError(f"Possible credential in {p.name}; inspect locally, do not print contents")
    return [f"skills/{name}", "README.md", "CHANGELOG.md"]

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        selected = preflight(ROOT, args.name)
        expected = render(ROOT)
        if args.dry_run:
            print(json.dumps({"paths": selected, "readme_would_change": not (ROOT / "README.md").exists() or (ROOT / "README.md").read_text() != expected}, ensure_ascii=False))
            raise SystemExit(0)
        (ROOT / "README.md").write_text(expected)
        subprocess.run(["git", "-C", str(ROOT), "add", "--", *selected], check=True)
        if git(ROOT, "diff", "--cached", "--name-only"):
            subprocess.run(["git", "-C", str(ROOT), "diff", "--cached", "--check"], check=True)
            subprocess.run(["git", "-C", str(ROOT), "commit", "-m", f"Update {args.name} and skill index"], check=True)
        subprocess.run(["git", "-C", str(ROOT), "push", "origin", "main"], check=True)
        local = git(ROOT, "rev-parse", "HEAD")
        remote = git(ROOT, "ls-remote", "origin", "refs/heads/main").split()[0]
        if local != remote:
            raise ValueError("Remote commit differs from local HEAD")
        print(f"Uploaded and verified: {local}")
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as e:
        parser.exit(1, f"Stopped; local work preserved: {e}\n")

#!/usr/bin/env python3
"""Build everything and publish it as a GitHub release.

    python3 scripts/make_release.py v1.5 "Reader's Edition 1.5" notes.md            # check, then ask before publishing
    python3 scripts/make_release.py v1.5 "Reader's Edition 1.5" notes.md --dry-run  # build and check only

It rebuilds the EPUB, the GEDCOM, the worklist and the PDF, runs check_epub.py and EPUBCheck, and stops if anything
fails or if the working tree differs from what is committed and pushed (the release is tagged at the pushed main).
Then it attaches the three files under the names the README's download links use:

    Stout.Allied.Families.epub   Stout.Allied.Families.pdf   Stout.Allied.Families.ged

The notes file is the release description, in Markdown. Its "Files" list should give the PDF's page count and the
GEDCOM's people and families, which this script prints.

Needs the GitHub CLI (`gh`, signed in), epubcheck and weasyprint (`brew install gh epubcheck weasyprint`).
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
NAME = "Stout & Allied Families"
ASSET = "Stout.Allied.Families"


def run(*cmd, capture=False):
    print("$", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=ROOT, capture_output=capture, text=True)
    if r.returncode:
        sys.exit(f"failed: {' '.join(cmd)}\n{(r.stdout or '') + (r.stderr or '') if capture else ''}")
    return r.stdout if capture else ""


def run_bytes(*cmd):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, check=True).stdout


def same_epub(path, committed):
    """The two EPUBs hold the same files, the build time apart."""
    import io
    import zipfile

    def contents(z):
        return {n: re.sub(rb'<meta property="dcterms:modified">[^<]*</meta>', b"", z.read(n)) for n in z.namelist()}
    with zipfile.ZipFile(path) as new, zipfile.ZipFile(io.BytesIO(committed)) as old:
        return contents(new) == contents(old)


def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry = "--dry-run" in sys.argv
    if len(args) != 3:
        sys.exit(__doc__)
    tag, title, notes = args
    if not Path(notes).is_file():
        sys.exit(f"no notes file: {notes}")

    run("python3", "scripts/build_epub.py")
    run("python3", "scripts/check_epub.py")
    run("epubcheck", f"build/{NAME}.epub")
    ged = run("python3", "scripts/export_gedcom.py", capture=True)
    run("python3", "scripts/find_ocr_errors.py")
    pdf = run("python3", "scripts/build_pdf.py", capture=True)
    print(ged.strip().splitlines()[0])
    print(pdf.strip().splitlines()[-1])

    # the EPUB records when it was built: if that is all that differs from the committed one, keep the committed one
    changed = run("git", "status", "--porcelain", capture=True).splitlines()
    epub = f' M "build/{NAME}.epub"'
    if epub in changed and same_epub(BUILD / f"{NAME}.epub", run_bytes("git", "show", f"HEAD:build/{NAME}.epub")):
        run("git", "checkout", "--", f"build/{NAME}.epub")
        changed.remove(epub)
    if changed:
        sys.exit("the build changed committed files; commit and push them first:\n" + "\n".join(changed))
    run("git", "fetch", "-q", "origin")
    if run("git", "rev-parse", "HEAD", capture=True) != run("git", "rev-parse", "origin/main", capture=True):
        sys.exit("HEAD is not the pushed main: push first, or check out main")

    if dry:
        print("dry run: nothing published")
        return
    with tempfile.TemporaryDirectory() as tmp:
        files = []
        for ext in ("epub", "pdf", "ged"):
            dst = Path(tmp) / f"{ASSET}.{ext}"
            shutil.copy(BUILD / f"{NAME}.{ext}", dst)
            files.append(str(dst))
        if input(f"Publish {tag} ({title}) with {', '.join(Path(f).name for f in files)}? [y/N] ").strip().lower() != "y":
            sys.exit("not published")
        run("gh", "release", "create", tag, "--target", "main", "--title", title, "--notes-file", notes, *files)


if __name__ == "__main__":
    main()

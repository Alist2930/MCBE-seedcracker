#!/usr/bin/env python3
"""Package the Windows GUI (PyQt5) release into a distributable zip.

Runs PyInstaller on gui/build.spec, then zips the collected app folder into
dist/MCBEseedcracker_winui_v<version>.zip. Requires PyInstaller + PyQt5 in
the running environment (see gui/build_conda.bat for the conda setup).

Usage:
    python scripts/package_winui.py                  # dist/MCBEseedcracker_winui_v<version>.zip
    python scripts/package_winui.py --out <dir>      # custom output directory
    python scripts/package_winui.py --keep-build     # keep the PyInstaller work dir
"""

import argparse
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GUI_DIR = PROJECT_ROOT / 'gui'
SPEC_FILE = GUI_DIR / 'build.spec'
VERSION_INFO = GUI_DIR / 'version_info.txt'

# COLLECT name in gui/build.spec (also the top-level folder inside the zip)
APP_DIR_NAME = 'MCBE Seed Cracker'
EXE_NAME = APP_DIR_NAME + '.exe'

# Payload that must exist inside the archive (relative to the app folder).
# PyInstaller >= 6 collects binaries/datas under _internal/, older versions
# put them at the app root; both layouts are accepted.
REQUIRED_IN_ARCHIVE = [
    EXE_NAME,
    'core/native/crack_low32_win_x86_64.dll',
    'core/native/crack_high32_win_x86_64.dll',
    'core/native/crack_low32.cl',
    'core/data/structures.json',
    'core/data/biomes.json',
    'ui/data/structures.json',
    'ui/data/biomes.json',
]


def read_version():
    """Extract the product version from gui/version_info.txt (fallback: none)."""
    try:
        text = VERSION_INFO.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return None
    m = re.search(r'filevers=\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)', text)
    if m:
        return '.'.join(m.groups())
    return None


def main():
    parser = argparse.ArgumentParser(description='Package the Windows GUI release zip')
    parser.add_argument('--out', default=str(PROJECT_ROOT / 'dist'),
                        help='output directory (default: dist/)')
    parser.add_argument('--keep-build', action='store_true',
                        help='keep the PyInstaller build directory (build/winui)')
    args = parser.parse_args()

    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print('[ERROR] PyInstaller is not installed in this Python environment.')
        print('        Run this script with the GUI build environment active')
        print('        (see gui/build_conda.bat) or: pip install pyinstaller PyQt5')
        sys.exit(1)

    version = read_version()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_name = 'MCBEseedcracker_winui' + (f'_v{version}' if version else '') + '.zip'
    zip_path = out_dir / zip_name

    build_root = PROJECT_ROOT / 'build' / 'winui'
    dist_dir = build_root / 'dist'
    work_dir = build_root / 'work'

    print('[1/3] Running PyInstaller (this can take a few minutes)...')
    # cwd=gui so the spec's relative datas/pathex resolve as when built by hand
    cmd = [sys.executable, '-m', 'PyInstaller', str(SPEC_FILE),
           '--noconfirm', '--distpath', str(dist_dir), '--workpath', str(work_dir)]
    result = subprocess.run(cmd, cwd=str(GUI_DIR))
    if result.returncode != 0:
        print('[ERROR] PyInstaller build failed')
        sys.exit(1)

    app_dir = dist_dir / APP_DIR_NAME
    if not (app_dir / EXE_NAME).is_file():
        print(f'[ERROR] expected executable not found: {app_dir / EXE_NAME}')
        sys.exit(1)

    print('[2/3] Zipping app folder...')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(app_dir.rglob('*')):
            if path.is_file():
                zf.write(path, f'{APP_DIR_NAME}/{path.relative_to(app_dir).as_posix()}')

    print('[3/3] Verifying archive...')
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())

        def has(rel):
            return (f'{APP_DIR_NAME}/{rel}' in names
                    or f'{APP_DIR_NAME}/_internal/{rel}' in names)

        missing = [rel for rel in REQUIRED_IN_ARCHIVE if not has(rel)]
        if missing:
            print('[ERROR] archive is incomplete, missing:')
            for rel in missing:
                print(f'  - {rel}')
            sys.exit(1)
        total = sum(zi.file_size for zi in zf.infolist())

    print(f'[OK] {zip_path}')
    print(f'     {len(names)} files, {total / 1024 / 1024:.1f} MiB '
          f'(uncompressed), archive {zip_path.stat().st_size / 1024 / 1024:.1f} MiB')

    if args.keep_build:
        print(f'[INFO] build directory kept: {build_root}')
    else:
        shutil.rmtree(build_root, ignore_errors=True)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Package the web release into a distributable zip.

The web release contains the standard-library web server (web/), the shared
core, the prebuilt frontend bundle (web/frontend/dist) and the tracked
web/server_config.json template. Recipients unzip the archive and start the
server with:

    python -m web.server

No pip dependencies are required (Python >= 3.8). Runtime artifacts
(web/data task store, __pycache__, node_modules) are excluded, but the
frontend source + package.json ship so the bundle can be rebuilt.

Usage:
    python scripts/package_web.py                 # dist/MCBEseedcracker_web_v<version>.zip
    python scripts/package_web.py --out <dir>     # custom output directory
"""

import argparse
import re
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VERSION_INFO = PROJECT_ROOT / 'gui' / 'version_info.txt'

# Top-level folder name inside the zip (mirrors the repository layout so
# `python -m web.server` works right after extraction)
ARCHIVE_ROOT = 'MCBEseedcracker'

# Directories never packed (matched on the directory name, any depth)
EXCLUDED_DIRS = {'__pycache__', '.git', 'node_modules', 'sounds'}
# Directory paths never packed (relative to the project root)
EXCLUDED_DIR_PATHS = {
    ('web', 'data'),           # runtime task store
}
# File names never packed (any depth)
EXCLUDED_FILES = {
    'session_data.json',
    'crack_config.json',
}
# File patterns never packed (any depth)
EXCLUDED_PATTERNS = ['*.py[cod]', 'progress_*.json', 'README*.md',
                     'found_seeds*.txt']

# Contents packed from the repository root
INCLUDE_DIRS = ['web', 'core']

# Files that must exist in the archive for a valid web release
REQUIRED_IN_ARCHIVE = [
    'web/__init__.py',
    'web/server_config.json',
    'web/server/__init__.py',
    'web/server/__main__.py',
    'web/server/httpd.py',
    'web/server/manager.py',
    'web/server/settings.py',
    'web/server/store.py',
    'web/server/worker.py',
    'web/frontend/dist/index.html',
    'core/low32.py',
    'core/high32.py',
    'core/reporter.py',
    'core/config_loader.py',
    'core/check_cpu.py',
    'core/data/structures.json',
    'core/data/biomes.json',
    'core/native/crack_low32.cl',
    'core/native_src/crack_low32.c',
    'core/native_src/crack_high32.c',
]

# Native library name fragments expected per platform (warn when missing)
PLATFORM_LIB_HINTS = {
    'Windows': 'win_x86_64',
    'Linux': 'linux_x86_64',
    'macOS': 'macos_arm64',
}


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


def is_excluded(path, base):
    """Return True when path (absolute) must not be packed."""
    rel = path.relative_to(base)
    if any(part in EXCLUDED_DIRS for part in rel.parts[:-1]):
        return True
    # Exact directory-path exclusions (e.g. core/data must survive the
    # generic 'data' name check, only web/data is runtime state)
    for depth in range(1, len(rel.parts)):
        if rel.parts[:depth] in EXCLUDED_DIR_PATHS:
            return True
    if path.name in EXCLUDED_FILES:
        return True
    for pat in EXCLUDED_PATTERNS:
        if path.match(pat):
            return True
    return False


def collect_files():
    """Yield (source_path, archive_path) pairs for every file to pack."""
    for name in INCLUDE_DIRS:
        src_dir = PROJECT_ROOT / name
        if not src_dir.is_dir():
            raise SystemExit(f'[ERROR] required directory missing: {src_dir}')
        for path in sorted(src_dir.rglob('*')):
            if path.is_file() and not is_excluded(path, PROJECT_ROOT):
                yield path, f'{ARCHIVE_ROOT}/{name}/{path.relative_to(src_dir).as_posix()}'


def main():
    parser = argparse.ArgumentParser(description='Package the web release zip')
    parser.add_argument('--out', default=str(PROJECT_ROOT / 'dist'),
                        help='output directory (default: dist/)')
    args = parser.parse_args()

    version = read_version()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_name = 'MCBEseedcracker_web' + (f'_v{version}' if version else '') + '.zip'
    zip_path = out_dir / zip_name

    dist_index = PROJECT_ROOT / 'web' / 'frontend' / 'dist' / 'index.html'
    if not dist_index.is_file():
        raise SystemExit('[ERROR] web/frontend/dist/index.html missing - '
                         'run `npm install && npm run build` in web/frontend first')

    pairs = list(collect_files())
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for src, arcname in pairs:
            zf.write(src, arcname)

    # Post-write verification
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        missing = [f'{ARCHIVE_ROOT}/{rel}' for rel in REQUIRED_IN_ARCHIVE
                   if f'{ARCHIVE_ROOT}/{rel}' not in names]
        if missing:
            print('[ERROR] archive is incomplete, missing:')
            for rel in missing:
                print(f'  - {rel}')
            sys.exit(1)

        if any('node_modules' in n for n in names):
            print('[ERROR] node_modules leaked into the archive')
            sys.exit(1)

        native_prefix = f'{ARCHIVE_ROOT}/core/native/'
        native_names = [n for n in names if n.startswith(native_prefix)]
        for platform, hint in PLATFORM_LIB_HINTS.items():
            if not any(hint in n for n in native_names):
                print(f'[WARNING] no {platform} native library in core/native/ '
                      f'(expected a *{hint}* prebuilt library)')

        total = sum(zi.file_size for zi in zf.infolist())
        print(f'[OK] {zip_path}')
        print(f'     {len(names)} files, {total / 1024 / 1024:.1f} MiB '
              f'(uncompressed), archive {zip_path.stat().st_size / 1024 / 1024:.1f} MiB')


if __name__ == '__main__':
    main()

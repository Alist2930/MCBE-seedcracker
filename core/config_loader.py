# -*- coding: utf-8 -*-
"""Configuration and native library loading for the MCBE seed cracker core.

Reads configuration from config.json; if the file doesn't exist, a default
configuration is created. All errors raise ConfigError instead of exiting so
every frontend (CLI / GUI / web) can present them in its own way.
"""
import json
import platform
import sys
from pathlib import Path


class ConfigError(Exception):
    """Raised when config.json is missing/unreadable/invalid or validation fails."""


def native_lib_candidates(base):
    """Return platform-specific shared library filename candidates in priority order.

    Prebuilt per-platform artifacts ({base}_{os}_{arch}.so/.dll) are preferred
    so Linux, macOS and Windows libraries can be shipped side by side without
    compiling; the bare {base}.so/.dll produced by an older local build works
    as a fallback.
    """
    machine = platform.machine().lower()
    arch = 'arm64' if machine in ('arm64', 'aarch64') else 'x86_64'
    if sys.platform == 'win32':
        return [f'{base}_win_{arch}.dll', base + '.dll']
    os_tag = 'macos' if sys.platform == 'darwin' else 'linux'
    return [f'{base}_{os_tag}_{arch}.so', base + '.so']


def native_dir():
    """Directory containing the prebuilt native libraries.

    Development layout: core/native. PyInstaller frozen layout: the bundled
    'core/native' directory inside _MEIPASS (see gui/build.spec datas).
    """
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS) / 'core' / 'native'
    return Path(__file__).resolve().parent / 'native'


def resolve_native_lib(directory, base):
    """Return the first existing native library path for the current platform.

    Args:
        directory: Directory that contains the built libraries
        base: Library base name, e.g. 'crack_low32'

    Raises:
        RuntimeError: If none of the candidate libraries exist.
    """
    missing = []
    for name in native_lib_candidates(base):
        path = Path(directory) / name
        if path.exists():
            return path
        missing.append(name)
    raise RuntimeError(
        f"Native library not found for '{base}' (tried: {', '.join(missing)}). "
        f"Run the build script first (build.bat on Windows, ./build.sh on Linux/macOS)")


def load_config(config_dir=None):
    """Load configuration from config.json inside config_dir (default: cwd).

    If the file doesn't exist, a default configuration is created.
    Returns (config_dict, created) where created is True when the default
    configuration was just written.

    Raises:
        ConfigError: If config.json has syntax errors.
    """
    config_dir = Path(config_dir) if config_dir is not None else Path.cwd()
    config_file = config_dir / 'config.json'

    # Load config file
    if config_file.exists():
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                return json.load(f), False
        except json.JSONDecodeError as e:
            raise ConfigError(
                f"config.json has syntax errors!\n"
                f"File: {config_file}\n"
                f"Error: {e}\n\n"
                f"Please fix the JSON syntax error and try again.\n"
                f"Common issues:\n"
                f"  - Missing comma between items\n"
                f"  - Missing closing bracket ] or }}\n"
                f"  - Unquoted strings")
        except Exception as e:
            raise ConfigError(f"Failed to load config.json: {e}")

    # If config.json doesn't exist, create it with default values
    default_config = {
        "low32": {
            "test_mode": False,
            "start": 0,
            "end": 4294967295,
            "use_gpu": True,
            "mc_version": "1.18+",
            "targets": [
                {"structure": "swamp_hut", "x": 2136, "z": -1176},
                {"structure": "jungle_temple", "x": -360, "z": -248},
                {"structure": "desert_temple", "x": -936, "z": 4744},
                {"structure": "ocean_monument", "x": 792, "z": -792},
                {"structure": "end_city", "x": 1352, "z": -1208}
            ]
        },
        "high32": {
            "test_mode": False,
            "start": 0,
            "end": 100000000,
            "low32": 1818588773,
            "mc_version": "26.50",
            "samples": [
                {"x": -270, "z": 470, "y": 200, "biome_id": 186},
                {"x": -1922, "z": 1231, "y": 200, "biome_id": 185},
                {"x": -4706, "z": 3302, "y": 200, "biome_id": 132},
                {"x": -935, "z": 2592, "y": 200, "biome_id": 5},
                {"x": -2697, "z": 1363, "y": 200, "biome_id": 4}
            ],
            "lcg_structures": []
        }
    }

    with open(config_file, 'w', encoding='utf-8') as f:
        json.dump(default_config, f, indent=2)

    return default_config, True


def validate_low32_config(config):
    """Validate low32 configuration parameters

    Args:
        config: Configuration dictionary

    Raises:
        ValueError: If validation fails
    """
    UINT32_MAX = 4294967295

    # Optional MC version tier: 1.18+ (default, 64-bit seeds) or a legacy
    # 32-bit-seed tier (1.16-1.17 / 1.14-1.15 / 1.11-1.13)
    mc_version = config.get('mc_version', '1.18+')
    if mc_version not in ('1.18+', '1.16-1.17', '1.14-1.15', '1.11-1.13'):
        raise ValueError(
            "Configuration error: 'mc_version' must be '1.18+', '1.16-1.17', '1.14-1.15' or '1.11-1.13'")

    # Validate targets
    targets = config.get('targets', [])
    if not targets or len(targets) == 0:
        raise ValueError("Configuration error: 'targets' list is empty. At least one target structure is required.")

    # Validate each target
    for i, target in enumerate(targets):
        if not isinstance(target, dict):
            raise ValueError(f"Configuration error: target {i} is not a dictionary")

        # Check required fields
        if 'structure' not in target:
            raise ValueError(f"Configuration error: target {i} missing 'structure' field")

        if 'x' not in target or 'z' not in target:
            raise ValueError(f"Configuration error: target {i} missing coordinates")

        # Check structure name is string
        if not isinstance(target['structure'], str):
            raise ValueError(f"Configuration error: target {i} 'structure' must be a string")

        # Check coordinates are integers
        if not isinstance(target['x'], int) or not isinstance(target['z'], int):
            raise ValueError(f"Configuration error: target {i} coordinates must be integers")

    # Validate range parameters
    start = config.get('start', 0)
    end = config.get('end', UINT32_MAX)

    if not isinstance(start, int) or not isinstance(end, int):
        raise ValueError("Configuration error: 'start' and 'end' must be integers")

    if start < 0 or start > UINT32_MAX:
        raise ValueError(f"Configuration error: 'start' must be in range [0, {UINT32_MAX}]")

    if end < 0 or end > UINT32_MAX:
        raise ValueError(f"Configuration error: 'end' must be in range [0, {UINT32_MAX}]")

    if start > end:
        raise ValueError("Configuration error: 'start' must be <= 'end'")

    # Validate max_results
    max_results = config.get('max_results', 10000)
    if not isinstance(max_results, int) or max_results <= 0:
        raise ValueError("Configuration error: 'max_results' must be a positive integer")


def get_low32_config(config_dir=None):
    """Get low32-bit cracker configuration

    Args:
        config_dir: Directory containing config.json (default: cwd)

    Returns:
        dict with keys: test_mode, start, end, use_gpu, auto_fallback, seeds_per_thread, max_results, targets

    Raises:
        ConfigError: If config.json is unreadable or validation fails
    """
    config, _created = load_config(config_dir)

    default = {
        'test_mode': False,
        'start': 0,
        'end': 4294967296,  # 2^32
        'use_gpu': True,
        'auto_fallback': True,
        'seeds_per_thread': 256,
        'max_results': 10000,
        'mc_version': '1.18+',  # or '1.16-1.17' / '1.14-1.15' / '1.11-1.13' (legacy 32-bit seeds)
        'targets': [
            {"structure": "swamp_hut", "x": 2136, "z": -1176},
            {"structure": "jungle_temple", "x": -360, "z": -248},
            {"structure": "desert_temple", "x": -936, "z": 4744},
            {"structure": "ocean_monument", "x": 792, "z": -792},
            {"structure": "end_city", "x": 1352, "z": -1208},
        ]
    }

    if config and 'low32' in config:
        # Merge with defaults
        for key, value in default.items():
            if key not in config['low32']:
                config['low32'][key] = value

        # Validate configuration
        try:
            validate_low32_config(config['low32'])
        except ValueError as e:
            raise ConfigError(f"{e}\n\nPlease fix the error in config.json and try again.")

        return config['low32']

    return default


def validate_high32_config(config):
    """Validate high32 configuration parameters

    Args:
        config: Configuration dictionary

    Raises:
        ValueError: If validation fails
    """
    UINT32_MAX = 4294967295

    # Validate samples
    samples = config.get('samples', [])
    if not samples or len(samples) == 0:
        raise ValueError("Configuration error: 'samples' list is empty. At least one biome sample is required.")

    # Validate each sample
    for i, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise ValueError(f"Configuration error: sample {i} is not a dictionary")

        # Check required fields
        for field in ['x', 'z', 'y', 'biome_id']:
            if field not in sample:
                raise ValueError(f"Configuration error: sample {i} missing '{field}' field")

        # Check coordinates are integers
        if not isinstance(sample['x'], int) or not isinstance(sample['z'], int) or not isinstance(sample['y'], int):
            raise ValueError(f"Configuration error: sample {i} coordinates must be integers")

        # Check biome_id is integer
        if not isinstance(sample['biome_id'], int):
            raise ValueError(f"Configuration error: sample {i} 'biome_id' must be an integer")

    # Validate range parameters
    start = config.get('start', 0)
    end = config.get('end', 100000000)

    if not isinstance(start, int) or not isinstance(end, int):
        raise ValueError("Configuration error: 'start' and 'end' must be integers")

    if start < 0 or start > UINT32_MAX:
        raise ValueError(f"Configuration error: 'start' must be in range [0, {UINT32_MAX}]")

    if end < 0 or end > UINT32_MAX:
        raise ValueError(f"Configuration error: 'end' must be in range [0, {UINT32_MAX}]")

    if start > end:
        raise ValueError("Configuration error: 'start' must be <= 'end'")

    # Validate low32
    low32 = config.get('low32', 1818588773)
    if not isinstance(low32, int) or low32 < 0 or low32 > UINT32_MAX:
        raise ValueError(f"Configuration error: 'low32' must be in range [0, {UINT32_MAX}]")

    # Validate lcg_structures (optional, for Java LCG phase 2+3 mode)
    lcg_structures = config.get('lcg_structures', [])
    if lcg_structures is None:
        lcg_structures = []
    if not isinstance(lcg_structures, list):
        raise ValueError("Configuration error: 'lcg_structures' must be a list")

    valid_lcg_types = {'trail_ruins', 'trial_chamber', 'abandoned_camp'}
    for i, s in enumerate(lcg_structures):
        if not isinstance(s, dict):
            raise ValueError(f"Configuration error: lcg_structure {i} is not a dictionary")
        for field in ['type', 'x', 'z']:
            if field not in s:
                raise ValueError(f"Configuration error: lcg_structure {i} missing '{field}' field")
        if s['type'] not in valid_lcg_types:
            raise ValueError(f"Configuration error: lcg_structure {i} has invalid type '{s['type']}'. Valid: {sorted(valid_lcg_types)}")
        if not isinstance(s['x'], int) or not isinstance(s['z'], int):
            raise ValueError(f"Configuration error: lcg_structure {i} coordinates must be integers")


def get_high32_config(config_dir=None):
    """Get high32-bit cracker configuration

    Args:
        config_dir: Directory containing config.json (default: cwd)

    Raises:
        ConfigError: If config.json is unreadable or validation fails
    """
    config, _created = load_config(config_dir)

    default = {
        'test_mode': False,
        'start': 0,
        'end': 100000000,  # 100M
        'low32': 1818588773,
        'mc_version': '1.21.60',
        'samples': [
            {"x": -270, "z": 470, "y": 200, "biome_id": 186, "name": "pale_garden"},
            {"x": -1922, "z": 1231, "y": 200, "biome_id": 185, "name": "cherry_grove"},
            {"x": -4706, "z": 3302, "y": 200, "biome_id": 132, "name": "flower_forest"},
            {"x": -935, "z": 2592, "y": 200, "biome_id": 5, "name": "taiga"},
            {"x": -2697, "z": 1363, "y": 200, "biome_id": 4, "name": "forest"}
        ],
        'lcg_structures': []
    }

    if config and 'high32' in config:
        # Merge with defaults
        for key, value in default.items():
            if key not in config['high32']:
                config['high32'][key] = value

        # Validate configuration
        try:
            validate_high32_config(config['high32'])
        except ValueError as e:
            raise ConfigError(f"{e}\n\nPlease fix the error in config.json and try again.")

        return config['high32']

    return default


def mc_version_to_cubiomes(mc_version, warn=None):
    """Convert MC version string to cubiomes version constant

    Supported versions:
    - "26.50" (Dappled Forest, latest)
    - "26.30-26.40" (Sulfur Caves)
    - "1.21.60-26.23" (Pale Garden expanded range)
    - "1.21.50" (Pale Garden supported)
    - "1.21-1.21.40" (No Pale Garden)
    - "1.20.60-81" (Cherry Grove)
    - "1.20.0-51" (Cherry Grove)
    - "1.19" (Deep Dark, Mangrove Swamp)
    - "1.18" (Lush Caves, Dripstone Caves)

    Args:
        mc_version: String like '1.21.60', '1.21.50', '1.21-1.21.40', '26.50', etc.
        warn: Optional callback for warning messages (e.g. reporter.warn)

    Returns:
        Integer version constant for cubiomes
    """
    # Version mapping (only supported versions)
    version_map = {
        '26.50': 35,  # MC_26_3
        '26.30-26.40': 34,  # MC_26_2
        '1.21.60-26.23': 29,  # MC_1_21_5
        '1.21.50': 28,  # MC_1_21_WD
        '1.21-1.21.40': 27,  # MC_1_21_3
        '1.20.60-81': 25,  # MC_1_20
        '1.20.0-51': 25,  # MC_1_20
        '1.19': 24,  # MC_1_19
        '1.18': 22,  # MC_1_18
    }

    # Check if exact version is in map
    if mc_version in version_map:
        return version_map[mc_version]

    # Try partial match (e.g., '1.21.60' should match '1.21.60-26.23')
    parts = mc_version.split('.')
    if len(parts) >= 2:
        major_minor = f"{parts[0]}.{parts[1]}"
        # Try to find closest match
        for ver_key in version_map:
            if ver_key.startswith(major_minor):
                return version_map[ver_key]

    # Default to latest version
    if warn:
        warn(f"Unknown MC version '{mc_version}', using latest (26.50)")
    return 35  # MC_26_3

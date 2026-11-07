# -*- coding: utf-8 -*-
"""
Minecraft Bedrock Version Mapping Configuration
For WinUI and Linux version selection
"""

# ==================== Version Mapping ====================

# Bedrock version -> cubiomes code mapping (based on ChunkBase version correspondence)
BEDROCK_VERSION_MAP = {
    # Bedrock 26.50 (Java 26.3 Goes Wild update, Dappled Forest)
    "26.50": {
        "cubiomes_code": 35,  # MC_26_3
        "warning": None
    },

    # Bedrock 26.30-26.40 (Java 26.2 Chaos Cubed Drop, Sulfur Caves)
    "26.30-26.40": {
        "cubiomes_code": 34,  # MC_26_2
        "warning": None
    },

    # Bedrock 1.21.60-26.23 (Java 1.21.5-26.1, Pale Garden expanded range)
    "1.21.60-26.23": {
        "cubiomes_code": 29,  # MC_1_21_5 (1.21.5 through 1.21.11 share same biome generation)
        "warning": None
    },

    # Bedrock 1.21.50 (Java 1.21.4 Winter Drop)
    "1.21.50": {
        "cubiomes_code": 28,  # MC_1_21_WD
        "warning": None
    },

    # Bedrock 1.21-1.21.40 (Java 1.21-1.21.3, no Pale Garden)
    "1.21-1.21.40": {
        "cubiomes_code": 27,  # MC_1_21_3
        "warning": None
    },

    # Bedrock 1.20.60-1.20.81 (Java 1.20.5-1.20.6)
    "1.20.60-81": {
        "cubiomes_code": 25,  # MC_1_20
        "warning": None
    },

    # Bedrock 1.20.0-1.20.51 (Java 1.20-1.20.4)
    "1.20.0-51": {
        "cubiomes_code": 25,  # MC_1_20
        "warning": None
    },

    # Bedrock 1.19 (Java 1.19)
    "1.19": {
        "cubiomes_code": 24,  # MC_1_19
        "warning": None
    },

    # Bedrock 1.18 (Java 1.18)
    "1.18": {
        "cubiomes_code": 22,  # MC_1_18
        "warning": None
    }
}

# WinUI version selector display options (only show Bedrock versions)
WINUI_VERSION_OPTIONS = [
    # Bedrock options
    {"text_zh": "26.50", "text_en": "26.50", "data": "26.50", "type": "bedrock"},
    {"text_zh": "26.30-26.40", "text_en": "26.30-26.40", "data": "26.30-26.40", "type": "bedrock"},
    {"text_zh": "1.21.60-26.23", "text_en": "1.21.60-26.23", "data": "1.21.60-26.23", "type": "bedrock"},
    {"text_zh": "1.21.50", "text_en": "1.21.50", "data": "1.21.50", "type": "bedrock"},
    {"text_zh": "1.21-1.21.40", "text_en": "1.21-1.21.40", "data": "1.21-1.21.40", "type": "bedrock"},
    {"text_zh": "1.20.60-1.20.81", "text_en": "1.20.60-1.20.81", "data": "1.20.60-81", "type": "bedrock"},
    {"text_zh": "1.20.0-1.20.51", "text_en": "1.20.0-1.20.51", "data": "1.20.0-51", "type": "bedrock"},
    {"text_zh": "1.19", "text_en": "1.19", "data": "1.19", "type": "bedrock"},
    {"text_zh": "1.18", "text_en": "1.18", "data": "1.18", "type": "bedrock"},
]

# ==================== Low32 Version Tiers ====================

# Version tier selector for the low32 (structure) tab. Legacy tiers select
# version-specific structure parameters (1.16-1.17: village_116 /
# ocean_ruins_116 / shipwreck_116 / geode_117; 1.14-1.15 and 1.11-1.13
# additionally swap nether_complexes for fortress_114) and yield complete
# 32-bit seeds directly.
LOW32_VERSION_TIERS = {
    "1.16-1.17": (1.16, 1.17),
    "1.14-1.15": (1.14, 1.15),
    "1.11-1.13": (1.11, 1.13),
}

LOW32_VERSION_OPTIONS = [
    {"text_zh": "1.18+", "text_en": "1.18+", "data": "1.18+"},
    {"text_zh": "1.16-1.17", "text_en": "1.16-1.17", "data": "1.16-1.17"},
    {"text_zh": "1.14-1.15", "text_en": "1.14-1.15", "data": "1.14-1.15"},
    {"text_zh": "1.11-1.13", "text_en": "1.11-1.13", "data": "1.11-1.13"},
]

LOW32_VERSION_DEFAULT = "1.18+"

# Legacy-only structure names that map to their modern icon/color variants
LEGACY_STRUCTURE_ALIASES = {
    "village_116": "village",
    "ocean_ruins_116": "ocean_ruins",
    "shipwreck_116": "shipwreck",
    "geode_117": "amethyst_geode",
}

# Reverse mapping (modern -> legacy), for switching down to the 1.16-1.17 tier
MODERN_TO_LEGACY_ALIASES = {v: k for k, v in LEGACY_STRUCTURE_ALIASES.items()}

# Nether fortress variants: fortress_114 (1.11-1.15) and nether_complexes
# (1.16+) share the same display name, so tier switches swap them invisibly
FORTRESS_ALIASES_UP = {"fortress_114": "nether_complexes"}
FORTRESS_ALIASES_DOWN = {"nether_complexes": "fortress_114"}


def get_switch_aliases(version_key):
    """Aliases to apply to sample names when switching INTO version_key.

    Display names are identical so the swap is invisible to the user.
    """
    if version_key == "1.16-1.17":
        return {**MODERN_TO_LEGACY_ALIASES, **FORTRESS_ALIASES_UP}
    if version_key in ("1.14-1.15", "1.11-1.13"):
        # Village / ocean ruins / shipwreck use the same 1.16-1.17 parameters
        # since Bedrock 1.11 (village rework, Update Aquatic); no geodes yet
        aliases = {k: v for k, v in MODERN_TO_LEGACY_ALIASES.items() if k != "amethyst_geode"}
        aliases.update(FORTRESS_ALIASES_DOWN)
        return aliases
    return {**LEGACY_STRUCTURE_ALIASES, **FORTRESS_ALIASES_UP}


def structure_supported(cfg, version_key):
    """Check whether a structures.json entry applies to the given version tier.

    Entries carry optional min_mc/max_mc bounds; entries without bounds exist
    in all versions. Mirrors core.low32.filter_registry_by_version.
    """
    if cfg.get("rng_type") == "java_lcg":
        # Java LCG structures are high32-only (1.18+ tabs)
        return version_key not in LOW32_VERSION_TIERS
    if version_key in LOW32_VERSION_TIERS:
        lo, hi = LOW32_VERSION_TIERS[version_key]
        return (cfg.get("min_mc") is None or cfg.get("min_mc") <= hi) and \
               (cfg.get("max_mc") is None or cfg.get("max_mc") >= lo)
    return cfg.get("max_mc") is None or cfg.get("max_mc") >= 1.18

def get_cubiomes_version(bedrock_version_key):
    """Get cubiomes version code"""
    mapping = BEDROCK_VERSION_MAP.get(bedrock_version_key)
    if mapping:
        return mapping.get("cubiomes_code", 35)
    return 35  # Default to latest version (26.50)

def get_version_warning(version_key):
    """Get version warning message"""
    mapping = BEDROCK_VERSION_MAP.get(version_key)
    if mapping and mapping.get("warning"):
        return mapping["warning"]
    return None
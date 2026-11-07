# MCBEseedcracker (CLI)

English | [简体中文](README_CN.md)

Minecraft Bedrock Edition Seed Cracker - Cross-Platform Command Line Version (Windows / Linux / macOS)

> For Windows GUI version, see [gui](../gui/README.md)

---

## Directory Structure

```
MCBEseedcracker/
├── cli/                      # Command line frontends
│   ├── low32.py              # Low 32-bit CLI entry
│   ├── high32.py             # High 32-bit CLI entry
│   ├── config.json           # Configuration file (low32 and high32)
│   ├── found_seeds_low32.txt  # Low32 found seeds output (created at runtime)
│   └── found_seeds_high32.txt # High32 found seeds output (created at runtime)
└── core/                     # Cracking core
    ├── low32.py / high32.py  # Cracking logic
    ├── config_loader.py      # Configuration loader
    ├── native/               # Prebuilt native libraries (all platforms)
    │   ├── crack_low32_<os>_<arch>.so/.dll
    │   ├── crack_low32_opencl_<os>_<arch>.so/.dll
    │   ├── crack_high32_<os>_<arch>.so/.dll
    │   └── crack_low32.cl    # OpenCL kernel
    └── native_src/           # C sources + build scripts (compilation optional)
        ├── build.bat         # Windows build script
        ├── build.sh          # Linux / macOS build script
        └── cubiomes/         # Biome generation library
```

---

## Requirements

- **OS**: Windows 10+ / Linux (x86_64, aarch64) / macOS 10.15+
- **Python**: 3.6+
- **Toolchain** (only for optional compilation): MinGW-w64 GCC (Windows) or GCC/Clang (Linux/macOS); OpenCL SDK optional for GPU acceleration
- **Game Version**: 1.18/1.19/1.20/1.21/26.XX (sub-version support; legacy 1.11-1.17 also supported)

---

### Configuration File

The CLI version uses **`cli/config.json`** to manage all configuration parameters (both low32 and high32 cracking).

**The `cli/config.json` file will be automatically created on first run. Please edit it as needed.**

## Quick Start

### Low 32-bit Cracking

Run from the repository root:

```bash
python cli/low32.py                    # Full crack (0 - 2^32-1)
python cli/low32.py --test             # Test mode (0 - 100M)
python cli/low32.py --start 1000 --end 2000  # Custom range
python cli/low32.py --processes 8      # Specify process count (CPU mode)
```

**Found Seeds Output:**
All found seeds are automatically saved to `cli/found_seeds_low32.txt` with timestamps. The file is created at program start, and found seeds are appended in real time during cracking.

### Low 32-bit Command Line Arguments

| Argument      | Description                                                      |
| ------------- | ---------------------------------------------------------------- |
| `--start`     | Start low32 value (default: 0)                                   |
| `--end`       | End low32 value (default: 2^32-1)                                |
| `--test`      | Test mode (0 - 100M)                                             |
| `--cpu`       | Force CPU mode                                                   |
| `--gpu`       | Force GPU mode (auto-fallback to CPU if unavailable)             |
| `--processes` | Process count (CPU mode only, recommend not exceeding CPU cores) |

#### Low 32-bit Cracking Configuration

Edit the `low32` section in `config.json`:

```json
{
  "low32": {
    "test_mode": false,
    "start": 0,
    "end": 4294967295,
    "use_gpu": true,
    "auto_fallback": true,
    "seeds_per_thread": 256,
    "max_results": 10000,
    "processes": null,
    "targets": [
      { "structure": "swamp_hut", "x": 2136, "z": -1176 },
      { "structure": "jungle_temple", "x": -360, "z": -248 },
      { "structure": "desert_temple", "x": -936, "z": 4744 },
      { "structure": "ocean_monument", "x": 792, "z": -792 },
      { "structure": "end_city", "x": 1352, "z": -1208 }
    ]
  }
}
```

**Configuration Parameters:**

| Parameter          | Description                                       |
| ------------------ | ------------------------------------------------- |
| `test_mode`        | Test mode (false: normal, true: test mode)        |
| `start`            | Start low32 value (default: 0)                    |
| `end`              | End low32 value (default: 2^32-1)                 |
| `use_gpu`          | Enable/disable GPU acceleration (default: true)   |
| `auto_fallback`    | Auto-fallback to CPU if GPU fails (default: true) |
| `seeds_per_thread` | Seeds per GPU thread (auto-adjusted based on GPU) |
| `max_results`      | Maximum results to store (default: 10000)         |
| `processes`        | CPU process count (null: auto-detect all cores)   |
| `targets`          | Target structure list (recommended: 5 structures) |

#### Special Structure Generation & Cracking

Three structures do not use the region-grid scheme above: **Desert Well**, **Amethyst Geode** and **Abandoned Mineshaft**. They are generated per chunk with their own RNG derived from the world seed and chunk coordinates — and all of them depend only on the **low 32 bits** of the world seed (`setSeed` truncates to uint32), so they are checked directly in the low 32-bit phase.

All three first draw two values from the world seed itself:

```
a = temper(MT(world_seed) out0) >> 1,  b = temper(MT(world_seed) out1) >> 1
```

**Desert Well** (decoration RNG, salt -1160484816):

```
ds = ((cx*(a|1) + cz*(b|1)) ^ world_seed)
ds = ((ds>>2) + (ds<<6) + salt - 1640531527) ^ ds
MT(ds): nextInt(500)==0 required (1/500 chance);
        first nextInt(16) = dz, second nextInt(16) = dx
Well block position: (cx*16+dx, cz*16+dz)
```

**Amethyst Geode** (decoration RNG, salt 1974035328, 1.17+):

```
Same decoration seed as above; MT(ds): nextInt(rarity)==0 required
rarity = 24 for 1.18+, 53 for 1.17.x
Position fixed within the chunk: (cx*16+4, cz*16+4)
```

**Abandoned Mineshaft** (carver RNG):

```
carver = (cx*a) ^ (cz*b) ^ world_seed
MT(carver): skip 1 output; nextFloat() < 0.004 (~1/250 chance);
            nextInt(80) < max(|cx|, |cz|)
The anchor is the start-room chunk (the viewer icon sits at cx*16+8)
```

**How they are cracked**: during the low 32-bit enumeration (0 - 2³²-1), each candidate seed only needs the first two MT19937 outputs plus a few early values of the derived state. A partial state initialization (a few hundred steps instead of the full 624-word setup) makes these checks nearly as fast as ordinary structure checks. Mineshaft has the lowest per-sample hit rate (~1/250) but the long `nextInt(80)` range filter keeps false positives manageable.

---

#### Supported Structures

| Name                    | Description               | Spread Type               |
| ----------------------- | ------------------------- | ------------------------- |
| village                 | Village/Zombie Village    | triangular (4-chunk grid) |
| mansion                 | Woodland Mansion          | triangular                |
| end_city                | End City                  | triangular                |
| ocean_monument          | Ocean Monument            | triangular                |
| ancient_city            | Ancient City              | triangular (4-chunk grid) |
| buried_treasure         | Buried Treasure           | triangular                |
| pillager_outpost        | Pillager Outpost          | triangular (4-chunk grid) |
| ocean_ruins             | Ocean Ruins               | **linear**                |
| shipwreck               | Shipwreck                 | **linear**                |
| nether_complexes        | Nether Fortress/Bastion   | **linear**                |
| desert_temple           | Desert Temple             | **linear**                |
| igloo                   | Igloo                     | **linear** (4-chunk grid) |
| swamp_hut               | Witch Hut                 | **linear**                |
| jungle_temple           | Jungle Temple             | **linear**                |
| ruined_portal_overworld | Ruined Portal (Overworld) | **linear** (4-chunk grid) |
| ruined_portal_nether    | Ruined Portal (Nether)    | **linear** (4-chunk grid) |
| desert_well             | Desert Well               | **special**               |
| amethyst_geode          | Amethyst Geode            | **special**               |
| mineshaft               | Abandoned Mineshaft       | **special**               |

> **Tip**: Prioritize **linear** type structures (Desert Temple, Witch Hut, Jungle Temple, Shipwreck). Linear types require less computation and crack faster. Structures with complex generation rules (Village, Igloo, Ancient City, Pillager Outpost, Ruined Portal) may appear offset by one chunk in-game — the 4-chunk grid automatically handles this, so they are safe to use.
>
> **Why the 4-chunk grid**: These structures consist of building pieces spanning multiple chunks, so the position observed in-game may lie in a chunk adjacent to the true origin chunk (the chunk from which generation is seeded) — the origin chunk cannot be determined from the coordinates alone. For each input coordinate, the cracker automatically tests all 4 possible origin chunks (the input chunk plus its 3 neighbors); a match on any one counts as a valid sample.
>
> **Note**: Trail Ruins, Trial Chamber, and Abandoned Camp use the Java LCG random number generator and are used as optional acceleration in the **high 32-bit cracking** phase. They are listed in the [Java LCG Structures](#java-lcg-structures-optional-acceleration) section.
>
> **Special structures**: **Desert Well** and **Amethyst Geode** use the per-chunk decoration RNG; **Abandoned Mineshaft** uses the per-chunk carver RNG — all pure low 32-bit constraints, crackable directly in the low 32-bit phase. See [Special Structure Generation & Cracking](#special-structure-generation--cracking) for details.

> ⚠️ **About Buried Treasure**: Although the parameters are correct, due to extremely high generation density (spacing=4 chunks), using it alone tends to produce many candidate seeds. Testing with 4 buried treasure samples yielded 400 candidate seeds in the 0-10000 seed range. Recommended only as a supplement when other structure samples are insufficient, or for verification purposes.

**The input structure coordinates can be any position within the structure's locating chunk.**

#### Structure Chunk Location Method

- **Desert Temple**: Chunk containing the center position

  ![Desert Temple Chunk Location](assets/pics/desert_temple.png)

- **Ocean Monument**: Chunk containing the center position

  ![Ocean Monument Chunk Location](assets/pics/ocean_monument.png)

- **Swamp Hut**: Chunk where the structure covers the largest chunk area

  ![Swamp Hut Chunk Location](assets/pics/swamp_hut.png)

- **Jungle Temple**: Chunk where the structure covers the largest chunk area

  ![Jungle Temple Chunk Location](assets/pics/jungle_temple.png)

- **End City**: Chunk where the entrance shulker square structure covers the largest chunk area

  ![End City Chunk Location](assets/pics/end_city.png)

- **Shipwreck**: For a complete shipwreck, take the chunk containing the bow (the bow is the end that just touches a chunk boundary); for an incomplete shipwreck, take the chunk where the ship covers the largest chunk area

  Complete shipwreck:

  ![Complete Shipwreck Chunk Location](assets/pics/shipwreck_complete.png)

  Incomplete shipwreck:

  ![Incomplete Shipwreck Chunk Location](assets/pics/shipwreck_incomplete.png)

- **Ocean Ruins**: For a single ruin, take the chunk where it covers the largest chunk area; for a ruin group, take the chunk where the middle ruin covers the largest chunk area

  Single ocean ruin:

  ![Single Ocean Ruin Chunk Location](assets/pics/single_ocean_ruins.png)

  Ocean ruins group:

  ![Ocean Ruins Group Chunk Location](assets/pics/ocean_ruins_group.png)

- **Village**: Chunk containing the bell closest to the center of the whole building

  ![Village Chunk Location](assets/pics/village.png)

- **Igloo**: Chunk where the structure covers the largest chunk area

  ![Igloo Chunk Location](assets/pics/igloo.png)

- **Pillager Outpost**: Chunk where the tower structure covers the largest chunk area

  ![Pillager Outpost Chunk Location](assets/pics/pillager_outpost.png)

- **Woodland Mansion**: Chunk where the fence containing the "second-floor stairs" covers the largest area

  ![Woodland Mansion Chunk Location](assets/pics/mansion.png)

- **Ruined Portal**: Chunk where the structure covers the largest chunk area

  ![Ruined Portal Chunk Location](assets/pics/ruined_portal.png)

- **Ancient City**: The two chunks containing the reinforced deepslate portal

  ![Ancient City Chunk Location](assets/pics/ancient_city.png)

- **Desert Well**: Chunk where the structure covers the largest chunk area

  ![Desert Well Chunk Location](assets/pics/desert_well.png)

- **Amethyst Geode**: Chunk where the structure covers the largest chunk area

  ![Amethyst Geode Chunk Location](assets/pics/amethyst_geode.png)

- **Mineshaft**: (chunk location method to be added)

---


### High 32-bit Cracking

Run from the repository root:

```bash
python cli/high32.py                         # Full crack (0 ~ 2^32-1)
python cli/high32.py --test                  # Test mode (0 ~ 100M)
python cli/high32.py --low32 1818588773      # Specify low32 value
python cli/high32.py --start 0 --end 1000000000  # Custom range
python cli/high32.py --processes 16          # Specify process count (max 16)
python cli/high32.py --lcg-structure trail_ruins:123:456 --lcg-structure trial_chamber:-200:300  # Java LCG structure mode
```

**[Java LCG Structure Mode](#java-lcg-structures-optional-acceleration) (Recommended):**
Adding one or more `--lcg-structure` arguments (format: `name:x:z`, supported names: `trail_ruins` / `trial_chamber` / `abandoned_camp`) switches to a two-stage mode: Stage 1 derives bits 32-47 directly from the structures; Stage 2 iterates bits 48-63 within your search range and verifies biome samples. Just 1-2 structures suffice — dramatically faster than pure brute force. See [Java LCG Structures](#java-lcg-structures-optional-acceleration).

**Phase 3 Progress Output Example:**

```
  [#-----------------------------] 4.4% | Candidate 24/541 | 98,453/s | ETA: 8.2min | Found: 0
  [#-----------------------------] 4.6% | Candidate 25/541 | 101,372/s | ETA: 7.9min | Found: 0
  [#-----------------------------] 4.8% | Candidate 26/541 | 103,914/s | ETA: 7.7min | Found: 0
```

**Found Seeds Output:**
All found seeds are automatically saved to `cli/found_seeds_high32.txt` with timestamps and detailed information. This file is created/cleared at program start, ensuring you never miss any found seeds even with verbose progress output.

---

### High 32-bit Command Line Arguments

| Argument          | Description                                                                                                                                          |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `--start`         | Start high32 value (default: 0)                                                                                                                      |
| `--end`           | End high32 value (default: 2^32-1)                                                                                                                   |
| `--test`          | Test mode (0 - 100M)                                                                                                                                 |
| `--low32`         | Low 32-bit value                                                                                                                                     |
| `--processes`     | Number of processes (default: CPU cores)                                                                                                             |
| `--lcg-structure` | [Java LCG structure](#java-lcg-structures-optional-acceleration), format `name:x:z`, repeatable (`trail_ruins` / `trial_chamber` / `abandoned_camp`) |

#### High 32-bit Cracking Configuration

Edit the `high32` section in `config.json`:

```json
{
  "high32": {
    "test_mode": false,
    "start": 0,
    "end": 4294967295,
    "low32": 1818588773,
    "mc_version": "26.50",
    "processes": null,
    "samples": [
      { "x": -270, "z": 470, "y": 200, "biome_id": 186 },
      { "x": -1922, "z": 1231, "y": 200, "biome_id": 185 },
      { "x": -4706, "z": 3302, "y": 200, "biome_id": 132 },
      { "x": -935, "z": 2592, "y": 200, "biome_id": 5 },
      { "x": -2697, "z": 1363, "y": 200, "biome_id": 4 }
    ],
    "lcg_structures": [{ "type": "trial_chamber", "x": 633, "z": 311 }]
  }
}
```

**Configuration Parameters:**

| Parameter        | Description                                                                                                                 |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `test_mode`      | Test mode (false: normal, true: test mode)                                                                                  |
| `start`          | Start high32 value (default: 0)                                                                                             |
| `end`            | End high32 value (default: 2^32-1)                                                                                          |
| `low32`          | Low 32-bit value (cracked from low32)                                                                                       |
| `mc_version`     | MC version string (see version mapping table below)                                                                         |
| `processes`      | Process count (null: auto-detect, max 16)                                                                                   |
| `samples`        | Biome sample list (recommended: 5 samples)                                                                                  |
| `lcg_structures` | Optional Java LCG structure list for two-stage mode (see [Java LCG Structures](#java-lcg-structures-optional-acceleration)) |

**Biome Sample Format:**

Each sample contains the following fields:

- `x`, `z`, `y`: Coordinates (Y>=200 recommended to avoid underground biomes)
- `biome_id`: Biome ID (see biome ID reference table below)

> **Note**: The `name` field has been removed. The program automatically identifies biome names based on `biome_id`.

> **Note**:
>
> - Sample format: `(x, z, y, biome_id)`
> - Surface sampling recommended `Y>=200`, avoid underground biome interference
> - Cave biomes (e.g., Sulfur Caves) require low Y coordinates (`Y≤60`)
> - High 32-bit cracker only supports CPU mode (multiprocessing), no GPU acceleration

### Estimated Candidate Count Hint

Before the full scan, the program runs a quick sampling pre-check to estimate the real candidate count over your entire search range:

- **Low 32-bit cracking**: samples 2^24 seeds (GPU ~0.1s, CPU ~1.4s)
- **High 32-bit cracking (biome-only mode)**: samples 2^17 seeds (~0.3s)
- **High 32-bit cracking (Java LCG mode)**: skipped — Stage 1 of the two-stage mode already reports the exact candidate count

The estimate is shown as one of four hints:

| Hint | Meaning | Suggestion |
| --- | --- | --- |
| Estimated ~0: samples are fine, expect only 0-1 candidates | Normal behavior for strict samples | Just wait for results |
| Estimated ~0: some sample(s) matched 0/100000 (possibly invalid) | A sample matched 0 of 100000 test seeds | Check sample coordinates/types |
| Estimated far more than 10000 (sampling saturated) | Too few structures/samples; many false positives expected | Add more structure/biome samples |
| Estimated ≈ N | Normal estimate | Add more samples if N is large |
---

## Java LCG Structures (Optional Acceleration)

Three structures use the Java LCG random number generator in Bedrock Edition (instead of the standard MT19937): **Trail Ruins**, **Trial Chamber**, and **Abandoned Camp**.

When added in the high 32-bit cracking stage, these structures enable a two-stage mode:

1. **Stage 1 (bits 32-47)**: Java LCG structure positions directly constrain the seed's bits 32-47. Each structure reduces the candidates by a factor of ~65536; **just 1-2 structures suffice**.
2. **Stage 2 (bits 48-63)**: For each surviving candidate, the cracker iterates bits 48-63 (at most 65536 candidates) and verifies biome samples within your search range.

This is dramatically faster than the default full brute force over bits 32-47.

| Name          | Description               | Spread Type |
| ------------- | ------------------------- | ----------- |
| trail_ruins   | Trail Ruins               | linear      |
| trial_chamber | Trial Chamber             | linear      |
| abandoned_camp| Abandoned Camp            | linear      |

**Chunk Location Method:**

Same as regular structures, enter a position within the chunk where the structure is located (see [Structure Chunk Location Method](#structure-chunk-location-method)). The specific chunk determination methods:

- **Trail Ruins**: Chunk where the exposed surface part covers the largest chunk area

  ![Trail Ruins Chunk Location](assets/pics/trail_ruins.png)

- **Trial Chamber**: Chunk containing either of the following two types of spots

  Spot type 1:

  ![Trial Chamber Spot 1 Chunk Location](assets/pics/trial_chamber_1.png)

  Spot type 2:

  ![Trial Chamber Spot 2 Chunk Location](assets/pics/trial_chamber_2.png)

- **Abandoned Camp**: Chunk where the structure covers the largest chunk area

  ![Abandoned Camp Chunk Location](assets/pics/abandoned_camp.png)

---

#### Version Mapping

| Bedrock Version     | Corresponding Java Version | Supported Biomes                                |
| ------------------- | -------------------------- | ----------------------------------------------- |
| **26.50**           | Java 26.3 (MC_26_3)        | ✅ Dappled Forest (new biome)                   |
| **26.30-26.40**          | Java 26.2 (Chaos Cubed)    | ✅ Sulfur Caves (new cave biome)                |
| **1.21.60-26.23**   | Java 1.21.5-26.1           | ✅ Pale Garden (expanded range)                 |
| **1.21.50**         | Java 1.21.4 (Winter Drop)  | ✅ Pale Garden (smaller range)                  |
| **1.21-1.21.40**    | Java 1.21.3                | ❌ No Pale Garden                               |
| **1.20.60-1.20.81** | Java 1.20                  | ✅ Cherry Grove                                 |
| **1.20.0-1.20.51**  | Java 1.20                  | ✅ Cherry Grove                                 |
| **1.19**            | Java 1.19                  | ✅ Deep Dark, Mangrove Swamp                    |
| **1.18**            | Java 1.18                  | ✅ Dripstone Caves, Lush Caves, Mountain biomes |

#### Pale Garden Version Differences

⚠️ **Important**: Pale Garden generation range differs between versions:

| MC Version        | Pale Garden Generation                    |
| ----------------- | ----------------------------------------- |
| **1.21-1.21.40**  | ❌ Doesn't exist, position is Dark Forest |
| **1.21.50**       | ⚠️ Exists but smaller range               |
| **1.21.60-26.23** | ✅ Expanded generation range              |

**Latest version (Bedrock 26.50)**:

- Corresponds to Java 26.3
- New biome: Dappled Forest (ID: 188)
- Recommended: Use surface biomes for cracking (rarity data available)

**Version 26.30-26.40**:

- Corresponds to Java 26.2 (Chaos Cubed Drop)
- New biome: Sulfur Caves (ID: 187)
- Requires low Y coordinate (Y≤60) for cave biome cracking

**Version 1.21.60-26.23**:

- Corresponds to Java 1.21.5-26.1
- Pale Garden has expanded generation range (weirdness threshold lowered)
- Best for Pale Garden-based cracking
- Rarity: ~0.12% (increased from 1.21.50's ~0.08%)

**If using 1.21.50**:

- Pale Garden exists but with smaller generation range
- If cracking fails, recommend using Dark Forest (roofed_forest, ID: 29)

#### Bedrock vs Java Differences

Even with same version number, Java and Bedrock have biome generation differences:

- **Y-axis Biome Changes**: Java biomes change significantly on Y-axis, Bedrock is more stable
- **Biome Boundaries**: Biome boundary positions may differ slightly between versions
- **New Version Differences**: Bedrock 1.26.x has minor differences from Java 1.21 biome algorithms

#### ⚠️ Biome Sample Selection Tips

- **Choose coordinates at biome centers**, at least 3 blocks away from biome boundaries
- **Avoid sampling near biome boundaries**
- If cracking fails, try different coordinates within the same biome

#### Important Limitation

**High 32-bit cracking is based on cubiomes library, integrated with MC 26.3 support from SeedMapper.**

| cubiomes Info  | Details                                    |
| -------------- | ------------------------------------------ |
| Latest Version | 4.1.2 (fork with MC 26.3 support)          |
| Last Update    | July 2026 (integrated SeedMapper btree262) |
| Max Supported  | Java 26.3 (Bedrock 26.50)                  |

**cubiomes Update Status:**

- Official cubiomes stopped updating after November 2024
- Integrated SeedMapper's cubiomes fork for 1.21.5+ and 26.3+ support
- Supports Pale Garden (1.21.50+), Sulfur Caves (26.30-26.40), and Dappled Forest (26.50)

### Automatic Rarity Sorting

The program automatically sorts samples by biome rarity, checking the rarest biomes first. If the first sample doesn't match, it immediately skips the current seed, greatly improving efficiency:

```
[*] Biome samples (sorted by rarity, rarest first):
    1. (-270, 470, Y=200) -> pale_garden (ID: 186, 0.1210%)
    2. (-1922, 1231, Y=200) -> cherry_grove (ID: 185, 0.2950%)
    3. (-4706, 3302, Y=200) -> flower_forest (ID: 132, 0.6940%)
    ...
```

**Note**: When the search range size (`end - start`) is less than 100,000, strictness testing is skipped automatically and biome samples are checked in their original order.

#### Overworld Biome ID Reference (1.21.60-26.50)

| Biome                    | ID  | Rarity | Biome                 | ID  | Rarity |
| ------------------------ | --- | ------ | --------------------- | --- | ------ |
| extreme_hills_mutated    | 131 | 0.10%  | stony_peaks           | 182 | 0.10%  |
| pale_garden              | 186 | 0.12%  | mushroom_island       | 14  | 0.14%  |
| frozen_peaks             | 181 | 0.16%  | jagged_peaks          | 180 | 0.18%  |
| extreme_hills_plus_trees | 34  | 0.19%  | savanna_mutated       | 163 | 0.21%  |
| ice_spikes               | 140 | 0.24%  | extreme_hills         | 3   | 0.26%  |
| cherry_grove             | 185 | 0.29%  | mesa_bryce            | 165 | 0.33%  |
| cold_beach               | 26  | 0.36%  | snowy_slopes          | 179 | 0.39%  |
| savanna_plateau          | 36  | 0.40%  | dappled_forest        | 188 | 0.45%  |
| mangrove_swamp           | 184 | 0.51%  | mesa_plateau_stone    | 38  | 0.62%  |
| bamboo_jungle            | 168 | 0.64%  | sunflower_plains      | 129 | 0.67%  |
| mega_taiga               | 32  | 0.69%  | flower_forest         | 132 | 0.69%  |
| redwood_taiga_mutated    | 160 | 0.71%  | grove                 | 178 | 0.72%  |
| frozen_river             | 11  | 0.83%  | mesa                  | 37  | 0.89%  |
| swamp                    | 6   | 0.98%  | meadow                | 177 | 1.16%  |
| stone_beach              | 25  | 1.17%  | deep_frozen_ocean     | 50  | 1.25%  |
| jungle_edge              | 23  | 1.38%  | roofed_forest         | 29  | 1.84%  |
| jungle                   | 21  | 2.04%  | warm_ocean            | 44  | 2.13%  |
| birch_forest_mutated     | 155 | 2.15%  | frozen_ocean          | 10  | 2.26%  |
| birch_forest             | 27  | 2.29%  | desert                | 2   | 2.33%  |
| deep_lukewarm_ocean      | 48  | 2.37%  | cold_taiga            | 30  | 2.40%  |
| deep_cold_ocean          | 49  | 2.42%  | beach                 | 16  | 2.45%  |
| ice_plains               | 12  | 2.78%  | taiga                 | 5   | 3.40%  |
| deep_ocean               | 24  | 3.60%  | savanna               | 35  | 3.91%  |
| lukewarm_ocean           | 45  | 4.55%  | cold_ocean            | 46  | 4.59%  |
| river                    | 7   | 6.22%  | ocean                 | 0   | 6.87%  |
| plains                   | 1   | 10.69% | forest                | 4   | 12.31% |
| dripstone_caves          | 174 | -      | lush_caves            | 175 | -      |
| deep_dark                | 183 | -      | sulfur_caves          | 187 | -      |

> **Note**: Rarity based on surface Y=200 sampling. Underground biomes (dripstone_caves, lush_caves, deep_dark, sulfur_caves) are not included in rarity sorting, default rarity is 1.

> **Note**: Sulfur Caves (ID: 187) is now supported for cracking. Use low Y coordinate (Y≤60) for accurate detection. Cave biomes are not recommended for primary cracking due to lack of rarity data.

> **Note**: Biome names on ChunkBase and similar sites follow Java Edition naming, which differs from Bedrock. For example: Java's `stony_shore` is `stone_beach` in Bedrock, Java's `dark_forest` is `roofed_forest` in Bedrock. Please note the distinction when verifying.

---

## Building (Optional)

Prebuilt per-platform libraries are included in the repo (`crack_low32_linux_x86_64.so`, `crack_low32_macos_arm64.so`, `crack_low32_win_x86_64.dll`, etc.), so you can run directly after cloning. To build the libraries yourself instead, use the script for your platform.

### Windows (build.bat)

```bat
:: Requires MinGW-w64 GCC on PATH
cd core
build.bat
:: Generates native\crack_low32_win_x86_64.dll, native\crack_high32_win_x86_64.dll
:: and (if an OpenCL SDK is found) native\crack_low32_opencl_win_x86_64.dll
```

**GPU build on Windows**: an OpenCL SDK is auto-detected from NVIDIA CUDA Toolkit / AMD APP SDK / Intel OpenCL SDK. The OpenCL runtime (`OpenCL.dll`) itself ships with GPU drivers.

### Linux / macOS (build.sh)

```bash
# Build
cd core
chmod +x build.sh
./build.sh
```

**GPU version (OpenCL):**

- **Ubuntu/Debian**: `sudo apt install -y ocl-icd-opencl-dev ocl-icd-libopencl1`
- **Fedora/RHEL**: `sudo dnf install -y ocl-icd-devel`
- **Arch Linux**: `sudo pacman -S ocl-icd`
- **macOS**: OpenCL ships with the system SDK; no extra packages needed

**NVIDIA GPU users (Linux):**

```bash
# Ensure NVIDIA driver is installed
nvidia-smi  # Check GPU status

# If OpenCL is not detected, manually configure:
sudo mkdir -p /etc/OpenCL/vendors
echo "libnvidia-opencl.so.1" | sudo tee /etc/OpenCL/vendors/nvidia.icd
```

Then rebuild:

```bash
./build.sh
# Should see: [OK] crack_low32_opencl_<os>_<arch>.so created
```

**macOS notes**:

- Apple Silicon (M1/M2/...): the build script automatically uses `-mcpu=native` instead of `-march=native`
- OpenCL is deprecated on macOS but still functional; performance on Apple Silicon GPUs is lower than on discrete GPUs

---

## Performance Reference

Test Environment: Intel Xeon Gold 6330 (112 cores) + NVIDIA RTX 3090

| Cracker     | Mode | Speed   | Est. Time (2^32) | Notes               |
| ----------- | ---- | ------- | ---------------- | ------------------- |
| Low 32-bit  | GPU  | ~156M/s | **~30 seconds**  | RTX 3090 OpenCL     |
| Low 32-bit  | CPU  | ~12M/s  | ~6 minutes       | 112 cores parallel  |
| High 32-bit | CPU  | ~432K/s | ~2.5 hours       | 16 processes (auto) |
| High 32-bit | Java LCG | ~98K/s | ~8 min (2^16) | just 1-2 structures; biome verification reduced to ≤ 2^16 candidates |

**Notes**:

- Low 32-bit cracker supports OpenCL GPU acceleration (NVIDIA/AMD/Intel)
- Old GPUs (compute units < 10) automatically use CPU mode for stability
- High 32-bit cracking does not support GPU acceleration due to algorithm complexity, but can be dramatically accelerated by the optional Java LCG structure mode: just 1-2 structures (see [Java LCG Structures](#java-lcg-structures-optional-acceleration))

---

## FAQ

### Low 32-bit cracking failed

**Possible causes:**

1. **Incorrect structure coordinates** - Coordinates are wrong, or chunk location method is incorrect
2. **Insufficient structures** - Too few structures will result in too many candidate seeds, recommend at least 5 different structure types
3. **Poor structure type selection** - Linear structures are faster (less computation):
   - Recommended: Desert Temple, Witch Hut, Jungle Temple, Shipwreck, Ocean Monument, End City
   - Complex structures (Village, Igloo, Pillager Outpost, Ruined Portal) also work
4. **Version incompatibility** - If the target world was generated in an older version (pre-1.18), structure positions may differ from current version

**Solutions:**

- Verify coordinates are correct
- Add more structures
- Change structure types
- Confirm the target world's generation version

### High 32-bit cracking failed

**Possible causes:**

1. **Version mismatch** - Biome samples' game version doesn't match the actual generation version
2. **Incorrect low 32-bit value** - Low 32-bit cracking result is wrong
3. **Incorrect biome samples** - Coordinates or biome IDs are wrong
4. **Improper sampling height** - Recommend Y >= 200 to avoid underground biome interference (some underground biomes can extend above Y=150)
5. **Insufficient biome samples** - Recommend at least 5 samples
6. **Poor sample selection** - Should choose rare biomes (like Cherry Grove), avoid common biomes (like Plains, Ocean)

**Solutions:**

- Confirm low 32-bit value is correct
- Verify biome sample coordinates and IDs
- Increase sampling height
- Choose rare biomes as samples

### Cracking takes too long

**Low 32-bit cracking:** Normally about 20-30 minutes (4-core CPU)

**High 32-bit cracking (biome-only mode):** Normally about 10-20 hours (4-core CPU)

**High 32-bit cracking ([Java LCG mode](#java-lcg-structures-optional-acceleration)):** Phase 2 (bits 32-47) takes seconds; Phase 3 biome verification only runs on surviving candidates, usually finishing within minutes

If significantly longer:

- Check CPU usage to confirm multi-threading is working
- Reduce biome sample count (but will lower accuracy)
- Use `--test` parameter for small range testing first

---

## Verify Seed

After cracking, verify the seed on [ChunkBase](https://www.chunkbase.com/apps/seed-map).

---

## Related Links & References

- [Windows GUI Version](../gui/README.md)
- [Command Line Version](README.md)
- [cubiomes](https://github.com/Cubitect/cubiomes) - Minecraft biome generation simulation library, used for biome calculation in high 32-bit cracking; integrated [SeedMapper's fork](https://github.com/xpple/SeedMapper) for 1.21.5+ and 26.2+ biome generation support
- [Mersenne Twister (MT19937)](https://en.wikipedia.org/wiki/Mersenne_Twister) - Random number generator used in low 32-bit cracking for structure offset calculation

---

## License

This project is for learning and research purposes only.

# MCBEseedcracker

English | [简体中文](README_CN.md)

Minecraft Bedrock Edition Seed Research Tool (Windows / Linux / macOS)

> **Disclaimer**: This tool is designed for Minecraft Bedrock Edition seed cracking. It helps players find world seeds through structure coordinates and biome samples. This tool is for educational and research purposes only, and should not be used for cheating on multiplayer servers or exploiting game mechanics. Similar open-source projects exist on GitHub:
>
> - [cubiomes](https://github.com/Cubitect/cubiomes) - Minecraft biome generation simulation library
> - [SeedcrackerX](https://github.com/19MisterX98/SeedcrackerX) - Java Edition seed finder
>
> **Project Status**: Nearly complete, currently in testing phase, available for use.Please report any issues.

---

## Features

Crack Minecraft Bedrock Edition world seeds through structure coordinates and biome samples.

---

## Requirements

- **OS**: Windows 10+ (GUI); Windows 10+ / Linux (x86_64, aarch64) / macOS 10.15+ (Command Line)
- **Game Version**: 1.18/1.19/1.20/1.21/26.XX (legacy versions 1.11-1.17 are also supported)

> **Version Notes**:
>
> - **Low 32-bit cracking (structure locating)**: No version compatibility issues. The structure generation algorithm's dependency on the low 32 bits is stable.
> - **High 32-bit cracking (biomes)**: Version compatibility has been handled (based on cubiomes library). Please report any issues.
> - **Legacy versions (1.11-1.17)**: Supported for structure cracking. Each version tier (1.16-1.17 / 1.14-1.15 / 1.11-1.13) uses its own structure parameter set, selected automatically once you pick the game version. The parameters described in the principles section apply to 1.18+.

---

## Quick Start

| Platform                    | Version      | Interface | Usage                              |
| --------------------------- | ------------ | --------- | ---------------------------------- |
| **Windows**                 | GUI Version  | GUI       | Run from source, see details below |
| **Windows / Linux / macOS** | Command Line | Terminal  | Edit config files then run         |

### Windows Users (Recommended)

**Windows GUI Version** - no command line or code editing needed!

See [gui/README.md](gui/README.md) for details.

**Features:**

- ✅ Graphical interface - no coding required
- ✅ Low 32-bit & High 32-bit cracking
- ✅ Progress save/restore
- ✅ Chinese/English support
- ✅ MC 1.11-1.21/26.XX version support

### Command Line Users (Windows / Linux / macOS)

Use the cross-platform command line version. See [cli/README.md](cli/README.md) for details.

---

## Directory Structure

```
MCBEseedcracker/
├── core/                     # Shared core: cracking logic + native libraries
│   ├── low32.py              # Low 32-bit cracking logic
│   ├── high32.py             # High 32-bit cracking logic
│   ├── reporter.py           # Progress/result callback interface
│   ├── config_loader.py      # Configuration loader
│   ├── check_cpu.py          # CPU/OpenCL capability detection
│   ├── data/                 # structures.json / biomes.json
│   ├── native/               # Prebuilt native libraries (Windows / Linux / macOS)
│   └── native_src/           # C sources + build scripts (compilation optional)
│       ├── build.bat         # Windows build script
│       ├── build.sh          # Linux / macOS build script
│       ├── crack_low32.c     # Low 32-bit CPU source
│       ├── crack_low32_opencl.c  # Low 32-bit GPU source
│       ├── crack_low32.cl    # OpenCL kernel
│       ├── crack_high32.c    # High 32-bit source
│       └── cubiomes/         # Biome generation library
├── cli/                      # Command line frontends (Windows / Linux / macOS)
│   ├── low32.py              # Low 32-bit CLI entry
│   ├── high32.py             # High 32-bit CLI entry
│   └── config.json           # Configuration file (low32 and high32)
└── gui/                      # Windows GUI (PyQt5)
    ├── main.py               # Application entry point
    ├── ui/                   # UI source code
    ├── build.bat             # PyInstaller packaging script
    └── build.spec            # PyInstaller spec
```

---

## Principles

### Low 32-bit Cracking Principle

Minecraft Bedrock Edition uses a 64-bit integer as the world seed. When generating structures, the system calculates a "region seed" based on region coordinates and the seed, then uses the MT19937 random number generator to determine the structure's offset position within the region.

#### Region Seed Calculation Formula

```
Region coords: rx = chunk_x / spacing, rz = chunk_z / spacing
Region seed: r_base = (rx × 2570712328 + rz × 4048968661 + salt) & 0xFFFFFFFF
Actual seed: r_seed = world_seed_low32 + r_base
```

Where `salt` is a structure-specific constant (1.18+ values; older versions use different constants), for example:

- Desert Temple: 14357617
- Ocean Monument: 10387313
- Shipwreck: 165745295

#### Structure Generation Parameters

Each structure has two key parameters (1.18+; older versions use different values, selected automatically by game version):

- **spacing (region size)**: The side length of the structure generation region, measured in chunks. The world is divided into `spacing × spacing` region grids, with at most one structure per region.
- **separation (minimum distance)**: The minimum distance between structures, measured in chunks. This determines the possible offset range within a region.

Offset range: `offset_range = spacing - separation`

For example, Desert Temple has `spacing=32`, `separation=8`, so the offset range is `32-8=24` chunks.

#### Structure Offset Calculation

Using MT19937 to generate random numbers, calculate offsets based on distribution type (1.18+):

- **Linear mode**: `offset_x = temper(mt[0]) % offset_range`
- **Triangular mode**: `offset_x = (temper(mt[0]) % range + temper(mt[1]) % range) / 2`

#### Cracking Method

Iterate through all possible low 32-bit values (0 - 2³²-1, about 4.3 billion). For each candidate:

1. Calculate region seed `r_seed = w + r_base`
2. Initialize MT19937 and generate offset values
3. Check if offsets match actual structure positions

Multiple structures matching simultaneously can significantly narrow down candidates, typically completing within half an hour.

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


### High 32-bit Cracking Principle

After determining the low 32 bits, the high 32 bits are still needed to get the complete seed. Biome generation depends on the complete 64-bit seed, calculating biome type at each coordinate through multi-layer noise functions.

#### Why Use cubiomes Library

This project uses the [cubiomes](https://github.com/Cubitect/cubiomes) library for biome calculation. This is a C library specifically designed to simulate Minecraft Java Edition biome generation.

Starting from version 1.18, Minecraft Java and Bedrock Edition terrain generation algorithms are completely unified, using the same noise functions, climate parameter systems (temperature, humidity, continentalness, erosion, depth, weirdness), and Voronoi coordinate perturbation mapping. Therefore, the cubiomes library can be directly used to calculate Bedrock biomes without reimplementing complex noise generation algorithms.

#### Biome Generation Process (1.18+)

1. **Seed Initialization**: Initialize noise parameters using Xoroshiro RNG
2. **Climate Parameter Calculation**: Calculate 6 climate parameters
   - Temperature
   - Humidity
   - Continentalness
   - Erosion
   - Depth
   - Weirdness
3. **Noise Sampling**: Each parameter uses DoublePerlinNoise (multi-layer Perlin noise overlay)
4. **Biome Mapping**: Determine biome type based on climate parameter combinations

#### Voronoi Coordinate Mapping

Biome noise is calculated at 1:4 scale (one sample point per 4x4 block area). To get the biome at a specific 1:1 block coordinate, Voronoi perturbation must be applied for coordinate mapping:

```
sha256_hash = SHA256(seed)
voronoi_offset = voronoiAccess3D(sha256_hash, x, y, z)
actual_sample_coord = (x + voronoi_x, y + voronoi_y, z + voronoi_z)
```

This is the standard algorithm used in Java and Bedrock 1.18+.

#### Cracking Method

Iterate through all possible high 32-bit values (0 - 2³²-1). For each candidate seed:

1. Calculate complete 64-bit seed: `seed = (high32 << 32) | low32`
2. Initialize noise generator
3. Calculate biome ID for each sample coordinate
4. Compare with actual collected biome samples

Due to the need for complete traversal and complex biome calculations, it takes a long time, usually several hours.

**Alternative: [Java LCG structure mode](#java-lcg-structures-optional-acceleration) (recommended)**

If [Java LCG structure](#java-lcg-structures-optional-acceleration) coordinates are provided (Trail Ruins, Trial Chamber, Abandoned Camp), cracking switches to a two-phase mode:

1. **Phase 2**: Brute-force bits 32-47 (65536 candidates) using [Java LCG structure](#java-lcg-structures-optional-acceleration) position constraints
2. **Phase 3**: Verify bits 48-63 with biome samples, only on candidates surviving Phase 2

With just 1-2 [Java LCG structure](#java-lcg-structures-optional-acceleration) samples, cracking time drops from hours to minutes. See [Java LCG Structures](#java-lcg-structures-optional-acceleration) for details.

## Java LCG Structures (Optional Acceleration)

Three structures use the Java LCG random number generator in Bedrock Edition (instead of the standard MT19937): **Trail Ruins**, **Trial Chamber**, and **Abandoned Camp**. See [Java LCG Cracking Principle](#java-lcg-cracking-principle) for how these structures accelerate the cracking.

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

## Java LCG Cracking Principle

These structures use the Java edition `Random` LCG: `s ← s × 0x5DEECE66D + 0xB (mod 2⁴⁸)`.

1. For each candidate 48-bit value, compute the region constant: `r_const = (rx × 341873128712 + rz × 132897987541 + salt) mod 2⁴⁸`
2. `region_seed = (candidate48 + r_const) mod 2⁴⁸`
3. `s = region_seed ⊕ 0x5DEECE66D`, then iterate the LCG twice; each time take `(s >> 17) mod chunk_range` to get the chunk offsets `ox`, `oz` (`chunk_range = spacing - separation`)
4. Compare the computed offsets against the actual positions; just 1-2 structures suffice, leaving only bits 48-63 for biome verification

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

## Complete Workflow

### Windows (GUI)

1. Run the GUI application (see [gui/README.md](gui/README.md))
2. Add structures → Start Low 32-bit cracking
3. Add biomes → Start High 32-bit cracking
4. Verify seed on [ChunkBase](https://www.chunkbase.com/apps/seed-map)

### Command Line (Windows / Linux / macOS)

1. Edit `cli/config.json` configuration file (see [cli/README.md](cli/README.md))
2. Run cracking programs
3. Verify seed on [ChunkBase](https://www.chunkbase.com/apps/seed-map)

---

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

## Related Links & References

- [Windows GUI Version](gui/README.md)
- [Command Line Version](cli/README.md)
- [cubiomes](https://github.com/Cubitect/cubiomes) - Minecraft biome generation simulation library, used for biome calculation in high 32-bit cracking; integrated [SeedMapper's fork](https://github.com/xpple/SeedMapper) for 1.21.5+ and 26.2+ biome generation support
- [Mersenne Twister (MT19937)](https://en.wikipedia.org/wiki/Mersenne_Twister) - Random number generator used in low 32-bit cracking for structure offset calculation

---

## License

This project is for learning and research purposes only.

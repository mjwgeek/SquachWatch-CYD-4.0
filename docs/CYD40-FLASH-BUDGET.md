# CYD40 flash budget and upstream merge checklist

The Hosyond 4.0-inch CYD40 has 4 MiB flash, with two fixed 0x1e0000 (1,966,080-byte) app slots. Keep NVS at 0x9000 and OTA data at 0xe000. Do not enlarge the slots or relax image-size checks to make an upstream merge pass.

## v1.51.0 / fork v2.0.17 regression (November 2026)

| Test | Standard image | Fast image |
| --- | ---: | ---: |
| Initial upstream merge | 1,970,768 | 1,970,800 |
| 08db511: compact seasonal graphics | 1,967,344 | 1,967,376 |
| 91fe897: mascot refactor | No image; linker size gate failed | No image; linker size gate failed |
| 7d8a4fc: compact starfield props | 1,968,816 | 1,968,848 |
| 3b0bc5b: revert mascot refactor | CI pass reported by maintainer; exact size pending independent log verification | Same |

Do not reintroduce the shared noinline scaledPixel() helper or the combined inked() loop from 91fe897 without measured evidence that both full firmware images shrink. The compiler changed the mascot inlining layout and the combined changes grew the final image despite a 4,754-byte reduction in the linked starfield function. 3b0bc5b restores src/squachy.cpp byte-for-byte to its state in 08db511, while preserving the compact aquarium, seasonal and starfield changes. Keep the interactive eyeball and all background options.

CI reports: [Build 2](https://github.com/mjwgeek/SquachWatch-CYD-4.0/actions/runs/45926015557), [Build 3](https://github.com/mjwgeek/SquachWatch-CYD-4.0/actions/runs/46170193955), [Build 4](https://github.com/mjwgeek/SquachWatch-CYD-4.0/actions/runs/46172588903).

## Merge and release checklist

- Compare against last working CYD40 source, retaining the custom display, touch, battery, audio, signing key, OTA implementation, partition table and fork flasher.
- Build both cyd40 and cyd40-fast with the intended version and pinned platform. Compare actual firmware.bin sizes, not just PlatformIO percentages or selected ELF symbols.
- Record the exact remaining bytes for both. Target 10–20 KiB margin when feasible; the hard gate remains the real slot size.
- Keep the previous signed site/recovery artifacts and publish test images from a pinned passing commit using the existing fork signing key. Fail closed on size, partition or key mismatch.
- Verify Wi-Fi OTA, reboot, settings retention, touch/rotation, audio, detections, Christmas effects, snowfall and Yeti interactions, starfield objects and eyeball catching, mascot outfits and aquarium.
- Keep master unchanged until the physical-board test is confirmed. Promote only the reviewed source and verify the production publishing run. Never mark a hardware check passed merely because compilation succeeded.

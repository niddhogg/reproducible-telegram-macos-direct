# Telegram for Mac 13.3.0 (download from Telegram's site), rebuilt from public source plus six reconstructed core files

Telegram for Mac 13.3.0 (283611) as Telegram distributes it from its own site (the Stable channel, signed with Telegram's
Developer ID, updated by Sparkle), rebuilt from Telegram's public source plus six core files that are not in the public
source and that we wrote until they compiled to the shipped machine code (see "What a MATCH proves"), until every code
page of every executable is identical to Telegram's download; headers differ only in the signature size fields and
SharedCore's LC_UUID. Two caveats follow below.

Not affiliated with Telegram or Apple.

| | Result |
|---|---|
| Whole app, 49 Mach-O files, 70 architecture slices (Telegram's 20 executables, Apple's 29 Swift libraries) | MATCH: [13.3.0/expected-output.txt](13.3.0/expected-output.txt) |
| Every code page of every executable | identical, all 70 slices (headers differ only in the signature size fields, SharedCore also in LC_UUID) |
| Files byte-identical | 297 of 357 (the rest differ only where the rules allow) |
| Second opinion, Apple's tools only (`crosscheck.sh`) | agrees: [13.3.0/crosscheck-output.txt](13.3.0/crosscheck-output.txt) |

The copy checked: `https://osx.telegram.org/updates/Telegram-13.3.0.283611.app.zip` (from Telegram's update feed
`https://osx.telegram.org/updates/versions.xml`), 168,998,325 bytes, sha256
`ff6e505ec131c14e95a1223efd4a0a630a861bd097f85a521b247b3d6e43c293`, unpacked with `ditto -x -k`.

Checked with [Reproducible IPA](https://github.com/niddhogg/reproducible-ipa):

```
git clone https://github.com/niddhogg/reproducible-ipa ../reproducible-ipa
../reproducible-ipa/reproducible-ipa Telegram.app 13.3.0/manifest.json --team 6N38VWS5BX
...
  Developer ID: every executable is signed by team 6N38VWS5BX (--team); outside the App Store the developer signs, not Apple

MATCH: the downloaded copy (Developer ID) is the reference build 13.3.0 (283611) telegram-macos 7dde3d61f186f17a62daf8cefd0a431f800992e8 + telegram-ios 30eae38cf988f4c560f4b9e5c9401ef0b0bc530d (public) + six core files written by us to match the shipped app (the release pins f58daae7060b, not found on GitHub); site download (Stable); recipe: reproducible-telegram-macos-direct
       except only the differences RULES allow.
```

The `--team` line covers Telegram's own executables; the Swift runtime libraries keep Apple's signature (see below).

Full output: [13.3.0/expected-output.txt](13.3.0/expected-output.txt); the second opinion with Apple's tools only:
[13.3.0/crosscheck-output.txt](13.3.0/crosscheck-output.txt) (it first runs `codesign --verify --deep --strict` on the
checked copy, then finds every code page of every executable equal; non-code differences it leaves to reproducible-ipa's
rules). The two tools count differently: reproducible-ipa counts 4 KB pages, crosscheck.sh Apple's 16 KB pages for Mac
arm64, and crosscheck.sh counts non-code files in its own way.

**Two caveats.**

1. **One function from spliced IR.** The arm64 object of `ChatNeuralCloud.step(to:size:)` comes from IR spliced by hand
   with `irmix.py`: the body of `stepMotes` (which LLVM inlines into `step`) from one run of the Swift frontend, `step`
   from another, 285 metadata nodes mapped. Each IR file is an output of the Swift frontend for the public source; LLVM
   generated the same object from the same IR in 6 of 6 runs. The combination was never seen in one run (about 8,700
   full compiles plus about 20,850 frontend-only runs). If you do not want to rely on our `.ll` files, you can produce
   such IR yourself with `make-step-jobs.py` and `ircensus.py` (step `4799ddd1` came about 1 in 240 runs, stepMotes
   `ea38af35` about 1 in 41). Details: [13.3.0/notes/step.md](13.3.0/notes/step.md).
2. **Objects taken from the App Store tree.** The x86_64 `PieChart.o` variant `ec7778918aa7` did not come out of 2,400
   compiles in the Stable tree; `variants-stable.sh` takes the object with the identical texthash from the App Store
   tree (`APPSTORE_AI`). The NovaEngineFFI library is copied from the App Store tree too (step 3). So this recipe needs
   the App Store recipe's steps 0 to 6 done first on the same machine.

## What is identical, what is not

The manifest covers 357 files, 49 Mach-O files with 70 architecture slices (x86_64 and arm64): the 11 XPC services (and the two copies inside
the share extension), the share extension, Sparkle (framework, Autoupdate, Updater), TelegramUpdateDelta, SharedCore, the main executable and the
Swift runtime libraries Xcode copies in. Every code page is identical; every LC_UUID too except SharedCore's.

Not reproducible by construction (the same as in the App Store build):

| Difference | Why | reproducible-ipa rule |
|---|---|---|
| SharedCore LC_UUID | hashed over private symbol names that are not public | 4, noted |
| Assets.car | 7 icon renditions actool renders, each under a random temporary name | 6: compared by content; 2,865 of 2,872 entries identical, the 7 icons with the same pixels under another name |
| `BuildMachineOSBuild` | their CI: macOS 26.2 (25C56) | 5, noted |
| signatures | Telegram's Developer ID signature, Apple's notarization ticket (`Contents/CodeResources`) | not compared |

The 29 Swift runtime libraries (`Contents/Frameworks/libswift*.dylib`; 28 x86_64 only, libswift_Concurrency with both
slices) keep Apple's own signature ("Software Signing"): Xcode copies them unchanged. The tool accepts them only when they
are byte-identical to the reference build's copy and Apple's signature on them checks out. Telegram's own 20 executables
carry Telegram's Developer ID (team 6N38VWS5BX).

## Shared with the App Store build

Read [reproducible-telegram-macos-appstore](https://github.com/niddhogg/reproducible-telegram-macos-appstore) first: the same source and patches (copied here in
`13.3.0/patches`), the same reconstructed core, the same tools, the same Xcode 26.2 and Xcode 15.2, the same CI user
`mikerenoir`. The direct build is a second build of the same source with a different configuration; its build time
compiled into SharedCore is about a day earlier than the App Store build's (both in the CI machine's local time).

## What differs from the App Store build

| | App Store | Direct (this repository) |
|---|---|---|
| configuration | `configurations/Appstore.xcconfig`, `archive-release.sh ... APP_STORE` | `configurations/Stable.xcconfig`, `archive-release.sh ... STABLE` |
| cache namespace | `TELEGRAM_CACHE_NAMESPACE=Appstore` | `Stable` |
| build path | `/Users/mikerenoir/build-Appstore/telegrammacos` | `/Users/mikerenoir/build-Stable/telegrammacos` |
| DerivedData | `.../TelegramCI/Appstore/DerivedData` | `.../TelegramCI/Stable/DerivedData` |
| build time (`__DATE__`/`__TIME__` in SharedCore: the CI machine's local time, time zone unknown) | `Dec 1 2026 16:43:16` (`SOURCE_DATE_EPOCH=1796143396` reproduces the string) | `Nov 30 2026 15:18:21` (`SOURCE_DATE_EPOCH=1796051901` reproduces the string) |
| updater | none | Sparkle 2.9.6 (built from its submodule) and the delta helper `Contents/Helpers/TelegramUpdateDelta` |
| main app entitlements | `Telegram-Mac/Telegram-Sandbox.entitlements` (sandboxed) | `Telegram-Mac/Telegram-Mac.entitlements` (`com.apple.security.app-sandbox` false) |
| signature | Apple's Mac App Store signature | Telegram's Developer ID, team 6N38VWS5BX, on Telegram's own executables; the Swift runtime libraries keep Apple's |
| ffmpeg literal pool order | its own | another one: [13.3.0/notes/ffmpeg-literal-order.md](13.3.0/notes/ffmpeg-literal-order.md) |
| link-flag order | six services needed moves | Telegram's order came out as in the log: no moves |
| compiler variants | 13 objects (9 files) | 14 objects (11 files): 11 found in the lab, picked by functions, 3 more found by the from-scratch rerun: [13.3.0/notes/compiler-variants.md](13.3.0/notes/compiler-variants.md) |

## Recipe

Rerun from scratch as written below on 2026-12-10 (fresh `build-Stable` tree, empty Stable caches, scripts in an empty
folder, after the App Store recipe's own rerun): **MATCH**, the check output equal to
[13.3.0/expected-output.txt](13.3.0/expected-output.txt), the manifest equal to [13.3.0/manifest.json](13.3.0/manifest.json)
in 356 of 357 files (Assets.car: actool's random icon names), `crosscheck.sh` equal to
[13.3.0/crosscheck-output.txt](13.3.0/crosscheck-output.txt). On an M1 Max: frameworks 30 min, old libraries 10,
archive 25, compiler variants 4 (7 objects, 20 to 100 compiles each), the rest under 5.

On 2026-12-13 the scripts got stricter about their own errors (a failed step now stops instead of reporting success); the
rebuild was not repeated since. The same changes were tested on the App Store build.

The rerun found what the lab had done by hand or by luck, now in the scripts: the mozjpeg date of this channel (the
README said the App Store one); Sparkle's three executables and the delta helper relinked, Sparkle's without the linker's
ad-hoc signature; the link-flag order of Telegram's direct binaries (the lab's package graph happened to give it, the rerun's
did not); three variable objects the lab never saw vary (arm64 `BusinessMessageController`, arm64 Postbox
`MessageHistoryViewState`, x86_64 `ProfileMusicAnalysis`), found by comparing every object with `object-hashes.txt`; and x86_64 `PieChart.o`, whose
variant the Stable tree did not give in 2,400 compiles while the App Store tree's archive gives it (same bytes; see
`variants-stable.sh`).

Copy `scripts/` into an empty work folder and `mkdir cmp` there; check the download (`shasum -a 256`, the sum is given above)
and unpack it into `direct/d1333/Telegram.app`; make
`cmp/Telegram-direct-arm64` and `cmp/Telegram-direct-x86_64` with `lipo -thin`. The random parts are handled as in the App
Store build (see its "Random parts of the build"): the ffmpeg order is fixed, every compiled object is compared with
[13.3.0/object-hashes.txt](13.3.0/object-hashes.txt) (the compiled files of our build that matched the download; a
shortcut, not a proof: a wrong entry would end in NO MATCH) and recompiled until it matches,
and the one function that never came out of a single compile is built from the two published IR files.

1. First do the App Store recipe's steps 0 to 6 on the same machine
   ([reproducible-telegram-macos-appstore](https://github.com/niddhogg/reproducible-telegram-macos-appstore), its prerequisites included): they build the tools,
   put the source with the reconstructed core into `/Users/mikerenoir/src/telegrammacos`, and build the App Store tree
   that steps 3 and 6 here take objects from. `tools.sh`, `prep-src.sh` and `renova2.sh` live in that repository's
   `scripts/`, not here. The scripts here expect `tools/local` and `tools/nasm-2.16.03` next to them: run that
   repository's `tools.sh` in this work folder too, or copy the App Store work folder's `tools/` here. The build tree here
   is `build-Stable`; the source is the same.
2. `./repro-build-stable.sh frameworks`, then `SOURCE_DATE_EPOCH=1728129600 ./oldlibs-stable.sh /Applications/Xcode_15.2.app`
   (nasm 2.16.03 for dav1d, checked by the script, as in the App Store recipe's step 4). The date is not the App Store
   build's: the direct build's old libraries come from another build, its mozjpeg says `build 20241005` (2024-10-05; the
   App Store build's says 20250417).
3. NovaEngineFFI: the library `renova2.sh` builds for the App Store tree (App Store recipe step 5) is the same for both
   channels; copy it:
   `cp -p /Users/mikerenoir/build-{Appstore,Stable}/telegrammacos/third-party/widget-sandbox/packages/nova-engine/NovaEngineFFI.xcframework/macos-arm64_x86_64/libnova_embed_ffi.a`
   (with the two paths written out).
4. `./repro-build-stable.sh archive`.
5. `./ffmpeg-order-stable.sh /path/to/repo/13.3.0/patches/gas-preprocessor-literal-order.patch`: ffmpeg's literal order of
   the direct build ([13.3.0/notes/ffmpeg-literal-order.md](13.3.0/notes/ffmpeg-literal-order.md)); prints the object's
   md5, `9a5d6ef5fa4c4b143b7b200b4ed78097`.
6. `./variants-stable.sh /path/to/repo/13.3.0/object-hashes.txt`: every object compared with our matching build, each
   differing Swift file compiled again until the listed variant comes out
   ([13.3.0/notes/compiler-variants.md](13.3.0/notes/compiler-variants.md)); ends with `VARIANTS-DONE`. The x86_64
   `PieChart.o` comes from the App Store tree (see the caveats above).
7. `./step-from-ir.sh /path/to/repo/13.3.0`: `ChatNeuralCloud.step(to:size:)` for arm64 from the two IR files
   ([13.3.0/notes/step.md](13.3.0/notes/step.md)); ends with `STEP-DONE`. After it,
   `python3 texthash.py --check /path/to/repo/13.3.0/object-hashes.txt` prints `12050 objects in the reference, 0 not equal`.
8. `./relink-stable.sh`: every executable relinked and compared with the download, Sparkle's three and the delta helper
   included; with the link-flag order of Telegram's direct binaries and, for Sparkle, without the linker's ad-hoc
   signature (see the script). Each line should say "identical before the signature", SharedCore "16 bytes differ"
   (LC_UUID).
9. `python3 appintents-stable.py 200` (until `MATCH`) and `python3 actool-stable.py 5` (keeps the closest run).
10. `./assemble-stable.sh` (keeps Sparkle and `Contents/Helpers/TelegramUpdateDelta`).
11. `./mac-manifest-stable.sh /path/to/reproducible-ipa OUT`: manifest with `Telegram-Mac.entitlements` and the check with
    `--team 6N38VWS5BX`.

The tools the lab used to find all this (not needed to rebuild): `refoff.py`, `pick-stable.py`, `pick-direct.sh`, `fastlot.py`, `fsize.py`,
`fsizediff.py`, `armcmp.py`, `stepcmp.py`, `ircensus.py` (`irmix.py` and `make-step-jobs.py` are also used by step 7); `funcdiff.py`, `objcmp.py`; experiment helpers
`heapshift.c` and `noaslr.c` (build each with `xcrun clang`: `-dynamiclib -o heapshift/heapshift.dylib` and
`-o noaslr/noaslr`).

The scripts call `cmpbin.sh`, `thindiff.py`, `macdiff.py`, `logcmd.py`, `relink2.py`, `prelink.sh`, `texthash.py`,
`ffasm-stable.sh`, `lottery2-stable.sh` and `onefile2-stable.sh` themselves. They are the App Store repository's scripts;
a name with `-stable` is the same script with this channel's paths and dates.

## What this adds to the App Store findings

- **Two builds, one version, different bytes.** The App Store and the direct download of 13.3.0 come from the same source
  but differ in configuration (sandbox, updater, entitlements) by design, and in machine code by chance: another literal
  order in ffmpeg, and the direct build's own compiler variants (14 objects are known to vary in it). Both are
  reproducible from source; neither by a plain build.
- **Swift's nondeterminism goes deep.** For one function, the combination in Telegram's binary came out on our Mac only
  in different runs, never in one. A deterministic compile (or at least a published object for such files) is the only
  cheap way out; see "What Telegram should change" in the App Store repository.
- **Releasing channels in step.** One commit feeds two stores. A release should name the commit and configuration of
  each channel's binary, and publish them (and a manifest per channel) when the binaries ship, not later.

## What a MATCH proves, and what it does not

That every code page of every executable of this download is what this source compiles to, with the two caveats above
(one function from spliced IR; x86_64 `PieChart.o` and NovaEngineFFI taken from the App Store tree). The source is Telegram's public source plus
six files that we wrote until they compiled to the shipped machine code: `submodules/Postbox/Sources/MediaBox.swift`,
`MediaBoxContent.swift`, `MediaBoxEncryptionMigration.swift`, `MediaBoxFileCipher.swift`, `PreferencesTable.swift`, and
`submodules/TelegramCore/Sources/TelegramEngine/Peers/RecentPeers.swift` (+545/-109 lines; see the App Store
repository's 13.3.0/notes/reconstructed-core.md). Outside these six files, a MATCH shows that Telegram's own executables
contain no code that the public source does not compile to. For these six files the MATCH is just as strong about behavior: the shipped code is what our reconstructed source
compiles to, so it does exactly what that source says, and anything hidden there would be in it, readable. What differs
is who published that source: we did, not Telegram, so there it is our reconstruction you read and audit, and nobody
can compare it with Telegram's own code.

Not that the source is safe, nothing about the servers, and nothing about a copy Sparkle may deliver to one person later:
check that copy too (the tool reads any installed app). Assets.car is compared by content, all but the random names of
the icons actool renders (rule 6).

## Layout and licenses

- `scripts/`: the pipeline and search tools (MIT, see LICENSE).
- `13.3.0/`: manifest, outputs, notes (MIT); `13.3.0/patches/` and `13.3.0/step-ir/` derive from Telegram's code and are
  under GPL-2.0 (see NOTICE).

## Related repositories

- **[Reproducible IPA](https://github.com/niddhogg/reproducible-ipa)**: the tool and the overview: checks an App Store copy against a build from source, without decryption
- **[reproducible-telegram-ios](https://github.com/niddhogg/reproducible-telegram-ios)**: Telegram for iPhone 13.5 with its Apple Watch app (and the Watch app's TDLib) rebuilt from source: MATCH
- **[reproducible-telegram-macos-appstore](https://github.com/niddhogg/reproducible-telegram-macos-appstore)**: Telegram for Mac 13.3.0, Mac App Store build, rebuilt from source (six core files reconstructed): MATCH
- **reproducible-telegram-macos-direct** (this one): Telegram for Mac 13.3.0, the build from osx.telegram.org, rebuilt from source (six core files reconstructed, one function from spliced IR): MATCH

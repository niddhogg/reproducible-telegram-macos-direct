# Compiler variants in the direct build

The same Swift 6.2.3 nondeterminism as in the App Store build (see
[../../../reproducible-telegram-macos-appstore/13.3.0/notes/compiler-variants.md](https://github.com/niddhogg/reproducible-telegram-macos-appstore/blob/main/13.3.0/notes/compiler-variants.md)),
but the direct build is a different build: Telegram's direct binary has different variants, and in some files other
functions vary.

**Rebuilding:** `scripts/variants-stable.sh` compares every object of your archive with
[../object-hashes.txt](../object-hashes.txt) (`texthash.py --list` of our matching build's Stable intermediates) and
compiles each differing file again until its listed variant comes out; this works because both are built in the same
`build-Stable` paths. What follows is how the lab found the variants in the first place.

**Pick by functions, not by an App Store texthash.** An object compiled in the App Store tree carries `build-Appstore` paths (debug
info and `#file` strings: one function loads a string 126 bytes long where the direct build has 124, the length of
`build-Stable`). So every variant must be compiled in the Stable tree, and it is chosen by comparing its functions with the
direct binary itself:

- `refoff.py`: where a function sits in the direct binary and how long it is, by its index in `LC_FUNCTION_STARTS` (our
  build and theirs have the same number of functions).
- `pick-stable.py` / `pick-direct.sh FILE MODULE SUBDIR CANDIDATE.o...`: checks every function of a candidate object
  against the direct binary (functions placed in our binary with the link map: relink once with
  `REPRO_EXTRA_LDFLAGS="-Xlinker -map -Xlinker $PWD/logs-stable/Telegram-{arch}.map" ./relink-stable.sh Telegram`; sizes
  compared relative to the linked object; `SKIP_OUTLINED=1` skips `_OUTLINED_FUNCTION_n`, which the linker folds when
  identical, so those are checked by the relink itself; `SANITY=1` checks the linked object against our own binary and must
  say MATCH).
- `fastlot.py RUN_SH OUT_DIR SYMBOL SIZE REF_THIN REF_FILEOFF N P`: compiles N times, P at once, until one function has the
  direct size and bytes; with `VERIFY=cmd` (e.g. `env SKIP_OUTLINED=1 ./pick-direct.sh ...`) a run counts only when the
  whole file passes.
- `armcmp.py OURS_THIN REF_THIN OURS_UNSTRIPPED`: after a relink, every function compared word by word with address fields
  masked: lists whatever still differs. `fsizediff.py`: every function whose size differs.

What went into our matching build (texthash of the linked object, as the current `texthash.py` computes it and as
[../object-hashes.txt](../object-hashes.txt) lists it; paths under
`/Users/mikerenoir/Library/Caches/TelegramCI/Stable/DerivedData/Build/Intermediates.noindex/ArchiveIntermediates/Release/IntermediateBuildFilesPath/`,
`...` = `Release/<Module>.build/Objects-normal`). 14 objects in 11 files are known to vary in the direct build: the first
11 rows were found in the lab, the last 3 by the from-scratch rerun on 2026-12-10.

| Object (arch) | Function the search targeted (direct size) | texthash | How found |
|---|---|---|---|
| AIAssistantUI.build/.../arm64/AIDuckBubblePhysics.o | AIDuckBubblePhysics.step(_:) (0x1370) | 31c45794bdda | fastlot, run 2 |
| AIAssistantUI.build/.../arm64/AIDuckDictationBeak.o | AIDuckDictationReporter.finished(_:delivered:now:) (0x468) | dda3091a4ac1 | fastlot; outlined functions confirmed by relink |
| AIAssistantUI.build/.../arm64/AIDuckModel.o | AIDuckClipLayout.locate(_:) (0x1b0) | 3ad2efe9505e | fastlot, run 4 |
| AIAssistantUI.build/.../x86_64/AIDuckModel.o | AIDuckClipLayout.locate(_:) | c9c83aa43243 | Stable-tree lottery |
| BusinessUI.build/.../arm64/BusinessChatbotController.o | closure #1 in closure #15 in BusinessChatbotController(context:) (0x2bc) | 514a18d1a2f7 | fastlot; outlined functions confirmed by relink |
| HiddenChats.build/.../arm64/HiddenChatsSettings.o | HiddenChatsSettings.closingMainSessions(at:) (0xd8) | 3ee7ed6bbb53 | Stable-tree lottery |
| RevealOptions.build/.../arm64/RevealMotion.o | RevealMotion.snapToTargets() | fafe1d9d4a01 | Stable-tree lottery |
| TelegramMedia.build/Release/ProfileMusicAnalysis.build/.../arm64/ProfileMusicAnalysis.o | ProfileBeatMath.onsetEnvelope (0x310) and smooth #1 | 09fd61e49605 | fastlot (2 of 108 compiles had 0x310) |
| TGUIKit.build/.../x86_64/PieChart.o | optimizeArray | ec7778918aa7 | not in 2,400 Stable-tree compiles; `variants-stable.sh` takes the App Store tree's object with this texthash |
| NeuralActivityUI.build/.../x86_64/ChatNeuralActivityView.o | ChatNeuralCloud.step(to:size:) (0x7390) | 1b25efbee4f4 | fastlot, run 40 |
| NeuralActivityUI.build/.../arm64/ChatNeuralActivityView.o | ChatNeuralCloud.step(to:size:) (0x5720) | 5529781d585e | IR of two compiler runs spliced: [step.md](step.md) |
| BusinessUI.build/.../arm64/BusinessMessageController.o | not examined | 9b6047920cc9 | from-scratch rerun: differed from `object-hashes.txt` |
| Postbox.build/.../arm64/MessageHistoryViewState.o | not examined | b9febb139834 | from-scratch rerun: differed from `object-hashes.txt` |
| TelegramMedia.build/Release/ProfileMusicAnalysis.build/.../x86_64/ProfileMusicAnalysis.o | not examined | ffa0ab56cc12 | from-scratch rerun: differed from `object-hashes.txt` |

After the lab's 11 were linked (the last 3 rows had come out as Telegram's variant in the lab's archive), `armcmp.py` found no function of the arm64 executable that differs beyond address fields
(313,644 functions), and the whole app matched.

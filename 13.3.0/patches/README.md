# Patches

| Patch | Applies to | What |
|---|---|---|
| telegram-ios-30eae38cf9-unpublished-core.patch | `submodules/telegram-ios` at 30eae38cf988f4c560f4b9e5c9401ef0b0bc530d (`git apply`) | the six reconstructed core files of 13.3.0 (see the App Store repository's [notes/reconstructed-core.md](https://github.com/niddhogg/reproducible-telegram-macos-appstore/blob/main/13.3.0/notes/reconstructed-core.md)) |
| gas-preprocessor-literal-order.patch | `submodules/telegram-ios/submodules/ffmpeg/Sources/FFMpeg/gas-preprocessor.pl` | `GASPP_LITERAL_ORDER`: a fixed literal pool order (see ../notes/ffmpeg-literal-order.md) |

The patched files are part of Telegram, so these patches are under Telegram's license: GPL-2.0 (telegram-macos's LICENSE;
the public Telegram-iOS core at 30eae38cf9 carries no LICENSE file of its own, see the repository README).
gas-preprocessor.pl says in its header "This code is licensed under GPLv2 or later"; the patch is offered under the same
terms.

# ffmpeg: the literal pool order in the direct build

Same mechanism as in the App Store build (see
[../../../reproducible-telegram-macos-appstore/13.3.0/notes/ffmpeg-literal-order.md](https://github.com/niddhogg/reproducible-telegram-macos-appstore/blob/main/13.3.0/notes/ffmpeg-literal-order.md)):
`gas-preprocessor.pl` writes the 20 literals of `libavutil/aarch64/tx_float_neon.S` in Perl hash order, random per run;
[../patches/gas-preprocessor-literal-order.patch](../patches/gas-preprocessor-literal-order.patch) pins it with
`GASPP_LITERAL_ORDER`.

The order in the direct download 13.3.0 (283611), checked against the pool of the object in our matching build:

```
(2048*6 + 2048/2)|(65536*6 + 65536/2)|(65536 - 4*7)|(4096*6 + 4096/2)|(32768 - 4*7)|(8192*6 + 8192/2)|(4096 - 4*7)|(131072 - 4*7)|(128 - 4*7)|(64 - 4*7)|(2048 - 4*7)|(1024 - 4*7)|(512 - 4*7)|(8192 - 4*7)|(16384 - 4*7)|(32 - 4*7)|(16384*6 + 16384/2)|(131072*6 + 131072/2)|(32768*6 + 32768/2)|(256 - 4*7)
```

It differs from the App Store build's order: the two builds of the same version each rolled their own.

Steps (by hand in the lab): `GASPP_LITERAL_ORDER='<order above>' ./ffasm-stable.sh tx_float_neon.o`, then replace the
member in the arm64 slice of `/Users/mikerenoir/build-Stable/telegrammacos/core-xprojects/ffmpeg/build/ffmpeg/lib/libavutil.a`
(`lipo -thin arm64`, `ar -r`, `lipo -replace arm64`), keeping a backup, and relink.

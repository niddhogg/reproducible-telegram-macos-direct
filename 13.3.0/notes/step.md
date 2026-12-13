# step(): one function from two compiler runs

`ChatNeuralCloud.step(to:size:)` in `NeuralActivityUI/ChatNeuralActivityView.swift` (an animation in the chat) was the
last difference of the direct build: 0x5720 bytes in Telegram's arm64 executable, never that in ours. The x86_64 version
of the same function matched after 40 compiles, so the source is the same; only the compiler's choices differ.

## The search that did not find it

About 8,700 full compiles of the file, all arm64, none with Telegram's variant:

| Setup | Compiles | Result |
|---|---|---|
| a simplified one-file job (extra outputs dropped) | 700 | 0x5720 never |
| the archive's real job (batch mode; one file per compiler process, as with 10 cores) | 4,500 | sizes up to 0x5768, peak 0x5768 (about 41%); 0x5720 never |
| two files per process (`-j2`) | 600 | other proportions; one 0x5720 hit, an unrelated variant |
| four files per process (`-j1`) | 600 | 0x5720 never |
| `MallocNanoZone=0` | 600 | same distribution |
| output paths as long as the CI's | 600 | same distribution |
| heap shifted by an injected library (`heapshift.c`) | 700 | same distribution; one 0x5720 hit, an unrelated variant |
| macOS 26.2 (25C56, their CI's version) in a virtual machine | 400 | same distribution (0x5768 about 48%) |

## Where the variation is

Split the compile in two (`make-step-jobs.py` writes both scripts):

1. `stage-irgen.sh`: the Swift frontend up to LLVM IR (`-emit-irgen`): the Swift optimizer runs here.
2. `stage-codegen.sh IN.ll OUT.o`: LLVM optimization and code generation of that IR, with the job's flags.

In stage 2, LLVM gave the same object from the same `.ll` in 6 of 6 runs. The object from the two stages equals a
normal compile in every code and data section (only `__debug_info` and `__swift_modhash` differ, and neither reaches the
executable). So the variation we saw comes from stage 1.

In stage 1 only 4 of the file's 565 functions vary in their IR (compared with metadata contents resolved: branch weights
matter, debug info does not): `step` (24 variants in 18,100 runs), `stepMotes` (4), `collapse` (2), `bang` (2). LLVM
inlines the last three into `step`, so in our runs `step`'s machine code followed these four IRs.

`ircensus.py N P [HEAPSHIFT]` runs stage 1 only, keys each run by the four IRs, runs stage 2 only for a new combination,
and compares `step` with the direct binary (`stepcmp.py`: instructions with addresses normalized). Over 18,100 runs it
found 79 combinations; the closest, `4799ddd1-db6dbf9a-baf37dbb-b1e11030`, was 8 places away: it already had Telegram's
form of a Float copy loop (no bounds check left), but some blocks near the end of `step` were in another order.
Those blocks come from lines 784-806 of `step` and from line 533, which is in `stepMotes`.

Rebuilding: `scripts/step-from-ir.sh` does the steps of the next section and checks the object against
[../object-hashes.txt](../object-hashes.txt).

## The match

Take `step`'s IR from one run and `stepMotes`'s IR from another, and generate code:

- `step` IR `4799ddd1` ([../step-ir/step-4799ddd1.ll.gz](../step-ir/step-4799ddd1.ll.gz)): seen in 76 of 18,100 runs
  (about 1 in 240);
- `stepMotes` IR `ea38af35` ([../step-ir/stepMotes-ea38af35.ll.gz](../step-ir/stepMotes-ea38af35.ll.gz)): seen in 441 runs
  (about 1 in 41).

`irmix.py mixdbg step-4799ddd1.ll mixed.ll NAME=stepMotes-ea38af35.ll` puts the body of `stepMotes` (NAME = its mangled
name, `$s16NeuralActivityUI04ChatA5CloudV9stepMotes33_51D2AABF418F605D6C3BAF342D9432CALL_4time4sizeySf_SdSo6CGSizeVtF`)
into the first file with its debug info: each metadata node it uses is mapped to the node with the same structure in the
first file (285 mapped, none added; the compile unit counts as equal). Debug info has to stay: without it LLVM emits fewer
compact unwind entries and the linked `__eh_frame` and `__unwind_info` differ. Then `stage-codegen.sh mixed.ll
ChatNeuralActivityView.o`: `step` is exactly Telegram's (5,576 instructions), the whole file passes `pick-direct.sh`, and
after `prelink.sh NeuralActivityUI` and `relink-stable.sh Telegram` the arm64 executable is identical to the direct one
before the signature, LC_UUID included. Checksums of the two unpacked files:
[../step-ir/SHA256SUMS.txt](../step-ir/SHA256SUMS.txt); of the resulting `ChatNeuralActivityView.o`: sha256
`da8f9a7a7b45268160999bef1e310772c73ee86364e40ca06b91fc6d92e0a01b`.

## Why not in one run

`step` `4799ddd1` came 76 times, every time with the most common `stepMotes` (`db6dbf9a`); if the two choices were
independent, 76 misses would happen with probability 0.15. We do not know why. What we tested:

- not Swift's hashing seed: with `SWIFT_DETERMINISTIC_HASHING=1` 30 runs still gave 8 combinations;
- not the deterministic part of the heap layout: one heap shift seed repeated 30 times gave 9 different combinations;
- address randomization (ASLR): with it off (`noaslr.c`, the `posix_spawn` flag debuggers use) the compiler became almost
  deterministic, two `step` variants only, the same for every heap shift seed, and neither is Telegram's.

Telegram's binary has the combination; on our Mac it never came out of one run. A second search of
2,749 runs (stage 1 only, 2026-12-10) gave `step` `4799ddd1` 14 more times, again never with `stepMotes` `ea38af35`;
about 20,850 runs in all, then the search was stopped. A one-run match on another Mac would replace the combined object
with a plain compile.

## What this means

The arm64 object of `step` comes from IR spliced by hand with `irmix.py`: the body of `stepMotes` from one run, `step`
from another, 285 metadata nodes mapped. Each IR file is an output of the Swift frontend for the public source; LLVM
generated the same object from the same IR in 6 of 6 runs. The combination was never seen in one run (about 8,700 full
compiles plus about 20,850 frontend-only runs). If you do not want to rely on our `.ll` files, you can produce such IR
yourself with `make-step-jobs.py` and `ircensus.py` (step `4799ddd1` came about 1 in 240 runs, stepMotes `ea38af35` about
1 in 41) and splice it the same way. This is a caveat of the result, and the README says so.

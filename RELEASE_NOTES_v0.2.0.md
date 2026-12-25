Idemcore Benchmarks Verification v0.2.0

This release adds a separate Level-B evidence file, `data/benchmarks-cross-vendor-level-b-v0.2.0.json`, beside the existing v0.1.2 dataset. The existing file `data/benchmarks-3-fronts-level-b.json` is unchanged from v0.1.2. The v0.1.0, v0.1.1 and v0.1.2 releases and tags stay intact.

What this release adds:

- **Front 3 (MoE cross-vendor).** `Mixtral-8x7B-Instruct-v0.1` **25/25 PASS**, bit-exact between NVIDIA H200 SXM and AMD Instinct MI300X. Greedy decoding, 128 generated tokens, `ignore_eos=True`, for `L=512/4096/8192` and `B=1/2/4`, every slot. The single-GPU and multi-GPU TP=2/4/8 context from v0.1.2 is unchanged.
- **Front 2 (70B cross-vendor re-check).** `Llama-3.3-70B-Instruct` **9/9 PASS**, bit-exact between NVIDIA H200 SXM (vllm 0.35.0) and AMD Instinct MI300X (vllm 0.33.0), for `L=512 B=1`, `L=32768 B=1` and `B=4` slots 0-3, and `L=65536 B=1` and `B=2` slots 0-1.
- **Front 1.** Unchanged v0.1.2 evidence in `data/benchmarks-3-fronts-level-b.json` (532 scalar leaves, SHA-256 `4697620226e450855d23c2a337023f70cdd92b4f4900d804a795b62d63f2c65c`), plus 236 new scalar leaves in the separate file `data/benchmarks-cross-vendor-level-b-v0.2.0.json` (768 combined).

Files:

- `data/benchmarks-3-fronts-level-b.json`: unchanged from v0.1.2, SHA-256 `4697620226e450855d23c2a337023f70cdd92b4f4900d804a795b62d63f2c65c`.
- `data/benchmarks-cross-vendor-level-b-v0.2.0.json`: new Level-B cross-vendor evidence, 236 scalar leaves.
- `SHA256SUMS.txt`: the three v0.1.2 lines are unchanged, with one appended line for `data/benchmarks-cross-vendor-level-b-v0.2.0.json`.

Verification:

    sha256sum -c SHA256SUMS.txt
    sha256sum data/benchmarks-3-fronts-level-b.json
    ./verify.sh
    sha256sum data/benchmarks-cross-vendor-level-b-v0.2.0.json

A successful `./verify.sh` run ends with `BENCHMARKS VERIFICATION: PASS (20/20 checks)`. Each output digest is the SHA-256 of the list of 128 greedy output token IDs. A case passes when the H200 digest equals the MI300X digest.

Published at https://idemcore.net/benchmarks and https://idemcore.net/vi/benchmarks.

No endorsement is implied. No raw core internals are included.

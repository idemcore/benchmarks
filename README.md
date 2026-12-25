# Idemcore Benchmarks Verification

Public Level-B verification dataset and offline SHA-256 verifier for the Idemcore benchmark results published at:

- https://idemcore.net/benchmarks
- https://idemcore.net/vi/benchmarks

Related public verification repository: https://github.com/idemcore/flight-recorder

## What this repository verifies

`data/benchmarks-3-fronts-level-b.json` is the Level-B dataset behind the three benchmark fronts:

1. **Front 1 - AMD MI300X batch-invariant serving.** Llama-3.1-8B-Instruct, Mixtral-8x7B-Instruct-v0.1 and Llama-3.3-70B-Instruct on AMD Instinct MI300X, compared with vLLM 0.33.0 FP8 on the same hardware.
2. **Front 2 - 32K-128K long-context cross-vendor bit-exactness.** `NousResearch/Meta-Llama-3.1-8B-Instruct` on AWS NVIDIA L40S <-> AMD MI300X, and `meta-llama/Llama-3.3-70B-Instruct` on AMD MI300X <-> NVIDIA H200 SXM.
3. **Front 3 - NVIDIA H200 Mixtral-8x7B single-GPU and multi-GPU (TP=2/4/8).** Single GPU compared with TRT-LLM 1.3.0 FP8 and SGLang FP8; multi-GPU compared with non-batch-invariant vLLM FP8.

`./verify.sh` checks the integrity manifest, the dataset structure, and the internal consistency of every front, including each cross-vendor result in Front 2. It runs offline.

## Level-B disclosure conventions

- Speed is published as a **relative** percentage or ratio (`%` / `×`) of Idemcore versus the named baseline. A positive value means Idemcore is faster; a negative value means the baseline is faster.
- Correctness and determinism are published as `PASS` / `FAIL`, batch-invariance results, bit-exactness verdicts, and SHA-256 digests of the generated outputs.
- Measurement rules: greedy decoding, 128 generated output tokens per request.
- Absolute throughput or timing figures are not part of Level B, and neither are core implementation details.
- Baseline names identify the compared software and version. Results are reported as measured, in neutral terms.

## Quick verification

```sh
git clone https://github.com/idemcore/benchmarks.git && cd benchmarks && ./verify.sh
```

Requirements: a POSIX shell, `sha256sum` (or `shasum` on macOS) and Python 3. No network access and no third-party packages are needed.

`verify.sh` runs `sha256sum -c SHA256SUMS.txt` and then `python3 verify_benchmarks.py`. The Python checker re-checks `SHA256SUMS.txt` with `hashlib`, confirms that the dataset matches its published SHA-256 (`4697620226e450855d23c2a337023f70cdd92b4f4900d804a795b62d63f2c65c`, 32,019 bytes), validates the JSON structure and field formats, and prints one line per check. A successful run ends with:

```
BENCHMARKS VERIFICATION: PASS
```

Any mismatch ends with `BENCHMARKS VERIFICATION: FAIL`, lists the exact errors, and exits with a non-zero status.

## Methodology & Hash Scope (v0.1.2)

Release v0.1.2 adds two scope notes to the top-level `methodology_notes` object of `data/benchmarks-3-fronts-level-b.json` and the two subsections below. No measurement, ratio, verdict, model entry or `output_sha256` value changed relative to v0.1.1 or v0.1.0. The v0.1.0 and v0.1.1 releases and their tags stay intact; the dataset published in v0.1.1 had SHA-256 `4eb8f99a523f390ea8c76cae447b6178e770709ffcc95998453dde6abd06309f` (30,725 bytes). The schema identifier stays `idemcore.benchmarks.three-fronts.level-b.v1`.

### Front 3 TP invariance scope

In Front 3, `TP=1`, `TP=2`, `TP=4` and `TP=8` use the same `Mixtral-8x7B-Instruct-v0.1` checkpoint, the same prompt and the same hashing procedure, but each TP level is a distinct fixed GPU topology configuration. Front 3 demonstrates run-to-run determinism and batch invariance within each fixed TP configuration (`B=1/4/8/32` bit-exact within the same `TP`) and does not claim cross-TP invariance across GPU counts. Differing `output_sha256` values across `TP=1`, `TP=2`, `TP=4` and `TP=8` are therefore expected within the published scope, not a verification mismatch.

### Front 1 baseline scope and single-point delta

Front 1 compares against the default vLLM FP8 configuration on AMD MI300X (excluding any separate vLLM deterministic-mode variant). Small throughput deltas (such as `+0.07%`) are point estimates (median of 3 repeats) without published confidence intervals.

## Methodology & Hash Scope (v0.1.1)

Release v0.1.1 adds the top-level `methodology_notes` object to `data/benchmarks-3-fronts-level-b.json` and this section. No measurement, ratio, verdict, model entry or `output_sha256` value changed relative to v0.1.0. The v0.1.0 release and its tag stay intact; the dataset published in v0.1.0 had SHA-256 `246f9415323075ba455f3ed2708954480a72020d3508696e7d20bd2c30c49bea` (26,983 bytes). The schema identifier stays `idemcore.benchmarks.three-fronts.level-b.v1`.

### `output_sha256` convention

Each `output_sha256` is the SHA-256 of the list of 128 greedy output token IDs generated at B=1 (greedy decoding, 128 generated tokens per request).

### Why Llama-3.1-8B-Instruct and Llama-3.3-70B-Instruct share one digest in Front 1

In Front 1, both `Llama-3.1-8B-Instruct` and `Llama-3.3-70B-Instruct` report `output_sha256` `a9fd5ae5ef6c0494ae5fde8d63dca06bebd0defb8cc3bf9909d1faa36a703121`. This was verified on the source artifacts; it is not a mapping error and not a duplicate model run.

- The two models are architecturally distinct: Llama-3.1-8B-Instruct has 32 layers with hidden size 4096, and Llama-3.3-70B-Instruct has 80 layers with hidden size 8192. Their load times, KV-cache footprints and decode speeds are distinct, and each model has its own measured rows.
- Front 1 uses a fixed repeating synthetic 512-token throughput prompt. Under greedy decoding (`temperature=0`), both models, and the baseline vLLM 0.33.0 FP8 runs of both models, continue repeating that sequence for the 128 output tokens.
- Both models share the Llama-3 128K tokenizer, so both produce the same 128 output token IDs and therefore the same SHA-256.
- `Mixtral-8x7B-Instruct-v0.1` uses a different tokenizer and produces a distinct digest in Front 1: `2f6deef6bea7f676d8847e547272654b5d1317e81091052fb9725f74890491c9`.

### Front 2 contrast

Front 2 uses non-repeating prompts, so Llama-3.1-8B-Instruct and Llama-3.3-70B-Instruct produce distinct `output_sha256` values there, and none of them equals the shared Front 1 digest.

| Model | Vendor pair | Context tokens | `output_sha256` |
| --- | --- | --- | --- |
| Llama-3.1-8B-Instruct | AWS NVIDIA L40S <-> AMD MI300X | 32,768 | `2ffa235278105c6093c8143dae0d596c3613aadcc325a6114a642785490a5315` |
| Llama-3.1-8B-Instruct | AWS NVIDIA L40S <-> AMD MI300X | 65,536 | `0f8434e78aac22b85ffc6357d8ddda9958fc854e1c6f4373271f0135b3f0a7a6` |
| Llama-3.1-8B-Instruct | AWS NVIDIA L40S <-> AMD MI300X | 98,304 | `53b83a2c158f8d52a341838be1e0510f0b6b52fd69a1b8db59b142d85c16f051` |
| Llama-3.1-8B-Instruct | AWS NVIDIA L40S <-> AMD MI300X | 130,048 | `32ecc25b2a0b099bcc7ccdff7784184ed78b616e1e7e5febbb36d3167ccd9e29` |
| Llama-3.3-70B-Instruct | AMD MI300X <-> NVIDIA H200 SXM | 512 | `57376ccb1472c7022e24479be39c95bf512408755042c9a0561c4d0a70efb253` |
| Llama-3.3-70B-Instruct | AMD MI300X <-> NVIDIA H200 SXM | 32,768 | `f6a8e59383a6cd014237d30d2dd5717a320546125e6dd5ab6d7887ccf939aa36` |
| Llama-3.3-70B-Instruct | AMD MI300X <-> NVIDIA H200 SXM | 65,536 | `aef8881231d1354357451d8713fb0c280cafaa5b5a9bbc15172c314f51948bff` |
| Llama-3.3-70B-Instruct | AMD MI300X <-> NVIDIA H200 SXM | 98,304 | `bb126649897873117d6b78ea10bd2b782a15692f7d8b24e650b18468c8c37d9a` |
| Llama-3.3-70B-Instruct | AMD MI300X <-> NVIDIA H200 SXM | 130,048 | `097f0d5d53778e87b951d0d69a01a2d455539ebc41a868c62120b7b43df3a02c` |

### Two verification tiers

| Tier | Name | What it covers |
| --- | --- | --- |
| Tier 1 | Dataset integrity (`./verify.sh`) | Offline verification of the published JSON, the SHA-256 manifest and the structural consistency of every front, including the `methodology_notes` digests. It does not re-run GPU inference. |
| Tier 2 | Independent GPU reproduction | Technical partner evaluation package under NDA. |

## Front 2 cross-vendor scope

Each Front 2 case publishes one `output_sha256` together with `identical_across_vendors`. The digest is the output produced on both vendors of the pair, and the verifier accepts a pair when that flag is `true`, the digest is well formed, and the declared `cross_vendor_bit_exact` count agrees with the cases.

| Model | Vendor pair | Verified scope |
| --- | --- | --- |
| Llama-3.1-8B-Instruct | AWS NVIDIA L40S <-> AMD MI300X | 4/4 context lengths (32768, 65536, 98304, 130048) bit-exact across vendors; batch invariance 3/3 PASS |
| Llama-3.3-70B-Instruct | AMD MI300X <-> NVIDIA H200 SXM | B=1: 5/5 context lengths (512, 32768, 65536, 98304, 130048) bit-exact across vendors; BI slot 0: 3/3 PASS (L512_B4, L32768_B4, L65536_B2) |

**70B batch-scope caveat.** For Llama-3.3-70B-Instruct, the verified cross-vendor scope is the B=1 outputs (5/5 bit-exact, context lengths 512 to 130048) and slot 0 of each batch (3/3 PASS). The other sequences in the batch are identical across vendors at L512_B4, but the non-zero batch slots at the long contexts L32768_B4 and L65536_B2 are not yet uniform across vendors. The dataset records this in `all_sequences_identical_across_vendors` and in `scope_note`, and the verifier checks both.

## Layout

```
data/
  benchmarks-3-fronts-level-b.json   Level-B dataset for the three fronts
SHA256SUMS.txt                      SHA-256 manifest of the dataset and the verifiers
verify.sh                           Offline entry point
verify_benchmarks.py                Python 3 standard-library checker
README.md
LICENSE
```

The layout is extensible. Later verified waves, for example cross-vendor mixture-of-experts datasets such as Mixtral-8x7B, gpt-oss-120b and qwen3.6-35b-a3b, can be added under `data/` together with the matching `SHA256SUMS.txt` entries and checker updates.

## License

Apache License 2.0. See [LICENSE](LICENSE).

## Evidence bundle: OneNexus/GLM-5.3-Flash-MXFP4 on AMD Instinct MI300X (2026-12-26)

A separate Level-B evidence bundle for `OneNexus/GLM-5.3-Flash-MXFP4` (revision `880fe3b301de033fb497c412af394a5bb976098f`) on AMD Instinct MI300X, compared with Stock SGLang 1.0.1, is published in [`evidence/glm-5.3-flash-mxfp4-mi300x-2026-12-26/`](evidence/glm-5.3-flash-mxfp4-mi300x-2026-12-26/README.md). It includes the pinned GSM8K manifest, the per-item GSM8K N=50 rows, the Level-B summary, its own `SHA256SUMS.txt` and an offline `./verify.sh`. The v0.1.0 to v0.2.0 files, `SHA256SUMS.txt` and tags of this repository are unchanged.

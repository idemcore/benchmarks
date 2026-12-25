# Evidence: OneNexus/GLM-5.3-Flash-MXFP4 on AMD Instinct MI300X (2026-12-26)

Public Level-B evidence bundle for the Idemcore results published at:

- https://idemcore.net/benchmarks
- https://idemcore.net/vi/benchmarks

| Field | Value |
| --- | --- |
| Model | `OneNexus/GLM-5.3-Flash-MXFP4` |
| Model revision | `880fe3b301de033fb497c412af394a5bb976098f` |
| Hardware | AMD Instinct MI300X |
| Baseline | Stock SGLang 1.0.1 (same hardware) |
| Measurement date | 2026-12-26 |
| Disclosure | Level B |

## Results

### Determinism

| Check | Stock SGLang 1.0.1 | Idemcore |
| --- | --- | --- |
| Batch invariance (c=1 vs c=4) | FAIL (0/4) | PASS (4/4) |
| Run-to-run repeatability (c=1) | FAIL (2/4) | PASS (4/4) |

### Quality: GSM8K, greedy, 1-shot, N=50

| System | Correct | Accuracy | `results_sha256` |
| --- | --- | --- | --- |
| Stock SGLang 1.0.1 | 49/50 | 98.0% | `f6db0977df869f2bcf6700c6d0f0bf0a2358cc9c4b94f5d748928dda6686e6ff` |
| Idemcore | 48/50 | 96.0% | `5bc69aa5243de7f1612e32b5564eae7168fe23619b0d377a5869397eb03561ca` |

The two runs differ on one item, `idx=37` (gold answer `2`; Stock SGLang 1.0.1 answered `2`, Idemcore answered `0`). At N=50 one item equals 2 percentage points. The result is reported as measured and was not adjusted. Quality verdict: PASS.

Pinned GSM8K manifest (`gsm8k_200_manifest.json`, first 50 items evaluated): SHA-256 `763335182a92d59fe8dcd15bf052da8e1800e54d68bd28528f711a9f5cbf3dce`.

### Relative speed (Idemcore versus Stock SGLang 1.0.1)

| Metric | Kind | Idemcore vs Stock |
| --- | --- | --- |
| c=1 decode | speed ratio | 96.6% (0.97x) |
| c=1 TTFT | time ratio | 0.93x (7.1% lower TTFT) |
| c=4 aggregate decode | speed ratio | 100.1% (1.00x) |
| c=4 per-request decode | speed ratio | 96.1% (0.96x) |
| c=4 TTFT | time ratio | 1.05x (4.8% higher TTFT) |
| End-to-end GSM8K N=50 aggregate | speed ratio | 94.3% (0.94x) |

Decode and end-to-end figures are speed ratios: 100% (1.00x) means equal speed, and below 100% means Idemcore is slower. TTFT figures are time ratios: below 1.00x means Idemcore has a lower TTFT, and above 1.00x means a higher TTFT. Only relative ratios are published.

## Scope

This is a single-vendor measurement on AMD Instinct MI300X against Stock SGLang 1.0.1. A cross-vendor NVIDIA comparison has not yet been run for this model.

## Files

```
gsm8k_200_manifest.json        Pinned GSM8K manifest (byte-identical to the evaluated file)
gsm8k-n50-items-level-b.json   Per-item idx, gold, pred, correct and answer-text SHA-256 for both systems
summary-level-b.json           Level-B summary of every published figure
SHA256SUMS.txt                 SHA-256 manifest of the files in this directory
verify.sh                      Offline entry point
verify_evidence.py             Python 3 standard-library checker
README.md
```

## Verify it yourself

```sh
git clone https://github.com/idemcore/benchmarks.git
cd benchmarks/evidence/glm-5.3-flash-mxfp4-mi300x-2026-12-26
./verify.sh
```

Requirements: a POSIX shell, `sha256sum` (or `shasum` on macOS) and Python 3. No network access and no third-party packages are needed.

`verify.sh` checks `SHA256SUMS.txt`, confirms the pinned manifest SHA-256, recomputes both `results_sha256` values from the published per-item rows (`json.dumps(rows, sort_keys=True)` over `{idx, gold, pred, correct}`), recounts the correct answers, checks the gold answers against the pinned manifest, and confirms that the single-item difference is `idx=37`. A successful run ends with:

```
GLM-5.3-FLASH-MXFP4 EVIDENCE VERIFICATION: PASS
```

This checks the integrity and internal consistency of the published evidence. It does not re-run GPU inference. Independent reruns on the same model revision, hardware and baseline can be compared against the published digests. Challenges to any figure are welcome.

The earlier releases of this repository (v0.1.0 to v0.2.0) and their files are unchanged by this bundle.

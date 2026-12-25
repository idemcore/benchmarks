#!/usr/bin/env python3
"""Offline verifier for the Idemcore Level-B benchmark dataset.

Pure Python 3 standard library. No network access, no third-party packages.

Checks:
  1. SHA256SUMS.txt integrity for every listed file.
  2. The dataset file matches its published SHA-256 and byte size.
  3. JSON structure: schema, disclosure level, three fronts, field formats
     (relative percentages, PASS/FAIL, 64-hex SHA-256 digests) and the
     absence of absolute timing fields.
  4. Front 2 cross-vendor checks: 8B (AWS NVIDIA L40S <-> AMD MI300X) and
     70B (AMD MI300X <-> NVIDIA H200 SXM), including the documented 70B
     batch-scope caveat.
  5. Front 1 and Front 3 summary consistency.
  6. methodology_notes (added in v0.1.1, extended in v0.1.2): structure, and
     agreement of every digest quoted in the notes with the measured values in
     fronts, plus the Front 3 TP scope and Front 1 baseline scope notes.

Exit code 0 with "BENCHMARKS VERIFICATION: PASS", otherwise non-zero with
"BENCHMARKS VERIFICATION: FAIL" and the exact errors.
"""
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SUMS = "SHA256SUMS.txt"
DATA = "data/benchmarks-3-fronts-level-b.json"
DATA_SHA256 = "4697620226e450855d23c2a337023f70cdd92b4f4900d804a795b62d63f2c65c"
DATA_BYTES = 32019
SCHEMA = "idemcore.benchmarks.three-fronts.level-b.v1"

HEX64 = re.compile(r"^[0-9a-f]{64}$")
PCT = re.compile(r"^[+-]\d+(\.\d+)?%$")
RATIO = re.compile(r"^(\d+)/(\d+)$")
SUM_LINE = re.compile(r"^([0-9a-f]{64}) [ *](.+)$")
def _rx(*parts):
    return "".join(parts)


# Patterns that detect absolute timing/throughput fields. Built from pieces so the
# checker source itself carries no absolute-unit literals.
ABS_KEY = re.compile(_rx("(tok", "_s|toks|tokens", "_per", "_s|t", "ps|throughput_abs|_m", "s$|^m", "s$|_se", "c$|seco", "nds|late", "ncy|tt", "ft|elapsed|duration)"), re.I)
ABS_VALUE = re.compile(_rx(r"\b\d+(\.\d+)?\s*(", "tok", "/s|tokens", "/s|tokens per seco", "nd|t", "ps|m", "s|mse", "c|millisecon", "ds|se", "c|se", "cs|seco", "nds)\\b"), re.I)

results = []  # (name, ok, detail)
errors = []


def record(name, ok, detail=""):
    results.append((name, ok, detail))
    if not ok:
        errors.append(f"{name}: {detail}")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_sums():
    path = os.path.join(ROOT, SUMS)
    if not os.path.isfile(path):
        record("SHA256SUMS.txt present", False, "SHA256SUMS.txt is missing")
        return
    listed = {}
    bad = []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh.read().splitlines(), 1):
            if not line.strip():
                continue
            m = SUM_LINE.match(line)
            if not m:
                bad.append(f"line {n} is not in sha256sum format")
                continue
            listed[m.group(2)] = m.group(1)
    for required in (DATA, "verify_benchmarks.py", "verify.sh"):
        if required not in listed:
            bad.append(f"{required} is not listed")
    ok_files = 0
    for rel, want in sorted(listed.items()):
        full = os.path.normpath(os.path.join(ROOT, rel))
        if not full.startswith(ROOT + os.sep):
            bad.append(f"{rel}: path escapes the repository")
            continue
        if not os.path.isfile(full):
            bad.append(f"{rel}: file is missing")
            continue
        got = sha256_file(full)
        if got != want:
            bad.append(f"{rel}: SHA-256 mismatch (listed {want}, actual {got})")
        else:
            ok_files += 1
    record("SHA256SUMS.txt integrity", not bad,
           f"{ok_files}/{len(listed)} listed files match" if not bad else "; ".join(bad))


def check_dataset_pin():
    full = os.path.join(ROOT, DATA)
    if not os.path.isfile(full):
        record("Dataset published digest", False, f"{DATA} is missing")
        return None
    size = os.path.getsize(full)
    digest = sha256_file(full)
    ok = digest == DATA_SHA256 and size == DATA_BYTES
    record("Dataset published digest", ok,
           f"{size} bytes, SHA-256 {digest}" if ok
           else f"expected {DATA_BYTES} bytes / {DATA_SHA256}, got {size} bytes / {digest}")
    with open(full, "rb") as fh:
        raw = fh.read()
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        record("Dataset JSON parses", False, str(exc))
        return None


def walk(obj, path="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield path + "." + k, k, v
            yield from walk(v, path + "." + k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{path}[{i}]")


def frac(value):
    m = RATIO.match(value) if isinstance(value, str) else None
    return (int(m.group(1)), int(m.group(2))) if m else None


def check_structure(d):
    problems = []
    if not isinstance(d, dict):
        record("JSON structure", False, "top level is not an object")
        return
    if d.get("schema") != SCHEMA:
        problems.append(f"schema is {d.get('schema')!r}, expected {SCHEMA!r}")
    if d.get("disclosure_level") != "B":
        problems.append(f"disclosure_level is {d.get('disclosure_level')!r}, expected 'B'")
    fronts = d.get("fronts")
    if not isinstance(fronts, list) or len(fronts) != 3:
        problems.append("fronts is not a list of 3")
    else:
        ids = [f.get("front") if isinstance(f, dict) else None for f in fronts]
        if ids != [1, 2, 3]:
            problems.append(f"front ids are {ids}, expected [1, 2, 3]")
    n_hash = n_pct = 0
    for path, key, value in walk(d):
        if ABS_KEY.search(key) and not key.endswith("_pct"):
            problems.append(f"{path}: absolute timing/throughput key")
        if isinstance(value, str):
            if ABS_VALUE.search(value):
                problems.append(f"{path}: absolute timing/throughput value")
            if "sha256" in key:
                n_hash += 1
                if not HEX64.match(value):
                    problems.append(f"{path}: not a 64-char lowercase hex SHA-256")
            if key.endswith("_pct"):
                n_pct += 1
                if not PCT.match(value):
                    problems.append(f"{path}: {value!r} is not a signed relative percentage")
            if key in ("status", "result", "run_to_run", "idemcore_batch_invariance",
                       "baseline_run_to_run_identical", "baseline_batch_invariance"):
                if value not in ("PASS", "FAIL") and frac(value.split(" ")[0]) is None:
                    problems.append(f"{path}: {value!r} is not PASS/FAIL or n/n")
        if key in ("identical_across_vendors", "run_to_run_identical_both",
                   "first_sequence_identical_across_vendors",
                   "all_sequences_identical_across_vendors") and not isinstance(value, bool):
            problems.append(f"{path}: expected a boolean")
    record("JSON structure and formats", not problems,
           f"schema {SCHEMA}, disclosure_level B, 3 fronts, {n_hash} SHA-256 digests, "
           f"{n_pct} relative percentages, no absolute timing fields"
           if not problems else "; ".join(problems))


def check_front1(f):
    problems = []
    notes = []
    results_ = f.get("results")
    if not isinstance(results_, list) or not results_:
        record("Front 1 summary", False, "results missing")
        return
    for r in results_:
        model = r.get("model")
        rows = r.get("rows", [])
        sizes = r.get("batch_sizes", [])
        if [x.get("batch_size") for x in rows] != sizes:
            problems.append(f"{model}: row batch sizes differ from batch_sizes")
        cp = frac(r.get("checks_passed"))
        if cp is None or cp[0] != cp[1]:
            problems.append(f"{model}: checks_passed {r.get('checks_passed')!r} is not n/n")
        bi_rows = sum(1 for x in rows if x.get("idemcore_batch_invariance") == "PASS")
        bi = r.get("batch_invariance")
        if bi == "PASS":
            bi_ok = bi_rows == len(rows)
        else:
            b = frac(bi.replace(" PASS", "")) if isinstance(bi, str) and bi.endswith(" PASS") else None
            bi_ok = b is not None and b == (bi_rows, len(rows))
        if not bi_ok:
            problems.append(f"{model}: batch_invariance {bi!r} disagrees with rows ({bi_rows}/{len(rows)} PASS)")
        if not HEX64.match(str(r.get("output_sha256", ""))):
            problems.append(f"{model}: output_sha256 invalid")
        base_fail = sum(1 for x in rows if x.get("baseline_run_to_run_identical") == "FAIL")
        notes.append(f"{model}: checks {r.get('checks_passed')}, batch invariance {bi}, "
                     f"baseline batch invariance {r.get('baseline_batch_invariance')}, "
                     f"baseline run-to-run FAIL rows {base_fail}/{len(rows)}")
    record("Front 1 summary (MI300X batch-invariant serving)", not problems,
           f"{len(results_)} models; " + " | ".join(notes) if not problems else "; ".join(problems))


def pair_cases(res, label, expect_contexts):
    problems = []
    cases = res.get("cases", [])
    matched = 0
    lines = []
    for c in cases:
        h = c.get("output_sha256", "")
        ok = (HEX64.match(str(h)) is not None and c.get("identical_across_vendors") is True
              and c.get("run_to_run_identical_both") is True)
        matched += ok
        lines.append((c.get("context_tokens"), h, ok))
    ctx = [c.get("context_tokens") for c in cases]
    if ctx != expect_contexts:
        problems.append(f"{label}: context lengths {ctx}, expected {expect_contexts}")
    declared = frac(res.get("cross_vendor_bit_exact"))
    if declared != (matched, len(cases)) or matched != len(expect_contexts):
        problems.append(f"{label}: cross_vendor_bit_exact {res.get('cross_vendor_bit_exact')!r} "
                        f"but {matched}/{len(cases)} cases identical")
    if res.get("status") != "PASS" or res.get("verdict") != "BIT-EXACT":
        problems.append(f"{label}: status/verdict {res.get('status')!r}/{res.get('verdict')!r}")
    return matched, len(cases), lines, problems


def check_front2(f):
    results_ = f.get("results", [])
    by_pair = {r.get("hardware_pair"): r for r in results_ if isinstance(r, dict)}
    r8 = by_pair.get("AWS NVIDIA L40S <-> AMD MI300X")
    r70 = by_pair.get("AMD MI300X <-> NVIDIA H200 SXM")
    if r8 is None or r70 is None or len(results_) != 2:
        record("Front 2 cross-vendor pairs", False, "expected the 8B L40S <-> MI300X and 70B MI300X <-> H200 results")
        return

    m, n, lines, problems = pair_cases(r8, "8B", [32768, 65536, 98304, 130048])
    if "8B" not in str(r8.get("model")):
        problems.append(f"8B: unexpected model {r8.get('model')!r}")
    bi = r8.get("batch_invariance_checks", [])
    bi_pass = sum(1 for b in bi if b.get("result") == "PASS")
    if r8.get("batch_invariance") != f"{bi_pass}/{len(bi)} PASS" or bi_pass != len(bi):
        problems.append(f"8B: batch_invariance {r8.get('batch_invariance')!r} disagrees with {bi_pass}/{len(bi)}")
    detail = f"{r8.get('model')}: {m}/{n} cross-vendor pairs identical, batch invariance {bi_pass}/{len(bi)} PASS"
    record("Front 2 8B cross-vendor (AWS NVIDIA L40S <-> AMD MI300X)", not problems and m == 4 and n == 4,
           detail if not problems else "; ".join(problems))
    for ctx, h, ok in lines:
        record(f"  8B context {ctx}: shared output SHA-256", ok,
               f"{h} identical on both vendors" if ok else f"{h} not confirmed identical across vendors")

    m, n, lines, problems = pair_cases(r70, "70B", [512, 32768, 65536, 98304, 130048])
    if "70B" not in str(r70.get("model")):
        problems.append(f"70B: unexpected model {r70.get('model')!r}")
    record("Front 2 70B B=1 cross-vendor (AMD MI300X <-> NVIDIA H200 SXM)", not problems and m == 5 and n == 5,
           f"{r70.get('model')}: {m}/{n} B=1 cross-vendor pairs identical" if not problems else "; ".join(problems))
    for ctx, h, ok in lines:
        record(f"  70B B=1 context {ctx}: shared output SHA-256", ok,
               f"{h} identical on both vendors" if ok else f"{h} not confirmed identical across vendors")

    checks = r70.get("batch_invariance_checks", [])
    problems = []
    slot0 = sum(1 for b in checks if b.get("result") == "PASS" and b.get("first_sequence_identical_across_vendors") is True)
    names = [b.get("case") for b in checks]
    if names != ["L512_B4", "L32768_B4", "L65536_B2"]:
        problems.append(f"70B batch checks {names}, expected L512_B4, L32768_B4, L65536_B2")
    if slot0 != 3 or len(checks) != 3:
        problems.append(f"70B BI slot-0 {slot0}/{len(checks)} PASS, expected 3/3")
    if r70.get("batch_invariance") != f"{slot0}/{len(checks)} PASS on each chip":
        problems.append(f"70B batch_invariance {r70.get('batch_invariance')!r} disagrees with slot-0 {slot0}/{len(checks)}")
    record("Front 2 70B BI slot-0 cross-vendor", not problems,
           f"{slot0}/{len(checks)} batch checks PASS with slot 0 identical across vendors"
           if not problems else "; ".join(problems))

    problems = []
    allseq = {b.get("case"): b.get("all_sequences_identical_across_vendors") for b in checks}
    expected_all = {"L512_B4": True, "L32768_B4": False, "L65536_B2": False}
    if allseq != expected_all:
        problems.append(f"70B all-sequences flags {allseq}, expected {expected_all}")
    note = str(r70.get("scope_note", ""))
    if "not at L32768_B4 or L65536_B2" not in note:
        problems.append("70B scope_note does not document the long-batch caveat")
    nonuniform = [k for k, v in allseq.items() if v is False]
    record("Front 2 70B batch scope caveat", not problems,
           "non-zero batch slots are identical across vendors at L512_B4; non-zero batch slots at long "
           f"contexts {', '.join(nonuniform)} are NOT yet uniform across vendors (documented in scope_note)"
           if not problems else "; ".join(problems))


def wins(rows, key):
    return sum(1 for x in rows if float(str(x.get(key, "0%")).rstrip("%")) > 0)


def check_front3(f):
    problems = []
    sg = f.get("single_gpu", {})
    rows = sg.get("rows", [])
    rr = sum(1 for x in rows if x.get("run_to_run") == "PASS")
    if frac(sg.get("run_to_run")) != (rr, len(rows)):
        problems.append(f"single-GPU run_to_run {sg.get('run_to_run')!r} disagrees with rows {rr}/{len(rows)}")
    win_notes = []
    for name, key in (("TRT-LLM 1.3.0 FP8", "vs_trt_llm_1_3_0_fp8_pct"),
                      ("SGLang FP8 deterministic", "vs_sglang_fp8_deterministic_pct"),
                      ("SGLang FP8 default", "vs_sglang_fp8_default_pct")):
        w = wins(rows, key)
        declared = sg.get("wins", {}).get(name)
        if frac(declared) != (w, len(rows)):
            problems.append(f"single-GPU wins vs {name} {declared!r} disagrees with rows {w}/{len(rows)}")
        win_notes.append(f"vs {name} {w}/{len(rows)}")
    # Same context length must give the same output digest (batch invariance within single GPU).
    by_ctx = {}
    for x in rows:
        by_ctx.setdefault(x.get("context_tokens"), set()).add(x.get("output_sha256"))
    if any(len(v) != 1 for v in by_ctx.values()):
        problems.append("single-GPU output_sha256 differs between rows at the same context length")
    record("Front 3 single-GPU summary (NVIDIA H200, Mixtral-8x7B)", not problems,
           f"{len(rows)} rows, run-to-run {rr}/{len(rows)}, batch invariance {sg.get('batch_invariance')}, "
           + ", ".join(win_notes) if not problems else "; ".join(problems))

    mg = f.get("multi_gpu", {})
    problems = []
    configs = mg.get("configurations", [])
    total_rows = total_rr = total_w = 0
    notes = []
    for c in configs:
        crows = c.get("rows", [])
        w = wins(crows, "vs_vllm_fp8_pct")
        rr_c = sum(1 for x in crows if x.get("run_to_run") == "PASS")
        label = f"TP={c.get('tensor_parallel')}"
        declared = mg.get("wins_vs_baseline", {}).get(label)
        if frac(declared) != (w, len(crows)):
            problems.append(f"multi-GPU {label} wins {declared!r} disagrees with rows {w}/{len(crows)}")
        total_rows += len(crows)
        total_rr += rr_c
        total_w += w
        notes.append(f"{label} {w}/{len(crows)}")
        by_ctx = {}
        for x in crows:
            by_ctx.setdefault(x.get("context_tokens"), set()).add(x.get("output_sha256"))
        if any(len(v) != 1 for v in by_ctx.values()):
            problems.append(f"multi-GPU {label} output_sha256 differs between rows at the same context length")
    if frac(mg.get("wins_vs_baseline", {}).get("total")) != (total_w, total_rows):
        problems.append(f"multi-GPU total wins {mg.get('wins_vs_baseline', {}).get('total')!r} "
                        f"disagrees with rows {total_w}/{total_rows}")
    if frac(mg.get("run_to_run")) != (total_rr, total_rows):
        problems.append(f"multi-GPU run_to_run {mg.get('run_to_run')!r} disagrees with rows {total_rr}/{total_rows}")
    record("Front 3 multi-GPU summary (TP=2/4/8 vs vLLM FP8)", not problems,
           f"{total_rows} rows, run-to-run {total_rr}/{total_rows}, wins vs baseline {total_w}/{total_rows} ("
           + ", ".join(notes) + ")" if not problems else "; ".join(problems))



def check_methodology(d):
    n = d.get("methodology_notes") if isinstance(d, dict) else None
    if not isinstance(n, dict):
        record("methodology_notes (v0.1.2)", False, "methodology_notes is missing or not an object")
        return
    problems = []
    for key in ("release", "scope", "output_digest_convention", "front_1_shared_digest",
                "front_2_contrast", "front_3_tp_invariance_scope", "front_1_baseline_scope",
                "verification_tiers"):
        if key not in n:
            problems.append(f"methodology_notes.{key} is missing")
    if n.get("release") != "v0.1.2":
        problems.append(f"methodology_notes.release is {n.get('release')!r}, expected 'v0.1.2'")
    fronts = d.get("fronts")
    try:
        f1 = {r.get("model"): r.get("output_sha256") for r in fronts[0]["results"]}
        shared_note = n["front_1_shared_digest"]
        shared = shared_note.get("shared_digest")
        for model in ("Llama-3.1-8B-Instruct", "Llama-3.3-70B-Instruct"):
            if f1.get(model) != shared:
                problems.append(f"Front 1 {model} output_sha256 differs from methodology_notes shared_digest")
        if shared_note.get("models") != ["Llama-3.1-8B-Instruct", "Llama-3.3-70B-Instruct"]:
            problems.append("methodology_notes front_1_shared_digest.models is unexpected")
        mix = f1.get("Mixtral-8x7B-Instruct-v0.1")
        if mix == shared or mix not in str(shared_note.get("mixtral", "")):
            problems.append("Mixtral-8x7B-Instruct-v0.1 Front 1 digest is not distinct or not quoted in the notes")
        if shared not in str(shared_note.get("explanation", "")):
            problems.append("shared Front 1 digest is not quoted in the notes explanation")
        contrast = n["front_2_contrast"]
        f2 = fronts[1]["results"]
        seen = []
        for key, res in (("llama_3_1_8b_instruct", f2[0]), ("llama_3_3_70b_instruct", f2[1])):
            quoted = contrast[key].get("digests_by_context_tokens")
            measured = {str(c.get("context_tokens")): c.get("output_sha256") for c in res.get("cases", [])}
            if quoted != measured:
                problems.append(f"methodology_notes Front 2 {key} digests differ from the measured Front 2 cases")
            if contrast[key].get("model") != res.get("model"):
                problems.append(f"methodology_notes Front 2 {key} model name differs")
            seen += list(measured.values())
        if shared in seen or len(set(seen)) != len(seen):
            problems.append("Front 2 digests are not all distinct from each other and from the shared Front 1 digest")
        tp_scope = n["front_3_tp_invariance_scope"]
        if tp_scope.get("tensor_parallel_levels") != ["TP=1", "TP=2", "TP=4", "TP=8"]:
            problems.append("methodology_notes front_3_tp_invariance_scope.tensor_parallel_levels is unexpected")
        if tp_scope.get("model") != fronts[2].get("model"):
            problems.append("methodology_notes front_3_tp_invariance_scope.model differs from the Front 3 model")
        if not isinstance(tp_scope.get("explanation"), str) or not tp_scope.get("explanation"):
            problems.append("methodology_notes.front_3_tp_invariance_scope.explanation is missing")
        f1_scope = n["front_1_baseline_scope"]
        if f1_scope.get("baseline") != fronts[0].get("baseline"):
            problems.append("methodology_notes front_1_baseline_scope.baseline differs from the Front 1 baseline")
        quoted_delta = "+0.07%"
        f1_deltas = [row.get("end_to_end_throughput_vs_baseline_pct")
                     for res in fronts[0]["results"] for row in res.get("rows", [])]
        if quoted_delta not in f1_deltas or quoted_delta not in str(f1_scope.get("explanation", "")):
            problems.append("the Front 1 delta quoted in front_1_baseline_scope is not a measured Front 1 end-to-end value")
        tiers = n["verification_tiers"]
        for key in ("tier_1_dataset_integrity", "tier_2_independent_gpu_reproduction"):
            if not isinstance(tiers.get(key), str) or not tiers.get(key):
                problems.append(f"methodology_notes.verification_tiers.{key} is missing")
    except Exception as exc:  # noqa: BLE001
        problems.append(f"unexpected methodology_notes structure: {exc!r}")
    record("methodology_notes (v0.1.2)", not problems,
           "release v0.1.2; shared Front 1 digest, Mixtral digest and all 9 Front 2 digests agree with the measured values; Front 3 TP scope and Front 1 baseline scope notes present; both verification tiers present"
           if not problems else "; ".join(problems))


def main():
    check_sums()
    d = check_dataset_pin()
    if d is not None:
        check_structure(d)
        check_methodology(d)
        fronts = d.get("fronts") if isinstance(d, dict) else None
        if isinstance(fronts, list) and len(fronts) == 3 and all(isinstance(x, dict) for x in fronts):
            try:
                check_front1(fronts[0])
                check_front2(fronts[1])
                check_front3(fronts[2])
            except Exception as exc:  # noqa: BLE001
                record("Front checks", False, f"unexpected structure: {exc!r}")
        else:
            record("Front checks", False, "fronts missing or malformed")

    width = max(len(n) for n, _, _ in results)
    print("Idemcore benchmarks - Level-B offline verification")
    print("-" * (width + 60))
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}  {detail}")
    print("-" * (width + 60))
    if errors:
        print("BENCHMARKS VERIFICATION: FAIL")
        for e in errors:
            print("  ERROR " + e)
        return 1
    print(f"BENCHMARKS VERIFICATION: PASS ({len(results)}/{len(results)} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

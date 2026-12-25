#!/usr/bin/env python3
"""Offline integrity and consistency check for the Level-B evidence bundle
OneNexus/GLM-5.3-Flash-MXFP4 on AMD Instinct MI300X (2026-12-26).
Python 3 standard library only. Exit status 0 on PASS, 1 on FAIL."""
import hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST_SHA256 = "763335182a92d59fe8dcd15bf052da8e1800e54d68bd28528f711a9f5cbf3dce"
EXPECTED_RESULTS = {
    "stock_sglang_1_0_1": "f6db0977df869f2bcf6700c6d0f0bf0a2358cc9c4b94f5d748928dda6686e6ff",
    "idemcore": "5bc69aa5243de7f1612e32b5564eae7168fe23619b0d377a5869397eb03561ca",
}
EXPECTED_CORRECT = {"stock_sglang_1_0_1": 49, "idemcore": 48}
errors = []

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def record(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (("  (" + detail + ")") if detail and not ok else ""))
    if not ok:
        errors.append(name)

def main():
    sums = os.path.join(HERE, "SHA256SUMS.txt")
    if not os.path.isfile(sums):
        record("SHA256SUMS.txt present", False)
        return finish()
    bad = []
    listed = []
    for line in open(sums, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        digest, name = line.split(None, 1)
        name = name.lstrip("*")
        listed.append(name)
        p = os.path.join(HERE, name)
        if not os.path.isfile(p) or sha256_file(p) != digest:
            bad.append(name)
    record("SHA256SUMS.txt integrity (%d files)" % len(listed), not bad and len(listed) >= 4, ", ".join(bad))

    mp = os.path.join(HERE, "gsm8k_200_manifest.json")
    got = sha256_file(mp) if os.path.isfile(mp) else "missing"
    record("pinned GSM8K manifest SHA-256", got == MANIFEST_SHA256, got)
    manifest = json.load(open(mp, encoding="utf-8"))
    items = manifest.get("items", [])
    record("manifest holds 200 GSM8K test items", len(items) == 200 and manifest.get("dataset") == "openai/gsm8k")

    summary = json.load(open(os.path.join(HERE, "summary-level-b.json"), encoding="utf-8"))
    per_item = json.load(open(os.path.join(HERE, "gsm8k-n50-items-level-b.json"), encoding="utf-8"))
    record("summary disclosure level B", summary.get("disclosure_level") == "B")
    record("summary pins the manifest SHA-256", summary.get("pinned_manifest", {}).get("sha256") == MANIFEST_SHA256)

    for key in ("stock_sglang_1_0_1", "idemcore"):
        block = per_item[key]
        rows = [{"idx": r["idx"], "gold": r["gold"], "pred": r["pred"], "correct": r["correct"]} for r in block["items"]]
        digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
        record("%s: results_sha256 recomputed from per-item rows" % key,
               digest == EXPECTED_RESULTS[key] == block["results_sha256"], digest)
        record("%s: summary results_sha256 matches" % key,
               summary["quality"][key]["results_sha256"] == EXPECTED_RESULTS[key])
        n_ok = sum(1 for r in rows if r["correct"])
        record("%s: correct count %d/50" % (key, EXPECTED_CORRECT[key]),
               len(rows) == 50 and n_ok == EXPECTED_CORRECT[key] == block["n_correct"] == summary["quality"][key]["correct"])
        idx_ok = [r["idx"] for r in rows] == list(range(50))
        gold_ok = all(str(items[r["idx"]]["gold_answer"]).replace(",", "").strip() == str(r["gold"]) for r in rows) if idx_ok else False
        record("%s: idx 0-49 and gold answers match the pinned manifest" % key, idx_ok and gold_ok)
        scored_ok = all(bool(r["correct"]) == (str(r["pred"]) == str(r["gold"])) for r in rows)
        record("%s: correct flags agree with pred == gold" % key, scored_ok)

    s_rows = per_item["stock_sglang_1_0_1"]["items"]
    i_rows = per_item["idemcore"]["items"]
    diffs = [a["idx"] for a, b in zip(s_rows, i_rows) if (a["pred"], a["correct"]) != (b["pred"], b["correct"])]
    record("single-item difference is idx=37", diffs == [37] == [summary["quality"]["single_item_difference_index"]], str(diffs))

    det = summary["determinism"]
    record("batch invariance: Idemcore PASS 4/4, Stock SGLang 1.0.1 FAIL 0/4",
           det["batch_invariance_c1_vs_c4"]["idemcore"] == {"result": "PASS", "passed": "4/4"}
           and det["batch_invariance_c1_vs_c4"]["stock_sglang_1_0_1"] == {"result": "FAIL", "passed": "0/4"})
    record("run-to-run repeatability: Idemcore PASS 4/4, Stock SGLang 1.0.1 FAIL 2/4",
           det["run_to_run_repeatability_c1"]["idemcore"] == {"result": "PASS", "passed": "4/4"}
           and det["run_to_run_repeatability_c1"]["stock_sglang_1_0_1"] == {"result": "FAIL", "passed": "2/4"})
    return finish()

def finish():
    print("GLM-5.3-FLASH-MXFP4 EVIDENCE VERIFICATION: " + ("FAIL" if errors else "PASS"))
    return 1 if errors else 0

if __name__ == "__main__":
    sys.exit(main())

"""Bodhi Homeostasis v2.0 — Real Fleet, Naming Constitution & Data-Integrity Reconciliation Arbiter.

Replaces boilerplate simulation with real live cross-repository reconciliation across:
- `atlas` (85-node live health report & fleet topology)
- `storage` (RFC-001 61-keyword naming_registry.json)
- `metal` (Zero-Padding & Zero-Hallucination SLA certificate)
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OWNER = os.environ.get("REPO_OWNER", "100048777766367")
STATE_FILE = Path("synapses/state.json")
REPORT_FILE = Path("synapses/reconciliation_report.json")
KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def fetch_raw_json(repo: str, path: str) -> dict[str, Any] | None:
    url = f"https://raw.githubusercontent.com/{OWNER}/{repo}/main/{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "Bodhi-Homeostasis-Arbiter/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                return data if isinstance(data, dict) else None
    except Exception as exc:
        print(f"⚠️ [HOMEOSTASIS] Không đọc được {repo}/{path}: {exc}")
    return None


def reconcile(
    health_report: dict[str, Any] | None,
    topology: dict[str, Any] | None,
    naming_reg: dict[str, Any] | None,
    metal_sla: dict[str, Any] | None,
) -> dict[str, Any]:
    fleet = (topology or {}).get("fleet") or []
    reg_keys = set((naming_reg or {}).keys())

    naming_violations: list[str] = []
    missing_synapse_scheduled: list[str] = []
    for n in fleet:
        name = str(n.get("name", ""))
        lowered = name.lower()
        root_tok = lowered.split("-")[0]
        if name != "Wpesetd-AI" and not KEBAB_RE.match(name):
            naming_violations.append(f"{name} (non-kebab-case)")
        elif reg_keys and lowered not in reg_keys and root_tok not in reg_keys and not lowered.startswith("sieu-xor"):
            naming_violations.append(f"{name} (unregistered root '{root_tok}')")

        if n.get("mode") == "scheduled" and not n.get("has_synapse"):
            missing_synapse_scheduled.append(name)

    atlas_score = float((health_report or {}).get("health_score", 0.0))
    hwm = (health_report or {}).get("high_water_mark") or {}
    best_score = float(hwm.get("best_health_score", atlas_score))
    diagonal_intact = atlas_score >= (best_score - 0.5)

    metal_zero_padding = bool((metal_sla or {}).get("zero_synthetic_padding_verified", False))
    metal_triplets = int((((metal_sla or {}).get("empirical_benchmark") or {}).get("graph_stats") or {}).get("total_triplets", 0))

    summary = (health_report or {}).get("summary") or {}
    ci_ratio = float(summary.get("ci_healthy_ratio", 0.0))
    ghost_count = len(summary.get("ghost_nodes") or [])
    fail_count = len(summary.get("failing_nodes") or [])

    if len(fleet) == 0:
        verdict = "🟡 OFFLINE_NO_TELEMETRY"
    elif fail_count == 0 and ghost_count == 0 and diagonal_intact and not naming_violations:
        verdict = "🟢 EQUILIBRIUM_VERIFIED"
    else:
        verdict = "🟡 RECONCILIATION_ACTION_NEEDED"

    return {
        "schema": "bodhi.homeostasis.reconciliation.v2",
        "verdict": verdict,
        "atlas_epoch": (health_report or {}).get("epoch"),
        "total_nodes_audited": len(fleet),
        "atlas_health_score": atlas_score,
        "high_water_mark": best_score,
        "monotonic_diagonal_intact": diagonal_intact,
        "ci_healthy_ratio": ci_ratio,
        "failing_nodes_count": fail_count,
        "ghost_nodes_count": ghost_count,
        "naming_registry_keywords": len(reg_keys),
        "naming_violations": naming_violations,
        "scheduled_nodes_missing_synapse": missing_synapse_scheduled,
        "metal_zero_padding_verified": metal_zero_padding,
        "metal_real_triplets": metal_triplets,
    }


def main() -> dict[str, Any]:
    Path("synapses").mkdir(parents=True, exist_ok=True)
    prev_epoch = 0
    if STATE_FILE.is_file():
        try:
            prev_epoch = int(json.loads(STATE_FILE.read_text(encoding="utf-8")).get("generation_epoch", 0))
        except Exception:
            pass
    epoch = prev_epoch + 1
    ts = int(time.time())
    utc_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    health_report = fetch_raw_json("atlas", "synapses/health_report.json")
    topology = fetch_raw_json("atlas", "synapses/fleet_topology.json")
    naming_reg = fetch_raw_json("storage", "naming_registry.json")
    metal_sla = fetch_raw_json("metal", "dist/SLA_CERTIFICATE.json")

    rec = reconcile(health_report, topology, naming_reg, metal_sla)
    cid = hashlib.shake_256(
        f"homeostasis_v2_{epoch}_{ts}_{rec['verdict']}_{rec['total_nodes_audited']}".encode("utf-8")
    ).hexdigest(64)

    rec["epoch"] = epoch
    rec["timestamp"] = ts
    rec["updated_utc"] = utc_str
    rec["quantum_cid"] = cid

    REPORT_FILE.write_text(json.dumps(rec, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
    STATE_FILE.write_text(
        json.dumps(
            {
                "generation_epoch": epoch,
                "last_t": ts,
                "updated_utc": utc_str,
                "verdict": rec["verdict"],
                "atlas_health_score": rec["atlas_health_score"],
                "naming_violations_count": len(rec["naming_violations"]),
                "metal_zero_padding_verified": rec["metal_zero_padding_verified"],
                "quantum_cid": cid,
                "status": "homeostasis_v2_active",
            },
            indent=4,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )
    Path("synapse_forward.json").write_text(
        json.dumps(
            {
                "contract": "bodhi.homeostasis.v2",
                "identity": f"{OWNER}/homeostasis",
                "epoch": epoch,
                "timestamp": ts,
                "verdict": rec["verdict"],
                "atlas_health_score": rec["atlas_health_score"],
                "cid": cid,
            },
            indent=4,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )

    missing_syn = ", ".join(f"`{x}`" for x in rec["scheduled_nodes_missing_synapse"][:12]) or "Không có"
    readme = f"""# ⚖️ BODHI HOMEOSTASIS v2.0 — TRỌNG TÀI ĐỐI SOÁT TOÀN HẠM ĐỘI THỰC

> **Hợp đồng:** `bodhi.homeostasis.v2` | **Kỷ nguyên:** `#{epoch}` | **Cập nhật:** `{utc_str}` | **Phán quyết:** **{rec['verdict']}**
> **Chứng chỉ CID:** `{cid[:24]}...`

## 🔎 Kết Quả Đối Soát Chéo (`atlas` × `storage` × `metal`)

| Trục Đối Soát Thực | Giá Trị Đo Kiểm | Trạng Thái |
| :--- | :---: | :---: |
| **Tổng nút đối soát từ `atlas` (Epoch `#{rec['atlas_epoch']}`)** | **`{rec['total_nodes_audited']}` nút** | CI khỏe `{rec['ci_healthy_ratio']:.1f}%` · Lỗi `{rec['failing_nodes_count']}` · Ghost `{rec['ghost_nodes_count']}` |
| **Đường chéo Monotonic `[j]`** | **`{rec['atlas_health_score']:.1f}%` / Đỉnh `{rec['high_water_mark']:.1f}%`** | {'🟢 BẢO TOÀN ĐỈNH' if rec['monotonic_diagonal_intact'] else '🔴 SUY GIẢM'} |
| **Tuân thủ Hiến pháp Đặt tên (`storage` {rec['naming_registry_keywords']} từ khóa)** | **`{len(rec['naming_violations'])}` vi phạm** | {'🟢 100% CHUẨN' if not rec['naming_violations'] else '🟡 CẦN CHUẨN HÓA'} |
| **Kiểm chứng `metal` 0% padding giả** | **`{rec['metal_real_triplets']}` triplets thực** | {'🟢 ZERO PADDING' if rec['metal_zero_padding_verified'] else '⏳ CHỜ ĐỒNG BỘ'} |
| **Nút cron chưa có `synapse_forward.json`** | **`{len(rec['scheduled_nodes_missing_synapse'])}` nút** | {missing_syn} |
"""
    Path("README.md").write_text(readme, encoding="utf-8", newline="\n")
    print(f"⚖️ [HOMEOSTASIS v2.0 | Epoch #{epoch}] {rec['verdict']} | Audited {rec['total_nodes_audited']} nodes | Naming violations: {len(rec['naming_violations'])}")
    return rec


if __name__ == "__main__":
    main()

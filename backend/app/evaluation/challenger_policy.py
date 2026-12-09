"""Fail closed on unverified vintages, before reading labels or running a model."""
from .temporal import load_point_in_time


def inspect_inputs(dataset, manifest=None):
    doc = load_point_in_time() if manifest is None else manifest
    policy = doc["challenger_policy"]
    roles = ("release_text", "market_labels")
    if policy["version"] != 1 or dataset not in policy["inputs"]:
        raise ValueError(f"no supported challenger input contract for {dataset!r}")
    bindings = policy["inputs"][dataset]
    sources = {s["id"]: s for s in doc["sources"]}
    blockers = []
    for role in roles:
        ids = bindings.get(role)
        if not isinstance(ids, list) or not ids:
            raise ValueError(f"{dataset}: missing provenance for {role}")
        for sid in ids:
            src = sources.get(sid)
            if not src or dataset not in src.get("datasets", []) or not src.get("used_in_benchmark"):
                raise ValueError(f"{dataset}: unbound {role} source {sid!r}")
            # A provider capability or a file timestamp is not proof of an
            # as-of snapshot. The bundled contract contains no frozen vintages.
            status = src.get("point_in_time", "unknown")
            blockers.append({"role": role, "source": sid, "status": status,
                             "reason": "known_ex_post" if status == "ex_post" else "no_verified_vintage",
                             "available_at": src.get("available_at")})
    return {"dataset": dataset, "policy_version": 1, "scope": "bundled_snapshot_only",
            "retrospective_only": True, "strict_allowed": False, "blockers": blockers}

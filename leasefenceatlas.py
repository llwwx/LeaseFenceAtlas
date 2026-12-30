"""Reject stale resource operations after a lease handoff."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

__version__ = "0.1.0"


def num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("expected finite number")
    return float(value)


def integer(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise ValueError(f"expected integer between {lo} and {hi}")
    return value


def rows(data, key):
    value = data[key]
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"{key} must be a list of objects")
    return value


def report(ok, summary, details):
    return {"schema_version": 1, "ok": bool(ok), "summary": summary, "details": details}


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


PROJECT = "LeaseFenceAtlas"
TAGLINE = "Reject stale resource operations after a lease handoff."


def _restore(snapshot):
    """Restore accepted high-water marks even for released or expired leases."""
    if not isinstance(snapshot, dict) or snapshot.keys() != {"as_of", "resources"}:
        raise ValueError("checkpoint needs as_of and resources")
    timestamp = integer(snapshot["as_of"], 0, 10**12)
    high = {}
    leases = {}
    for item in rows(snapshot, "resources"):
        resource = item["resource"]
        if not isinstance(resource, str) or not resource or resource in high:
            raise ValueError("invalid checkpoint resource")
        token = integer(item["token"], 1, 10**12)
        high[resource] = token
        if item.keys() == {"resource", "token"}:
            continue
        if (
            item.keys() != {"resource", "token", "owner", "expires"}
            or not isinstance(item["owner"], str)
            or not item["owner"]
        ):
            raise ValueError("invalid checkpoint lease")
        expires = integer(item["expires"], timestamp + 1, 10**12)
        leases[resource] = (item["owner"], token, expires)
    return timestamp, high, leases


def _snapshot(timestamp, high, leases):
    resources = []
    for resource, token in sorted(high.items()):
        record = {"resource": resource, "token": token}
        lease = leases.get(resource)
        if lease is not None and timestamp < lease[2]:
            record.update(owner=lease[0], expires=lease[2])
        resources.append(record)
    return {"as_of": timestamp, "resources": resources}


def analyze(data, base_dir):
    last, high, leases = _restore(data["checkpoint"]) if "checkpoint" in data else (-1, {}, {})
    errors = []
    trace = []
    for i, e in enumerate(rows(data, "events")):
        time = integer(e["time"], 0, 10**12)
        r = e["resource"]
        o = e["owner"]
        f = integer(e["token"], 1, 10**12)
        kind = e["kind"]
        if (
            time < last
            or any(not isinstance(x, str) or not x for x in (r, o))
            or kind not in ("acquire", "renew", "release", "use")
        ):
            raise ValueError("invalid lease event")
        last = time
        cur = leases.get(r)
        active = cur is not None and time < cur[2]
        matches = active and cur[:2] == (o, f)
        err = None
        if kind in ("acquire", "renew"):
            exp = integer(e["expires"], time + 1, 10**12)
            if kind == "acquire":
                if active:
                    err = "lease_already_active"
                elif f <= high.get(r, 0):
                    err = "nonincreasing_fence"
                else:
                    leases[r] = (o, f, exp)
                    high[r] = f
            elif not matches:
                err = "renew_without_active_lease"
            elif exp <= cur[2]:
                err = "renew_without_extension"
            else:
                leases[r] = (o, f, exp)
        elif not matches:
            err = "stale_or_unowned_resource"
        elif kind == "release":
            del leases[r]
        if err:
            errors.append({"index": i, "reason": err, "resource": r, "time": time, "token": f})
        trace.append(
            {
                "index": i,
                "kind": kind,
                "resource": r,
                "owner": o,
                "token": f,
                "time": time,
                "pass": err is None,
            }
        )
    if not trace:
        raise ValueError("need lease events")
    result = report(
        not errors,
        {"events": len(trace), "resources": len(high), "violations": len(errors)},
        {"trace": trace, "violations": errors},
    )

    if "checkpoint" in data:
        result["details"]["checkpoint"] = _snapshot(last, high, leases)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=TAGLINE)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON input")
    parser.add_argument("--json", action="store_true", help="machine-readable JSON")
    ns = parser.parse_args(argv)
    try:
        data = json.loads(
            ns.input.read_text(encoding="utf-8"),
            object_pairs_hook=_object,
            parse_constant=_constant,
        )
        if not isinstance(data, dict):
            raise ValueError("input must be JSON object")
        result = analyze(data, ns.input.parent)
        rendered = json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2)
    except (ValueError, KeyError, TypeError, OverflowError, OSError, RecursionError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2
    if ns.json:
        print(rendered)
    else:
        print(f"{PROJECT}  |  {'PASS' if result['ok'] else 'REVIEW'}")
        for key, val in result["summary"].items():
            print(f"  {key:<26} {val}")
        print("  use --json for diagnostic details")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

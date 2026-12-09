"""Correlate fictional compiler symbol map reports without opening a binary."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9.]{0,79}")
ADDRESS = re.compile(r"0x[0-9a-fA-F]{1,16}")
TOOLS = {"fixture-linker", "fixture-exports", "fixture-debugmap"}
ABI_FIELDS = {"c", "stdcall", "unknown"}


def address(value):
    if not isinstance(value, str) or not ADDRESS.fullmatch(value):
        raise ValueError(f"expected 64-bit hex address, got {value!r}")
    return int(value, 16)


def require(obj, fields):
    if not isinstance(obj, dict) or set(obj) != set(fields):
        raise ValueError(f"expected keys {', '.join(fields)}")


def valid_name(name):
    return isinstance(name, str) and NAME.fullmatch(name)


def normalize(build):
    require(build, ("layout", "reports"))
    if not isinstance(build["layout"], dict) or not build["layout"]:
        raise ValueError("missing layout")
    bounds = []
    for section, row in build["layout"].items():
        if not valid_name(section):
            raise ValueError("invalid section name")
        require(row, ("origin", "length"))
        origin, length = address(row["origin"]), address(row["length"])
        if not length or origin + length > 2**64:
            raise ValueError("invalid section bounds")
        bounds.append((origin, origin + length, section))
    bounds.sort()
    if any(left[1] > right[0] for left, right in zip(bounds, bounds[1:])):
        raise ValueError("overlapping address ranges cannot produce unique offsets")
    if not isinstance(build["reports"], list):
        raise ValueError("reports must be a list")
    tools = set()
    maps = defaultdict(lambda: defaultdict(set))
    for report in build["reports"]:
        require(report, ("tool", "symbols"))
        tool = report["tool"]
        if not isinstance(tool, str) or tool not in TOOLS or tool in tools:
            raise ValueError("unexpected or duplicate tool")
        tools.add(tool)
        if not isinstance(report["symbols"], list):
            raise ValueError("symbols must be a list")
        for symbol in report["symbols"]:
            require(symbol, ("address", "name", "abi", "anchor"))
            location, name, abi, anchor = (symbol[k] for k in ("address", "name", "abi", "anchor"))
            if not valid_name(anchor) or (name is not None and not valid_name(name)):
                raise ValueError("invalid symbol name or logical anchor")
            if not isinstance(abi, str) or abi not in ABI_FIELDS:
                raise ValueError("invalid ABI convention")
            absolute = address(location)
            found = [((section, absolute - start)) for start, end, section in bounds if start <= absolute < end]
            if len(found) != 1:
                raise ValueError("symbol address falls outside the declared layout")
            maps[found[0]][tool].add((anchor, name, abi))
    if tools != TOOLS:
        raise ValueError("expected all three synthetic tool reports; use an empty symbols list if stripped")
    return maps


def summarize(row):
    anchors = sorted({a for claims in row.values() for a, _, _ in claims})
    observed = sorted({name for claims in row.values() for _, name, _ in claims if name is not None})
    abi = sorted({a for claims in row.values() for _, _, a in claims if a != "unknown"})
    reliable = len(anchors) == 1 and len(row) >= 2 and len(abi) <= 1
    return {"anchors": anchors, "name_inventory": observed, "abi_assertions": abi,
            "reporters": sorted(row), "eligible": reliable}


def compare(data):
    require(data, ("schema", "baseline", "candidate"))
    if type(data["schema"]) is not int or data["schema"] != 1:
        raise ValueError("unsupported schema")
    old, new = normalize(data["baseline"]), normalize(data["candidate"])
    result = []
    for section, offset in sorted(old.keys() | new.keys()):
        key = section, offset
        left = summarize(old[key]) if key in old else None
        right = summarize(new[key]) if key in new else None
        changes = []
        if left is None or right is None:
            status, reason = "unpaired", "No claim at the same section-relative offset in the other layout."
        elif not left["eligible"] or not right["eligible"]:
            status, reason = "ambiguous", "Requires two reporting tools, a single logical anchor and no conflicting ABI per snapshot."
        elif left["anchors"] != right["anchors"]:
            status, reason = "ambiguous", "Relative locations match but logical anchors differ; no rename was inferred."
        else:
            status = "correlated"
            reason = "Same relative location corroborated by consistent anchor assertions."
            left_names, right_names = set(left["name_inventory"]), set(right["name_inventory"])
            if left_names != right_names:
                changes.append({"kind": "name-observation-change", "added": sorted(right_names - left_names),
                                "removed": sorted(left_names - right_names)})
            if left["abi_assertions"] and right["abi_assertions"] and left["abi_assertions"] != right["abi_assertions"]:
                changes.append({"kind": "abi-assertion-change", "baseline": left["abi_assertions"],
                                "candidate": right["abi_assertions"]})
            if not left["abi_assertions"] or not right["abi_assertions"]:
                changes.append({"kind": "abi-unverified"})
        result.append({"section": section, "offset": hex(offset), "status": status,
                       "reason": reason, "baseline": left, "candidate": right, "changes": changes})
    return {"schema": 1, "locations": result}


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path)
    parser.add_argument("--strict", action="store_true", help="exit 1 if any location is unpaired or ambiguous")
    args = parser.parse_args()
    try:
        with args.reports.open("rb") as handle:
            data = handle.read(524289)
        if len(data) > 524288:
            raise ValueError("input too large")
        result = compare(json.loads(data.decode("utf-8"), object_pairs_hook=no_duplicates))
    except (ValueError, OSError, RecursionError) as error:
        parser.exit(2, f"error: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return int(args.strict and any(row["status"] != "correlated" for row in result["locations"]))


if __name__ == "__main__":
    raise SystemExit(main())

# Symbol Alias Inventory Lab

Compare three fictional compiler-tool reports across rebased symbol maps. A linker map, export inventory, and debug map may name the same location differently, or say nothing when symbols were stripped. This tool inventories those observations without opening or analyzing any executable.

## Run

Use Python 3.10+ from the repository root. No packages, binaries, compiler, or connectivity are required.

```sh
python3 inventory.py reports.json
python3 inventory.py reports.json --strict
python3 -m unittest -v
```

See expected.json for the first output. Strict mode exits 1 when a location is ambiguous or unpaired (the sample intentionally includes both). Invalid inputs exit 2; a valid non-strict report exits 0.

## Demo and model

- At text+0x10, the absolute addresses differ but the offsets and logical anchors match; the report preserves the common alias, the different names, and the stated ABI change.
- At text+0x20, multiple logical anchors prevent correlation. No name or ABI changes are inferred there.
- At text+0x30, only one side has a claim. It remains unpaired.

The schema includes baseline and candidate section layouts plus three named independent *fictional* reporters. Hex addresses are compared only after normalization to section-relative locations. Overlapping address ranges, out-of-bounds addresses, and duplicate reporters are rejected. Two distinct reporters per snapshot and consistent fixture-defined anchors are required to correlate. Anchors are a corroboration check, never used to search across locations. A null name means unobserved, not evidence a symbol was removed. An unknown ABI is explicitly unverified; names and ABI labels are reported, not checked against instructions.

## Limits

Relocated or reordered routines with changed offsets are not matched. Identical offsets and declared anchors are evidence, not proof two routines implement identical behavior. Examples are invented (no extracted binaries, executable loading, tracing, public targets, or network). The small assertion vocabulary does not implement any real ABI or symbol format.

AI-assisted portfolio reference using synthetic data and local CLI integration tests.

## Local CI intake

Start `python3 stream.py --inbox inbox` on Linux. Put a trusted normalized comparison document in `inbox/maps.json` (copy `reports.json` to try it), then send `{"reports":"maps.json"}` plus a newline. Save a new export and repeat the request without restarting the process. Responses show the report byte digest, mapping status summary, and full evidence. The schema expects normalized sidecar JSON; this is not a parser for arbitrary compiler outputs. Discuss why forcing a match for every offset improves apparent coverage but increases false correspondences when code shifts.

Each JSON line receives one flushed reply before EOF. `accepted: true` means a valid request and report, not necessarily a passing decision. Malformed requests return `accepted: false` without killing the process. Only bounded JSON events and flat regular filenames in the trusted Linux inbox are allowed; symlink endpoints are rejected. This local tool is not a funded/deployed service and does not run external tools or access the network. The original batch interface is unchanged.

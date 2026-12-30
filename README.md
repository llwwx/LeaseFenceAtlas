<div align="center">

<img src="assets/banner.svg" alt="LeaseFenceAtlas · A repeated token fails and the next higher token is accepted" width="100%">

**Replay lease events across log rotations without losing the highest fencing token for an expired or released resource.**

**English** · [简体中文](README.zh-CN.md) · [Actions](https://github.com/llwwx/LeaseFenceAtlas/actions/workflows/ci.yml)

[Quick start](#quick-start) · [Integration](#integration) · [Input and output](#input-and-output) · [CLI reference](#cli-reference) · [Development](#development)

</div>

A free resource can still have a fencing history. Carry the last checkpoint into the next file to catch a stale token on the first new request.

## One minute · Resume after a log rotation

The previous file ended at time 4 after resource `r` released token 7. With that `checkpoint`, a second acquisition using 7 fails. The later acquisition with 8 succeeds.

Run from the checkout with Python 3.11+. No install needed.

```bash
python leasefenceatlas.py examples/resume_lease.json --json
```

[Input](examples/resume_lease.json) · [Full report](examples/resume_lease.report.json) · Exit `1` · `details.checkpoint`

```json
{"as_of": 6, "resources": [{"resource": "r", "token": 8, "owner": "b", "expires": 10}]}
```

Start with `"checkpoint":{"as_of":0,"resources":[]}`. Pass `details.checkpoint` to the next segment. Each resource keeps its highest accepted token. Active leases also include owner and expiry. Timestamps cannot precede `as_of`, and tied events follow file order. The checkpoint carries accepted state, including expired or released token history. Check each segment’s violations separately and use trusted, consecutive log segments.

<img src="assets/demo.svg" alt="resume_lease.json · LeaseFenceAtlas terminal output and exit 1" width="100%">

## Why LeaseFenceAtlas?

- A lease expires at the instant of use.
- A previous owner writes late.
- A stale token returns after renewal.

<img src="assets/concept.svg" alt="A repeated token fails and the next higher token is accepted" width="100%">

At time 5 the rejected request leaves the stored high-water mark at **7**. The accepted request at time 6 writes **8**, owner `b` and expiry 10 into the next checkpoint.

## Quick start

Run the script directly from the checkout with **Python 3.11+**. The runtime uses only the standard library.

```bash
python leasefenceatlas.py examples/clean.json
python -m pip install .
leasefenceatlas examples/clean.json --json
```

The next command intentionally exits with code 1. Inspect the report to see why the example needs review.

```bash
leasefenceatlas examples/flagged.json
```

## How it works

An acquisition requires an idle resource and a token higher than every earlier accepted token for that resource. The owner and token must both match an active lease to renew, release or use it. Renewal must extend the old expiry. At `time == expires` the lease is already inactive.

## Integration

### A single change that triggers review

Modify the passing example in memory. The original file stays intact.

```python
import json
from pathlib import Path
from leasefenceatlas import analyze

path = Path("examples/clean.json")
payload = json.loads(path.read_text(encoding="utf-8"))
assert analyze(payload, path.parent)["ok"]
payload["events"][1]["time"] = 4
report = analyze(payload, path.parent)
assert not report["ok"]
print(report["summary"])
```

Expected summary

```json
{
  "events": 4,
  "resources": 1,
  "violations": 1
}
```

### CI check

After installation, use a passing fixture for the job and save the JSON for inspection. Replace the path with your input to enforce the same check.

```bash
leasefenceatlas examples/clean.json --json > report.json
```

## Input and output

Order the nonempty `events` list by nondecreasing integer `time`, keeping list order for ties. Each event needs nonempty `resource` and `owner` strings, a positive integer `token` and a `kind` of `acquire`, `renew`, `release` or `use`. Acquisition and renewal require integer `expires` greater than `time`. Times are nonnegative. All times and tokens are capped at 10¹².

The table describes [clean.json](examples/clean.json) and [flagged.json](examples/flagged.json). Counts in parentheses give collection sizes. A dash marks an omitted field.

| Input field | clean | flagged |
| --- | --- | --- |
| `events` | array (4) | array (3) |

The report contains `schema_version`, a boolean `ok`, measures in `summary` and supporting evidence in `details`.

| Summary field | clean | flagged |
| --- | --- | --- |
| `events` | `4` | `3` |
| `resources` | `1` | `1` |
| `violations` | `0` | `1` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## CLI reference

```text
leasefenceatlas [-h] [--version] [--json] input
```

Use `--json` for structured output, `--version` for the installed version and `-h` for help.

| Exit | Meaning |
| ---: | --- |
| 0 | The input passed the configured check. |
| 1 | A valid input needs review. Inspect `details`. |
| 2 | Usage or input error. Read stderr before retrying. |

## Scope and limits

This offline replay assumes a trustworthy event log. It cannot synchronize clocks, enforce leases at runtime or verify that a storage service rejected stale writes.

## Related work

[The Chubby lock service](https://research.google/pubs/the-chubby-lock-service-for-loosely-coupled-distributed-systems/) describes a distributed locking system. LeaseFenceAtlas checks a declared single-owner protocol locally and provides no lock server.

## Development

<img src="assets/badges.svg" alt="Python 3.11+, no dependencies, v0.1.0, Ruff 0.17.8, 0BSD" height="22">

The [workflow](.github/workflows/ci.yml) checks Python 3.11 and 3.12 on Linux, Windows and macOS. In a fresh environment, run these commands from the repository root in Bash.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[Tests](tests/) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## License

[Zero-Clause BSD (0BSD)](LICENSE)

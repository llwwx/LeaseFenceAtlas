# LeaseFenceAtlas

**Reject stale resource operations after a lease handoff.**

![Actual fixture results](assets/demo.svg)

[中文说明](README.zh-CN.md) · [Input examples](examples/) · [Tests](tests/) · [License](LICENSE)

## Why

Replay a declared single-owner lease protocol using monotonic timestamps and increasing fencing tokens per resource. Verify acquisitions, renewals, releases and operation eligibility at the exact half-open expiry boundary.

## Quick start

Python 3.11+, no runtime dependencies, GPU, API keys, or network calls.

```bash
python -m pip install .
leasefenceatlas examples/clean.json
leasefenceatlas examples/flagged.json --json
```

Or run without installing: `python leasefenceatlas.py examples/clean.json`.

## Input contract

events ordered by nondecreasing integer time, with resource, owner, token positive int and kind acquire/renew/release/use; acquire/renew require expires>time. Events at identical time follow list order. See [clean](examples/clean.json) and [flagged](examples/flagged.json).
The analysis API returns a JSON-serializable report with `schema_version`, `ok`, `summary`, and `details`.

```python
import json
from pathlib import Path
from leasefenceatlas import analyze

path = Path("examples/clean.json")
result = analyze(json.loads(path.read_text(encoding="utf-8")), path.parent)
print(result["summary"])
```

## Real outputs (synthetic inputs)

### Clean fixture

```text
events: 4
resources: 1
violations: 0
exit: 0
```
### Flagged fixture

```text
events: 3
resources: 1
violations: 1
exit: 1
```


Exit codes: **0** means policy passed, **1** means valid input flagged a policy failure, **2** means invalid input.
Use `--json` for automation; reports are also committed in `examples/`.

## Limits

Offline reference semantics, not a distributed lock service. Operations use explicit token and owner; no clock synchronization guarantee. Acquisition while any previous lease is active is invalid.

## Development

```bash
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```

The workflow tests Linux, Windows, and macOS after installing a built wheel. See [CONTRIBUTING](CONTRIBUTING.md).
No remote services or physical devices are required. Licensed 0BSD.

## Related work

[The Chubby lock service](https://research.google/pubs/the-chubby-lock-service-for-loosely-coupled-distributed-systems/) is an established distributed locking system. This utility implements a small offline lease/fence reference checker, not a lock server.

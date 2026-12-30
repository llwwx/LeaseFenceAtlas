<div align="center">

<img src="assets/banner.zh-CN.svg" alt="LeaseFenceAtlas · 复用旧令牌失败，后续更高的令牌被接受" width="100%">

**跨日志轮转回放租约记录，保留已到期或已释放资源的最高隔离令牌，发现令牌复用。**

[English](README.md) · **简体中文** · [持续集成](https://github.com/llwwx/LeaseFenceAtlas/actions/workflows/ci.yml)

[快速开始](#快速开始) · [集成示例](#集成示例) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [开发验证](#开发验证)

</div>

资源空闲时仍有令牌历史。将上一段检查点带入新文件，可在下一次请求到来时识别重复使用的令牌号。

## 一分钟上手 · 日志轮转后继续检查

上一份日志在时刻 4 结束，资源 `r` 已释放令牌 7。带上这一 `checkpoint` 后，再次使用 7 获取租约会失败，后续使用 8 的请求可以成功。

在仓库根目录使用 Python 3.11+，无需安装。

```bash
python leasefenceatlas.py examples/resume_lease.json --json
```

[完整输入](examples/resume_lease.json) · [完整报告](examples/resume_lease.report.json) · 退出码 `1` · `details.checkpoint`

```json
{"as_of": 6, "resources": [{"resource": "r", "token": 8, "owner": "b", "expires": 10}]}
```

首次可设置 `"checkpoint":{"as_of":0,"resources":[]}`，后续将 `details.checkpoint` 作为下一段的输入。每项资源保留已接受的最高令牌，仍有效时还记录持有者与过期时间。事件不得早于 `as_of`，同一时间按文件顺序处理。断点保留已接受的状态，包括已释放或过期资源的令牌历史。请用可信、连续的日志分段，并分别核查每段的违规记录。

<img src="assets/demo.zh-CN.svg" alt="resume_lease.json 的终端结果及退出码 1" width="100%">

## 为什么用 LeaseFenceAtlas

- 使用时租约刚好到期。
- 旧持有者延迟写入。
- 续租后仍使用过期令牌。

<img src="assets/concept.zh-CN.svg" alt="复用旧令牌失败，后续更高的令牌被接受" width="100%">

时间 5 的请求被拒，历史最高值仍是 **7**。时间 6 的请求被接受，下一断点记录令牌 **8**、持有者 `b` 和到期时间 10。

## 快速开始

在仓库根目录使用 **Python 3.11 或更高版本** 即可运行，只需标准库。

```bash
python leasefenceatlas.py examples/clean.json
python -m pip install .
leasefenceatlas examples/clean.json --json
```

下一条命令预期返回退出码 1。查看报告即可定位触发复核的原因。

```bash
leasefenceatlas examples/flagged.json
```

## 工作原理

获取租约时，资源必须空闲，令牌须大于该资源此前接受过的所有令牌。续租、释放或使用资源时，所有者和令牌都须匹配有效租约。续租必须延长原到期时间。当 `time == expires` 时租约已失效。

## 集成示例

### 只改一处，验证判定边界

在内存中修改通过检查的样例，观察判定如何改变。原文件保持不变。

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

预期摘要

```json
{
  "events": 4,
  "resources": 1,
  "violations": 1
}
```

### 持续集成检查

安装后可在流水线中运行通过样例并保存 JSON 报告。将输入路径换成自己的文件即可执行相同检查。

```bash
leasefenceatlas examples/clean.json --json > report.json
```

## 输入与输出

`events` 列表非空，按整数 `time` 非降序排列，同一时刻按列表顺序处理。每项包含非空字符串 `resource` 和 `owner`、正整数 `token`，以及 `kind`（`acquire`、`renew`、`release` 或 `use`）。获取和续租需提供大于 `time` 的整数 `expires`。时间非负，时间和令牌的上限均为 10¹²。

下表列出 [clean.json](examples/clean.json) 和 [flagged.json](examples/flagged.json) 的字段。括号内为集合大小，横线表示该样例未提供此字段。

| 输入字段 | clean | flagged |
| --- | --- | --- |
| `events` | 数组 (4) | 数组 (3) |

报告包含版本 `schema_version`、布尔判定 `ok`、摘要 `summary` 和明细 `details`。以下为两份样例的实测摘要。

| 摘要字段 | clean | flagged |
| --- | --- | --- |
| `events` | `4` | `3` |
| `resources` | `1` | `1` |
| `violations` | `0` | `1` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## 命令行参考

```text
leasefenceatlas [-h] [--version] [--json] input
```

使用 `--json` 输出结构化报告，`--version` 查看版本，`-h` 显示帮助。

| 退出码 | 含义 |
| ---: | --- |
| 0 | 输入通过了所配置的检查。 |
| 1 | 输入有效，检查结果需要复核。请查看 `details`。 |
| 2 | 命令或输入有误。请查看标准错误流后再试。 |

## 适用范围与限制

离线回放假定事件日志可信，无法同步时钟、在运行时强制执行租约，或验证存储服务确实拒绝了过期写入。

## 相关工作

[The Chubby lock service](https://research.google/pubs/the-chubby-lock-service-for-loosely-coupled-distributed-systems/) 介绍了分布式锁系统。LeaseFenceAtlas 在本地检查声明的单一所有者协议，不提供锁服务。

## 开发验证

<img src="assets/badges.zh-CN.svg" alt="Python 3.11+，零运行依赖，版本 0.1.0，Ruff 0.17.8，0BSD" height="22">

仓库的[工作流](.github/workflows/ci.yml)覆盖 Linux、Windows、macOS 和 Python 3.11、3.12。可在干净的环境中从仓库根目录用 Bash 复核。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[测试](tests/) · [贡献指南](CONTRIBUTING.md) · [更新记录](CHANGELOG.md)

## 许可证

[Zero-Clause BSD (0BSD)](LICENSE)

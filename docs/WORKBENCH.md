# 本地研究工作台

安装 Python 可选依赖并连接已有工作区。浏览器访问 http://127.0.0.1:8765 。

```sh
python -m pip install ".[web]"
mathforge-web --workspace workspace --port 8765
```

左栏搜索任务，选择后可查看 AND-OR 依赖、逐个声明的证明和公理、按序号回看的事件日志。任务控制支持暂停、增加预算、恢复、调整待执行任务优先级、重开已剪枝路线和导入结构化候选。控件操作写入同一 SQLite 事务日志。后台每次恢复最多 32 次领题、300 秒、两个 worker。在线任务受相同订阅与预算检查约束。服务仅监听回环地址，修改请求检查来源和自定义请求头。

React 资源已经随包提供。修改界面后在 dashboard 目录执行 `npm ci` 和 `npm run build`。FastAPI 及工作台为可选模块。

## 调度与工具

- `mathforge run ID --explore` 在剩余额度内重新探索受阻任务。方法指纹绑定渲染后的 Lean 源码。候选先检查相同上下文的既有证书，再尝试具体反例和未失败的策略。`--no-library` 可关闭检索。
- `mathforge search "n * 7 == 7 * n"` 查询当前工作区的同命题证书。`mathforge lookup Nat.add_mul` 在固定工具链中查询真实声明。
- `mathforge find-lemma add_mul --limit 10` 搜索固定 Lean 工具链自带的 Init、Std 定理声明，返回源文件、行号、摘录和永久链接。
- `mathforge inspect-goal "n < n + 1" --tactic omega` 返回 Lean 中间目标和试探结果。该命令只生成研究证据。
- `mathforge conjecture "(n + 1) * (n + 1)"` 用精确有限差分拟合非负整数二次多项式，经 32 个采样点筛选后建立待验证 Mission。
- `mathforge cite ID URL LOCATOR QUOTE` 记录引文位置、摘录和哈希。由操作人核实出处。
- `mathforge import-proof ID --file proof.json` 提交例如 `{"tactic":"grind"}`，后续 `run` 仍须通过验证器。
- `mathforge import-proof ID --claim N --certificate certificate.json` 可在任务间移交证书。导入前按接收方冻结目标复验，运行时再次检验，事件记录源证明哈希。
- `mathforge export ID --out NEW_DIR` 重新验证并导出 Lean、证书、DAG、日志和报告。`mathforge check-packet NEW_DIR --expression "原始表达式"` 可在新工作区按独立给定的目标复验。

每个 worker 在独立尝试目录产生证明。限定证明构造器无需合并可执行补丁；调度器用唯一租约和原子回调提交证明，保留历次失败产物与来源。对同一 claim 的重复证明不覆盖已有证书。

## Formalpedia 外部定理检索

`find-external` 使用本地 [formalpedia-search](https://github.com/dbenbenn/formalpedia-search) 的 `fp.py` 和 `fp.db` 做全文检索。用英文定理名、Lean 声明名或关键词检索。命令读取索引并输出 JSON，查询过程无需联网、Lean 或额外 Python 包。`--env` 默认 `0df444a`，`--limit` 默认 5，最大 50。

```powershell
mathforge find-external "Euler four square identity" --fp-script "C:\Tools\formalpedia-search\fp.py" --fp-data "C:\Tools\fp-data"
```

已有 `fp.db` 时可直接使用。下面的 PowerShell 示例从固定的公开快照下载一个约 38 MB 的元数据分片并构建 FTS5 索引，适合首次试用。可按研究方向增加同一快照的 `index-*.jsonl` 分片。带有定理原文的文件放入其 `statement_path` 对应的位置后，重新构建可增加声明、描述和导入信息的覆盖。无需下载依赖图、完整源码树或向量索引。

```powershell
$fpTool = Join-Path $PWD 'formalpedia-search'
$env:FP_MIRROR = Join-Path $PWD 'fp-mirror'
$env:FP_DATA = Join-Path $PWD 'fp-data'
$fpShard = Join-Path $env:FP_MIRROR 'envs/0df444a'
$fpCommit = 'cb5b299835d3e9e67d8d84cb66eab7343baa9e17'
$fpBase = "https://raw.githubusercontent.com/prove2me/formalpedia/$fpCommit"

git clone https://github.com/dbenbenn/formalpedia-search.git $fpTool
git -C $fpTool checkout --detach e39bfbad050600f60840a32f1d63f7925a865883
New-Item -ItemType Directory -Force $fpShard, $env:FP_DATA | Out-Null
Invoke-WebRequest "$fpBase/MANIFEST.json" -OutFile (Join-Path $env:FP_MIRROR 'MANIFEST.json')
Invoke-WebRequest "$fpBase/envs/0df444a/index-002.jsonl" -OutFile (Join-Path $fpShard 'index-002.jsonl')
python -X utf8 (Join-Path $fpTool 'build_index.py')
mathforge find-external 'Euler four square identity' --fp-script (Join-Path $fpTool 'fp.py') --fp-data $env:FP_DATA
```

结果中的 `upstream_status` 是 Prove2Me 状态。空结果只说明当前索引和过滤条件没有命中。`url` 指向定理页面。`statement_path` 相对于构建该索引的 [Formalpedia 导出快照](https://github.com/prove2me/formalpedia)。只有构建时读到的声明文件才有 `statement_imports`，其内容来自题面，证明可能另有依赖。

比较候选时，先从快照 `MANIFEST.json` 核对完整 Mathlib 提交和 Lean 工具链，再读题面的量词、类型和假设。MathForge 的默认验证器用同版本 Lean，但只加载 `Std`。遇到带 `sorry` 的 `Theorems/` 题面时，按同一快照的索引定位 `ACCEPTED` 且 `proof_type=prove` 的解答文件。复用外部 Lean 工程需要在单独环境中按需取得合法授权的证明及传递依赖，并对独立给定的目标做类型和公理检查。

对于现有自然数语法可表达的目标，可用 `cite` 留存出处，再提交受控 JSON 候选给 `import-proof`，由 `run` 和 `verify` 独立验证。例如，四平方恒等式在整数环取 `a=n+1, b=1, x=y=1, c=d=z=w=0` 后，可在 MathForge 用 `{"tactic":"grind"}` 证明自然数特例 `(n + 2) * (n + 2) + n * n == 2 * ((n + 1) * (n + 1) + 1)`。原定理的 `CommRing` 版本需要 Mathlib。

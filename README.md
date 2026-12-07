# MathForge

MathForge 把数学任务保存为 SQLite 中的目标、候选路线和尝试。CLI 可调用已登录的 Codex，或运行本地确定性基线。每个成功结论附完整 Lean 源码、原命题指纹、编译记录与传递公理列表。

## 快速运行

需要 Python 3.11+、Git 和 elan。运行时仅依赖 Python 标准库。Linux、macOS 和 PowerShell 可在仓库根目录执行以下命令。

```sh
elan toolchain install leanprover/lean4:v4.33.1
python -m pip install .
python -m mathforge init
python -m mathforge mission create --file examples/mission.json
```

复制最后一行的 mission ID，替换下面的 `ID`。示例同时验证加法零元和严格后继，再用桥接定理证明原始合取。

```sh
python -m mathforge run ID --dry-run
python -m mathforge run ID --max-tasks 2
python -m mathforge status ID
python -m mathforge resume ID --max-workers 2 --max-wall-time 180
python -m mathforge graph ID --format mermaid
python -m mathforge verify ID
python -m mathforge report ID --format markdown
```

`--workspace PATH` 放在子命令之前，用来切换 SQLite 与产物目录。可从另一个终端执行 `stop ID`，用 `resume ID` 继续。创建时的 `--budget` 限制整个任务的累计领题次数，`run --max-tasks` 限制单轮，`resume --extra-budget N` 增加累计额度。中止的尝试也计数。任务超过 30 秒未续租可由下一次运行回收。凭证保存在已提交的 SQLite 记录以及 `workspace/<mission>/<attempt>/`。

## 真实模型和研究范围

```sh
codex login status
python -m mathforge mission create --adapter codex --file examples/mission.json
python -m mathforge run ID --max-wall-time 1800 --max-workers 1
```

适配器要求 Codex CLI 支持 `exec --output-schema --ephemeral --ignore-user-config` 且使用 ChatGPT 登录。Planner 选择直接证明、合取分解或寻找反例，Critic 审查路线，Prover 输出限定策略。每次在线角色请求使用独立只读上下文，输入只含结构化数学任务。模型可能消耗订阅额度，未测得的用量记作 unknown。鉴权、网络、额度或超时错误产生可恢复的检查点。离线可通过回放开发题集的真实响应复验整个闭环。

输入 JSON 含 `title` 和 `expression`。所有命题量化自然数 n；语言支持有限大小自然数常量、加乘、自然数截断减法、等于、不等于、小于、小于等于、and、or 和括号。研究引擎把表达式解析为封闭语法树，再从固定构造器生成 Lean 文本。反例搜索范围为 0 到 63，须用具体见证证明原命题的否定才授予 refuted。

## 验证边界

固定 Lean 4.33.1 编译器提交，默认仅导入 Std。每次生成声明后，以独立的 `example : 原始目标 := result` 执行类型检查，审计 `#print axioms result` 完整输出，在两个新目录分别编译。合取路线先验证子目标，再生成以子目标为参数的桥接定理，并用真实子定理闭合。公理白名单为 propext、Classical.choice、Quot.sound。受控证明片段、进程超时、Lean 心跳与内存限制构成当前边界；宿主同用户进程和数据库属于可信环境。当前版本仅支持固定构造器，通用 Lean 文件需要单独的系统级隔离设计。

可选 Mathlib 由 lean/lakefile.toml 固定。本轮运行只需要工具链自带的 Std。

可选库烟测使用 Mathlib 的正指数幂映射单射定理。已有相应 Lake 缓存时运行 `python -m benchmarks.mathlib_smoke --packages PATH_TO_LAKE_PACKAGES --out workspace/mathlib-smoke.json`。脚本校验各公共依赖 Git 修订，并在两个新的目录编译。首次配置可在 lean 目录运行 `lake update` 和 `lake exe cache get Mathlib/Data/Nat/Basic.lean`。本机已验证缓存的编译器、直接导入模块哈希及公理报告见 benchmarks/results/mathlib-smoke.json。

使用 `--adapter codex-batch` 可在一次订阅请求中取得分解、审查与候选策略，数据库保存结构化响应。子命题、桥接和根目标仍分别验证。公开的一次完整在线实验见 studies/codex-conjunction。

## 复验与开发

```sh
python -m unittest discover -s tests -v
python -m benchmarks.run --workspace workspace/reproduce --out workspace/results --workers 2
python -m benchmarks.run --mode direct --workspace workspace/baseline --out workspace/direct-results
```

真实模型响应、开发题、通过与失败的快照均位于 benchmarks/。重新向模型采样会消耗订阅额度，命令为 `python -m benchmarks.collect workspace/new-proposals.json`。

- [阶段与验收](ROADMAP.md)
- [当前状态与接力](docs/STATUS.md)
- [任务看板](docs/BOARD.md)
- [完整规格](PROJECT_PLAN.md)
- [本地工作台与研究工具](docs/WORKBENCH.md)
- [Formalpedia 外部定理检索与 Windows 配置](docs/WORKBENCH.md#formalpedia-外部定理检索)
- [真实实验和配对消融](docs/EXPERIMENTS.md)

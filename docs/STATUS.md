# 开发状态
## 最新接力

Phase 0、1 的公开 PR 1 已合并。后续迭代实现并测试了 Phase 2 调度、Phase 3 工作台、Phase 4 本地研究工具及 Phase 5 的首个已知结果复现。16 项自动化测试通过。自动任务输入限于受控的一元自然数语言，使用 Std；另有真实 Mathlib 的固定题面复现。通用 Lean/Mathlib 题面、外部数学工程接入与独立盲测集可在此基础上扩展。

公开仓库的 main 已启用 PR 和 test 检查保护。Linux CI 在 512 MiB 设定下报告内核内存不足，调整为单 Lean 线程、2048 MiB 并将资源错误归入检查点后，全部回归及公开平方恒等式的独立复验通过。[修复后的 CI](https://github.com/Anchen0823/MathForge/actions/runs/46904585676)

用于接力的已完成在线任务为 `workspace/batch` 中的 `e80aaafb10a948d6` 与 `workspace/live` 中的 `f23627332287418e`。前者从一次真实 Codex 草案开始，在 9 步内得到两个子目标证书及最终桥接。后者的逐角色运行在 1800 秒保存检查点，再导入前者针对缺失子目标的证书，3 步完成恢复、独立复验和根目标桥接。在线工作区的 SQLite 保留所有尝试。公开接力可查看 studies/codex-conjunction、benchmarks/results/live-checkpoint.json 和 live-resumed.json。

运行说明见 README.md 和 docs/WORKBENCH.md，配对结果见 docs/EXPERIMENTS.md。离线可用 check-packet 复验 studies/successor-square，或用 benchmarks.run 重建整个开发题集。数据库保存累计预算、租约、证明和失败，工作台与 CLI 共用此状态。开发尝试与修正在 docs/ITERATIONS.md。

## Phase 0 / 1 验收记录

GitHub 公开仓库为 Anchen0823/MathForge。基线 c98c94f 完成 Lean 烟测，真实 Codex 回答 decide。核心实现 1f571c5 已从 GitHub 克隆到临时目录，在新建 venv 内安装并通过已安装的 mathforge 命令运行合取任务，9 个调度步骤后获得 verified。

12 道公开开发题的同一批真实订阅响应耗时 129.98 秒。benchmarks/codex-dev.json 保存提示与响应，benchmarks/results/codex 保存逐题证据，benchmarks/results/direct 为同预算单 worker 直接基线。两组上限均为每题 16 步。首轮真实候选 8 题验证、4 题受阻；直接基线 5 题验证、2 题否证、5 题受阻。B08 给出独立子定理与桥接，B07、B11 的具体反例见直接基线。首轮数据为开发集，同一批响应可离线重放。

10 项 unittest 通过，覆盖真实 sorryAx、自定义公理、目标替换、错误见证、循环、并发、过期回调、暂停、预算和恢复。B10 可被 Lean 证明，但 unusedSimpArgs 的诊断导致严格日志解析拒绝；后续针对固定策略修正。失败与恢复的历史快照保留。

调度包已实现失败策略指纹、人工重新开启、跨任务复用及调度对照。B12 在单独追加预算的后续实验中使用 grind 成功，累计 19 次领题。固定 16 步预算的原始结果继续保留。18 道新生成的题目已冻结为独立保留集，尚未用于开发评分。

2026-12-02 初始工作区含中文文件名的完整规格，PROJECT_PLAN.md 保存相同内容。已建立本地仓库。使用宿主已安装的 Lean 4.33.1 和 Lake 5.0.0-src+819816b，匹配本机 Mathlib checkout。模型执行器为 codex-cli 0.163.0，登录方式为 ChatGPT。默认实验采用 Lean 自带 Std；Mathlib 是独立固定的可选依赖。

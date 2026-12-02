# 开发状态
## Phase 0 / 1 验收记录

GitHub 公开仓库为 Anchen0823/MathForge。基线 c98c94f 完成 Lean 烟测，真实 Codex 回答 decide。核心实现 1f571c5 已从 GitHub 克隆到临时目录，在新建 venv 内安装并通过已安装的 mathforge 命令运行合取任务，9 个调度步骤后获得 verified。

12 道公开开发题的同一批真实订阅响应耗时 129.98 秒。benchmarks/codex-dev.json 保存提示与响应，benchmarks/results/codex 保存逐题证据，benchmarks/results/direct 为同预算单 worker 直接基线。两组上限均为每题 16 步。首轮真实候选 8 题验证、4 题受阻；直接基线 5 题验证、2 题否证、5 题受阻。B08 给出独立子定理与桥接，B07、B11 的具体反例见直接基线。首轮数据为开发集，同一批响应可离线重放。

10 项 unittest 通过，覆盖真实 sorryAx、自定义公理、目标替换、错误见证、循环、并发、过期回调、暂停、预算和恢复。B10 可被 Lean 证明，但 unusedSimpArgs 的诊断导致严格日志解析拒绝；后续针对固定策略修正。失败与恢复的历史快照保留。

在线分角色实验正在单独执行，接力查看 workspace/live/id.txt 和同目录 research.db。下一包推进失败策略指纹、人工重新开启、跨任务复用及调度对照。

2026-12-02 初始工作区含中文文件名的完整规格，PROJECT_PLAN.md 保存相同内容。已建立本地仓库。使用宿主已安装的 Lean 4.33.1 和 Lake 5.0.0-src+819816b，匹配本机 Mathlib checkout。模型执行器为 codex-cli 0.163.0，登录方式为 ChatGPT。默认实验采用 Lean 自带 Std；Mathlib 是独立固定的可选依赖。

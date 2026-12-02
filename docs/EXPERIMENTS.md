# 开发题实验 · 2026-12-02

环境为 Windows x86-64、Python 3.14.7、固定 Lean 4.33.1、Std。模型由 codex-cli 0.163.0 使用 ChatGPT 订阅执行。烟测执行器报告 gpt-6.1-terra，批量调用未单独记录模型名；未取得逐题 token 或费用。每组开发题相同，每题上限 16 次领题、90 秒。超时、剪枝和有限搜索无结果均保留为未验证结果。

| 条件 | 已证明 | 已否证 | 未结 | 证据 |
| --- | ---: | ---: | ---: | --- |
| 单 worker，本地直接策略 | 5 | 2 | 5 | benchmarks/results/direct |
| 双 worker，真实模型批量候选回放 | 8 | 0 | 4 | benchmarks/results/codex |
| 双 worker，修正固定 simp 模板并开启失败探索 | 9 | 2 | 1 | benchmarks/results/search |

第三行同时引入了两项改动。B10 首轮在公理报告旁输出未用 simp 参数的诊断。新模板只关闭该固定策略的参数使用提示，公理白名单和完整输出检查保持严格。B07、B11 的模型 Critic 剪掉反例路线，探索器在预算内提交见证，Lean 复验成功。B12 在 16 次领题时停于可恢复状态。每一组均保留完整记录和原始候选。成绩描述这批公开开发题。

## 配对消融

每个条件单独建库，题面、16 步 / 90 秒上限一致。暖库条件先运行同一条真实候选建立种子证书，计时从第二个任务开始。复验会启动真实 Lean。下表为一次本机测量，耗时随并发与缓存变化。

| 题目与条件 | 领题 | 秒 | 根目标 |
| --- | ---: | ---: | --- |
| B08 模型候选，双 worker | 9 | 12.22 | verified |
| B08 同候选，单 worker | 9 | 9.29 | verified |
| B08 保留同一候选的根策略，直接求证 | 3 | 3.63 | verified |
| B08 本地确定性策略，单 worker | 9 | 10.59 | verified |
| B05 暖库，允许同命题检索 | 5 | 5.40 | verified |
| B05 同样暖库，关闭检索 | 7 | 6.08 | verified |

B08 的分解提供两条可审计的子引理，但增加了这个易题的开销。本次两个 worker 的墙钟时间更长。B05 检索节省两次领题，源证书与新证书均可检查。这是重复命题复用测试。

```sh
python -m benchmarks.run --workspace workspace/new-search --out workspace/new-results --workers 2 --explore
python -m benchmarks.ablate --workspace workspace/new-ablation --out workspace/ablation.json
```

原始配对结果及事件见 [ablation.json](../benchmarks/results/ablation.json)。

## 后续恢复与保留集

B12 在独立追加 8 步额度后又领取 3 次任务，grind 通过两次干净编译，累计 19 步。该次实验使用更新的策略与预算，原表继续记录 16 步截止时的状态。[恢复记录](../benchmarks/results/B12-followup.json)

冻结的 holdout-v1.json 有 18 个不同题面。生成种子为 2026120247，UTF-8 / LF 的 SHA-256 为 5507acbc23eb02d5818319850e153bdd9ecaf020129a520eb0ad28c13ab4d927。仅检查了输入语法、唯一性和开发题面交集。后续独立评测可将该文件传给 benchmarks.run 的 --tasks 参数，或显式调用 benchmarks.collect 生成与题集哈希绑定的模型候选。

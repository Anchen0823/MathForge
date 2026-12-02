# 后继平方恒等式的受控复现

## 命题

任意自然数 n 满足 (n + 1)² = n² + 2n + 1。本研究包复现已知恒等式，测试从精确数据提出候选、再以原始全称命题独立复验的流程。

## 方法与证据

输入项为 (n + 1) * (n + 1)。前三项为 1、4、9，二阶差分为 2，给出二次项系数 1，一次项系数 2，常数项 1。系统在 32 个自然数上做精确筛选。采样记录见 mission.json 中的 conjectured 事件。

Lean 声明查询确认 Nat.add_mul 的类型。代数推导可先按分配律展开 (n+1)(n+1)，得 nn+n+n+1，再将中间两项合并。提交的机器证明使用固定策略 grind。在两个新目录里重新生成完整声明，检查原始类型，审计公理 propext、Classical.choice、Quot.sound。完整声明、原始日志和哈希见 certificate.json。完整性复验使用独立传入的原始问题。

```sh
python -m mathforge check-packet studies/successor-square --expression "(n + 1) * (n + 1) == 1 * n * n + 2 * n + 1"
```

## 结论范围

证书覆盖一元自然数上的指定恒等式。样本用于发现候选，Lean 检查覆盖所有自然数。研究使用本项目生成的题面与固定版本 Lean 标准库。

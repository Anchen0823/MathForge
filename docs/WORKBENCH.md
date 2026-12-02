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

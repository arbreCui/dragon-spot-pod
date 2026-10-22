# upstream294 系统工具契约修复候选

这是未应用的修复代码包，不是新的执行 profile，也不授权运行。
本轮两次失败及其封存源码、PLAN、RESULT、OUT 和原临时/保存审查记录均保持不变。

原失败的根因是新增 `rss_ps` 指向 root 拥有的 `/bin/ps`，而 FD 支持文件统一采用当前用户所有权规则。候选仅为精确 `rss_ps` 角色、精确 `/bin/ps` 路径增加独立系统工具契约：root 所有、普通单链接、不可由组或其他用户写、无软链接、只读 FD、完整 SHA 与 current7 前后相符。普通源码、科学输入和运行时仍走原所有权规则。

`candidate_sources.py` 只在内存中生成两份候选文本。它严格核对两份封存源 SHA、补丁 SHA、每个 unified hunk 的上下文/行数/位置，以及候选结果 SHA；不提供落盘、应用补丁或启动 API。`UNAPPLIED.patch` 的历史目标路径只用于确定基准，**不得直接对仓库应用该补丁或覆盖封存文件**。若将来采用，必须创建另行授权的新源码/profile/PLAN 并重新准入。

本机保存态依赖为 `validation/artifacts/a1b2a3-axial-upstream294-permission-{plan,test}-20261023` 及其完整输入依赖。它们不由这个 Git 代码包替代；缺失时检查失败，不能声称已经验证。测试还要求真实非 root 用户、root 拥有的 `/bin/ps` 和 macOS 的原环境。

从项目根运行真实 OS／只读 FD 回归（不创建子进程）：

```sh
sh script/spot-env.sh python3 -B validation/axial_material/repairs/upstream294_system_ps/test_contract.py
```

完整离线 stage 检查只读保存态，禁止创建子进程或执行 native。必须为 `--report` 指定 `/private/tmp` 下尚不存在的 JSON；不能覆盖原证明，例如：

```sh
sh script/spot-env.sh python3 -B validation/axial_material/repairs/upstream294_system_ps/prove_saved_stage.py --report /private/tmp/upstream294-repair-proof-NEW.json
```

离线检查显式把保存 claim 的历史 parent PID 作为 fixture，**不声称当前进程具有该父身份**。仅替换系统工具支持角色验证；其余原 stage 的文件、只读 FD、完整哈希、科学输入、环境与 claim 门实际执行。它不调用 launcher、不创建 OUT 或执行 claim，也不能证明新的工程尝试成功。

原 T/C 中已保存的候选和报告仍绑定其原路径/原 SHA。本代码包是后续可复核版本，候选在内存生成；新的证明另外输出，不改写旧 proof pins。

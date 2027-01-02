# R142：依据真实运行耗时重新分配验证组

目标是维护现有免费 CI 验证容量，不改变游戏、AI、渲染、速度、原生规则或任何实际测试门槛。工作流仍只运行于原公开验证分支 `ci/r23-validation-20261229-utc`；不在 main 新增自动运行工作流。

## 真实耗时与限制

已成功发布的 R135 是唯一正式基准：其验证工作流源于精确 CI commit `8bf02c435db69f0a41c89d18859003f9797560f6`，本次重新读取该文件。R138、R140 和 R141 都未发布，它们只提供实际耗时证据，不构成通过或新历史组。

| 实际 job 日志首末时间差（分钟） | 第一候选 | legacy 候选 | 主历史 | legacy 历史 |
| --- | ---: | ---: | ---: | ---: |
| R135（四项成功） | 30.85 | 30.10 | 38.53 | 37.11 |
| R138（未通过） | — | — | 37.46（旧断言失败） | 41.59（取消） |
| R140（未通过） | 30.67 | 32.19 | 38.57 | 43.34（取消） |
| R141（未通过） | 28.64 | 41.37（取消） | 31.26 | 34.57 |

R141 的原 legacy 候选浏览器成功阶段结束于约 36.95 分钟，再执行移入的 r113 完整历史组 264.444 秒；其最终实际门槛全部打印成功，但平台终态取消，不允许发布。第一候选 28.64 分钟已含 r111 完整组 206.843 秒，原任务部分约 25.20 分钟。R141 表明候选任务的实际负载存在明显时段差异，不能简单将两边各塞一个长组。

按已观测的完整历史组时长进行算术重新分配，R142 与下方布局对应的估计（不是未来耗时保证）：

| 耗时依据 | 第一候选 | legacy 候选 | 主历史 | legacy 历史 |
| --- | ---: | ---: | ---: | ---: |
| R135 | 36.80 | 30.10 | 36.33 | 33.36（另有新加法 parity） |
| R140 保守压力估计 | 36.40 | 32.19 | 36.08 | 38.64 |
| R141 实测重新分配 | 30.80 | 36.96 | 31.66 | 36.43 |
| R138 保守 legacy 历史估计 | — | — | — | 37.94 |

这些估计以真实日志区间和完整组耗时为基础；R140 压力估计保留未发布附加检查的部分耗时，R138 主历史因旧断言失败不能作为完整时长。平台、runner 波动、额外 checkout 或清理耗时仍可能使任务失败。所有实际终态继续严格要求成功。

## 精确无损分配

- 将原 legacy 历史中的完整 `r118_parent`、`r113_parent` 按原相对顺序移至第一候选的原 BROWSER_OUTCOME 之后；先恢复 R118 精确已发布 source/tree/probe，再保持 R113 精确前置 source/tree/probe。移动两个组的内部两步骤字节、端口、命令、原实际输入和超时均不变。
- legacy 候选保持原全部命令和布局，不附加历史组。
- 主历史原先第一完整 `r131_parent` 移至 legacy 历史末尾；明确恢复 R131 发布 source/tree/probe。主历史原 R111 bootstrap 与 r111 组保持原字节，之后各组顺序不变；legacy 原 R89 bootstrap 不变。
- 四个标准 Ubuntu job 各保留 40 分钟硬限制，31 完整历史组分配为 2 / 0 / 12 / 17；所有原 132 条当前实际浏览器命令保持顺序，393 条原字面 `timeout` 守卫完整保留。新增一条当前非运行时代码的 native parity 对照，总计 394，原冻结 R77 与其余历史 native parity 不变。
- 第一候选须通过原 BROWSER_OUTCOME 及两个移入组的 BUILD/HISTORY；legacy 候选原 BROWSER_OUTCOME 不变，主历史和 legacy 历史继续各自强制全部组结果，legacy PARITY_OUTCOME 强制。标准免费四项没有新增 ref、付费 runner、缓存替代或跨 job 共享结果。无论日志是否打印已成功，任一平台终态非成功则不允许发布。

## 静态核验

`scripts/verify-validation-layout-r142.py` 是仅使用 Python 标准库的审查工具；`scripts/validation-layout-r142.json` 固定本次批准的基准与模板指纹。它检查候选 commit/tree 身份、完整模板、原历史组逐字哈希、当前实际浏览器命令原顺序、原字面 timeout 多重集合、四项硬限制及新增代码中性比较，并反向重建已发布 R135 的完整工作流字节哈希。负向自测拒绝八种对硬限制、行尾、旧超时、旧组、R77、预期父、前置来源或必需结果的改动。

```bash
git fetch origin ci/r23-validation-20261229-utc
git show FETCH_HEAD:.github/workflows/temporary-r23-validation.yml > /tmp/dota-validation.yml
python3 scripts/verify-validation-layout-r142.py /tmp/dota-validation.yml \
  --candidate <exact-candidate-commit-sha> --tree <exact-candidate-tree-sha> --self-test
```

本 manifest 只对应 R142 审批范围。未来功能、历史门槛或布局发生真实变化时，须独立审查精确基准和验证证据；禁止以更新指纹绕过失败。静态核验不执行也不替代真实浏览器、native tests、lint、TypeScript、build 或平台终态验证，且不授权重试失败候选。

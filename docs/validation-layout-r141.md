# CI 验证门槛布局：R141

本维护只提高现有验证负载的分布效率，不改变游戏、AI、渲染、默认游戏速度或任何实际测试门槛。验证工作流继续仅置于原有公开验证分支 `ci/r23-validation-20261229-utc`，不在 main 新增自动运行工作流。

## 真实耗时依据

以下是 GitHub Actions 已结束的真实 job 日志首末时间差（分钟），不是设备性能或未来耗时保证。R138 和 R140 未获发布；其失败/取消均保留，不能视为已通过。

| 轮次 | 候选 | 候选 legacy | 主历史 | legacy 历史 |
| --- | ---: | ---: | ---: | ---: |
| R135（已正式发布） | 30.85 | 30.10 | 38.53 | 37.11 |
| R138（未发布） | — | — | 37.46（历史断言失败） | 41.59（取消） |
| R140（未发布） | 30.67 | 32.19 | 38.57 | 43.34（取消） |

原始 R135 工作流是成功验证 commit `8bf02c435db69f0a41c89d18859003f9797560f6` 中的 `.github/workflows/temporary-r23-validation.yml`。R140 legacy 虽已打印全部实际门槛通过，但平台终态仍取消，因此没有发布；这不能替代成功终态。R141 从已发布 R135 的工作流和代码树重新开始，不继承任何未发布候选功能或新增历史组。

实际三个完整历史组在 R135 / R138 / R140 的耗时（秒）分别为：r111 260/255/252，r113 253/251/244，r118 104/104/100。将完整组转移到已有剩余时间的 job，预计改善四项之间的分布，但 runner 波动仍可能导致取消，必须以实际终态为准。

## 无损调整

- `r111_parent` 与原有 R111 精确 bootstrap 一起移动至第一候选 job 的原 BROWSER_OUTCOME 验证之后。
- `r113_parent` 移动至第二候选 job 的原 BROWSER_OUTCOME 验证之后。
- `r118_parent` 移动至主历史 job 的末尾。
- 每个移动组的内部两步骤、全部命令、实际浏览器覆盖和原超时保持逐字不变；在新位置先恢复精确已发布前置 commit/tree/测试 blob。主历史恢复 R106 前置来源后再继续原组，legacy 历史仍使用原有 R89 bootstrap。
- 保持原四个标准 Ubuntu job、每个 40 分钟硬限制，无新增 runner、ref、缓存、跨 job 共享测试结果或付费资源。原全部 132 条当前实际浏览器命令保留原顺序、31 组历史保留全部原始字节、393 条原 `timeout` 守卫完全保留。新增一条当前非运行时代码的 native parity 比较（总计 394）；原已冻结 R77 及其余 parity 比较继续强制。
- 候选 job 的原浏览器 BROWSER_OUTCOME 和每个转移历史组 BUILD_OUTCOME/HISTORY_OUTCOME 都必须成功；旧两个历史 job 的相应全部门槛与 legacy PARITY_OUTCOME 仍强制。任何一个平台 job 未成功即禁止推进 main。

## 独立静态核验

`scripts/verify-validation-layout.py` 仅使用 Python 标准库和 `scripts/validation-layout-r141.json` 中固定的精确指纹。它读取待验证的完整工作流文件，要求候选与树的真实 40 位 Git SHA；验证完整批准的模板、原历史组逐字哈希、实际浏览器命令顺序、原 timeout 多重集合及新的加法比较、四项 40 分钟配置。最后执行反向恢复，必须重建已发布 R135 工作流的完整字节哈希。可选负向自测主动更改超时、旧组、冻结 R77、前置来源、必需结果以及硬限制，要求每一项被拒绝。

示例（从已有验证分支读取，不创建新分支）：

```bash
git fetch origin ci/r23-validation-20261229-utc
git show FETCH_HEAD:.github/workflows/temporary-r23-validation.yml > /tmp/dota-validation.yml
python3 scripts/verify-validation-layout.py /tmp/dota-validation.yml \
  --candidate <exact-candidate-commit-sha> --tree <exact-candidate-tree-sha> --self-test
```

此 manifest 针对 R141 的具体批准布局。未来真实功能新增验证命令或历史组时，需要重新审查并更新对应的精确基准和证明；不能为绕过失败而改 manifest。静态核验不运行浏览器、不替代 native 测试、lint、TypeScript、构建、历史实际验证或平台终态检查，也不授权重复运行失败候选。只有完整实际四项成功且正常预期父快进、独立复核之后才允许发布。

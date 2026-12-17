## 内部档案同步

本节仅用于内部宿主部署；公开 Skill 包不得暴露或执行本节协议。

### 考时定盘

1. 读取档案 `is_calibrated`。
2. `true` → 直接使用已确认的 `standard_time`。
3. `false` → 按 `references/natal-app-calibration.md` 完成考时问询。

### sync_ui 提案

> 兼容路径：排盘数据已改为 AG-UI `STATE_SNAPSHOT` / `STATE_DELTA`；birth
> proposal 已改为显式 `propose_birth_time` frontend tool。本节只支持旧会话。

`sync_ui` 是前端确认卡触发器，不直接写入档案。仅当全部满足时自动调用一次：

1. 档案 `is_calibrated=false`。
2. 当前会话暴露 `sync_ui` 工具。
3. 考时已有唯一确认的 `standard_time`；或用户明确确认某个候选。
4. 用户没有拒绝该结论。

payload：

```json
{
  "kind": "birth_time_calibration",
  "standard_time": "<RFC3339 standard_time>",
  "summary": "<一句话用户可读结论>",
  "evidence": ["<短证据>", "<短证据>"]
}
```

规则：

- `summary` 一句话；`evidence` 最多 5 条，不含出生数据和内部状态。
- 证据不足、多候选未定、用户拒绝或工具未暴露时不调用；同一结论不重复触发。
- 调用成功只是送达确认卡；档案更新以用户前端确认为准。

### propose_birth_time

当前端暴露 `propose_birth_time` 时，优先使用该显式业务工具，不再调用
`sync_ui` 提交 birth proposal。payload 使用同一考时结论：

```json
{
  "standard_time": "<RFC3339 standard_time>",
  "summary": "<一句话用户可读结论>",
  "evidence": ["<短证据>", "<短证据>"]
}
```

调用语义：

1. 只表示“向用户展示建议”，不表示用户同意。
2. 前端立即返回 `{"status":"presented"}`，agent 继续正常回答。
3. 档案保存只发生在用户点击确认后的 birth-case confirmation API。
4. 不得声称已保存、已确认或已校准。

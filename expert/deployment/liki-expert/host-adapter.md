## 内部档案同步

本节仅用于内部宿主部署；公开 Skill 包不得暴露或执行本节协议。

### 考时定盘

1. 读取档案 `is_calibrated`。
2. `true` → 直接使用已确认的 `standard_time`。
3. `false` → 按 `references/natal-app-calibration.md` 完成考时问询。

### propose_birth_time

`propose_birth_time` 是唯一的考时确认卡工具。payload 使用考时结论：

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

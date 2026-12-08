# B 交接 · WARN 三条出口补齐（P07 / FR-035 / FR-040）

- 分支：`feature/b-warn-api-exit`（基于 `main @ e999012`）
- 提交范围：`applications/serializers.py`（+3 计算字段）、`applications/tests.py`（+11 测试）、本完成记录
- 合并预检：`git merge-tree --write-tree HEAD main` 无冲突（分支直接基于最新 main）

## 给 A 的一句话结论

A 复核 §3 指出的「三条 WARN 只有函数定义 + 单测直调、无 API 出口」缺口已补齐：申请详情 `GET /api/applications/{id}/` 现返回 `declaration_hint` / `ground_safety_hint` / `attachment_hint`，文案逐字取自 `rules.selfcheck_warnings()`，全部 WARN/INFO 不产生 BLOCK，`rules.py` 零 diff。

## 核销命令（一条即可）

```bash
docker compose exec -T backend python manage.py test applications.tests.WarnApiExitTests -v 2
# 实测 11/11 OK
```

## 三条出口对照

| 字段 | 触发 | level / code | 未触发时 |
|---|---|---|---|
| `declaration_hint` | 六项选填要素有空 | WARN / `DECLARATION_INCOMPLETE` | INFO「申报要素已填写完整」 |
| `ground_safety_hint` | 未勾选地面安全 | WARN / `GROUND_SAFETY_UNCONFIRMED` | INFO「地面安全事项已确认」 |
| `attachment_hint` | 有附件 | WARN / `ATTACHMENT_ARCHIVED` | INFO「暂无上传附件，无需留档提示」 |

## 门禁与文档同步建议

- B1 实测 157/157（原 146 + 11）；B2 14/14、B3 20/20、B4 43/43；DB 零残留。
- 契约 V1.5 §6.2.6 与 §7 P07 的「未接 API 出口」描述更新为已接入，主表/映射行数不变。
- `fr-trace.md` FR-035/040 转「已覆盖」（FR-036 仍待 D 前端对照表）。
- README / 测试报告 / 覆盖矩阵门禁数字由 A 按全量实测统一重设。
- D 联调：前端自检区直接读三个字段渲染，无需复制文案；附件上传仍不改变预审结论展示。

签署：B（待签署）

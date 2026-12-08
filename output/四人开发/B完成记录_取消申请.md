# B 完成记录 · 取消申请（DAS-CXL-002 §2.1）

- 任务：POST /api/applications/{id}/cancel-hard/ 硬删除取消接口
- 基线：main @ 7d83fed（A 已集成 C/D 分支、门禁 361/361）
- 分支：feature/cxl-b-backend
- 口径：K-01~K-06、红线 1~5

## 实现要点

- 新增 @action(detail=True, methods=["post"], url_path="cancel-hard")，权限沿用默认 IsAuthenticated。
- 权限：非本人且非管理员返回 403（用全局 get_object_or_404 避免 queryset 误判为 404）；未登录 401；不存在 404。
- 入参：cancel_reason 必填、strip 后非空、长度 ≤ 200，否则 400。
- 范围：submitted / approved / rejected / returned / expired 五态可取消；draft 返回 400 提示直接删除草稿；cancelled 等其他态返回 409。
- 并发：transaction.atomic() + LOCK_APPLICATION(pk) advisory lock + select_for_update() 重读，锁内二次校验状态。
- 删除：收集附件明细（id / original_name / sha256）后，物理文件 file.delete(save=False)，再 application.delete() 级联删除 Attachment / ReviewRecord / DroneInfo；不走 transition()。
- 审计：application.cancel_hard，显式 target_type=applications.flightapplication / target_id=str(pk)，detail 含 cancel_reason / status_before / application_no / title / attachments / operator_role / operator_username；OperationLog.actor=SET_NULL 保证账号删除后日志保留。
- 通知：本人取消 → 全体管理员与审核人员；管理员代取消 → 申请者本人 + 其他管理员；level=WARN，标题含申请标题与受理编号。
- 响应：200 {detail, id, application_no, status_before, cancelled_at(ISO)}。
- 既有 /cancel/ 软标记接口未改。

## 实测

```
docker compose exec -T backend python manage.py test applications.tests.CancelHardTests -v 1
Ran 14 tests ... OK
```

覆盖：401 / 400（缺原因、空原因、草稿）/ 403（他人、reviewer）/ 404 / 五态成功 /
附件+审核记录+物理文件删除 / OperationLog detail 齐全 / 响应字段 / 两类通知 /
actor 删除后日志保留。

## 会签与对齐

- A：契约 V1.5 回填 cancel-hard 入出参与错误码（400/401/403/404/409）。
- C：通知对象与 WARN 级别按 K-04 会签。
- D：前端「取消申请（删除）」按钮字段名 cancel_reason、必填 ≤200 字。

签署：B（待签署） / A（待签署）

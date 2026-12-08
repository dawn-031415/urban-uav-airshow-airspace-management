# B 完成记录 · 取消/审核员后端测试与清理（DAS-CXL-002 §2.3）

- 任务：补单测覆盖权限/状态/审计/通知/停用启用，测后无残留
- 分支：feature/cxl-b-backend

## 新增断言

- CancelHardTests（applications/tests.py）：14 项——401 / 400（缺原因、空原因、草稿）/ 403（他人、reviewer）/ 404 / 五态成功 / 附件+审核记录+物理文件删除 / OperationLog detail / 响应字段 / 两类通知 / actor 删除后日志保留。
- ReviewerManagementTests（accounts/tests.py）：9 项——reviewer 403 / 匿名 401 / admin 创建即可登录 / 密码不出参 / 用户名重复 400 / 停用→无法登录→启用恢复 / reviewer 不能停自己 / 三动作 OperationLog / 停用不改 registration_status。

## 数据清理

- 两组测试均用 Django TestCase 事务回滚，测试账号与应用不留库。
- 附件物理文件用 tempfile.mkdtemp + override_settings(MEDIA_ROOT) 隔离，tearDown 删除临时目录，无磁盘残留。
- 不依赖 F9 残留申请，不污染 verify_demo / verify_api。

## 实测

```
B1: docker compose exec -T backend python manage.py test accounts compliance applications -v 1
Ran 123 tests ... OK   # 基线 100 + 新增 23
```

签署：B（待签署） / A（待签署）

# B 完成记录 · 管理员审核员管理（DAS-CXL-002 §2.2）

- 任务：管理员创建审核员、停用/启用（GET/POST /api/auth/reviewers/、POST /api/auth/reviewers/{id}/activate|deactivate/）
- 基线：main @ 7d83fed
- 分支：feature/cxl-b-backend
- 口径：K-07~K-09、红线 6

## 实现要点

- 新增 ReviewerCreateSerializer：username / password(write_only) / real_name，固定 role=reviewer、user_type=personal、is_active=True、registration_status=approved；不复用 RegisterSerializer（后者强制 applicant + 待审核）。
- 新增 ReviewerView（GET 列表 / POST 创建），permission_classes=[IsAuthenticated, IsAdmin]；reviewer 调用 403、匿名 401。
- 新增 ReviewerStatusView（POST activate/deactivate），IsAdmin；停启用只改 is_active，不改 registration_status；本期不做删除与改密。
- 三动作均写 OperationLog：account.reviewer.create / deactivate / activate，detail 含目标用户名与状态。
- 停用/启用发 WARN 通知给目标审核员。
- 密码 write_only，创建响应与列表均不出现 password 字段。
- urls.py 注册路由并更新文件头注释。

## 实测

```
docker compose exec -T backend python manage.py test accounts.tests.ReviewerManagementTests -v 1
Ran 9 tests ... OK
```

覆盖：reviewer 403 / 匿名 401 / admin 创建后可直接登录 / 密码不出参 / 用户名重复 400 /
停用→无法登录→启用恢复 / reviewer 不能停自己 / 三动作 OperationLog /
停用不改 registration_status。

## 会签与对齐

- A：契约 V1.5 回填三个端点与错误码。
- D：前端审核员卡片字段名（username / password / real_name）与状态切换按钮。

签署：B（待签署） / A（待签署）

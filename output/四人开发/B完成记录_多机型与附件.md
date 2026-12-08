# B 完成记录 · FR-031/032 后端校验与附件类别（DAS-CXL-002 §2.5）

- 任务：总架数一致性校验 + 两类附件类别 + 迁移，不复制判定逻辑
- 分支：feature/cxl-b-backend
- 口径：K-15~K-20、红线 9

## 实现要点

- FlightApplicationSerializer.validate() 增加 drone_total == sum(drones[].quantity) 校验；不等返回 400 且错误含合计值。局部更新未提供 drones 时按实例已存机型行计算，避免误判；drones 为空时不阻断（与既有验证脚本兼容）。
- Attachment.Category 新增 pilot_license（飞行员资格证）、uav_license（无人机许可证/适航证明）；生成 0006_alter_attachment_category.py，仅 choices 变更、无表结构变更。
- 未向 ATTACHMENT_TO_MATERIAL 添加映射；rules.py 零改动。附件不进入 verified_material_codes()。
- 沿用既有上传端点 /api/applications/{id}/attachments/ 与 MIME/扩展/SHA-256 校验；新增类别可上传、经既有下载端点下载；无效类别 400。

## 实测

```
docker compose exec -T backend python manage.py test applications.tests.DroneTotalAndCategoryTests -v 1
Ran 6 tests ... OK
B1: test accounts compliance applications → 通过后复跑
verify_api 20/20；verify_demo 14/14
残留检查：FlightApplication.objects.count()=0
```

覆盖：合计一致创建多行 / 合计不一致 400 / 全量更新替换机型并复核合计 /
两类新类别上传+SHA-256+下载 / 新类别不在 M 映射 / 无效类别 400。

## 会签与对齐

- A：契约 V1.5 字段说明与枚举定名（pilot_license / uav_license）。
- C：不映射 M 编码，已断言新类别不在 ATTACHMENT_TO_MATERIAL。
- D：下拉值与 400 错误文案一致。

签署：B（待签署） / A（待签署）

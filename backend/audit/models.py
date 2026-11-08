"""audit 应用：系统操作日志（只增不改不删）。"""
from django.conf import settings
from django.db import models


class OperationLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                              on_delete=models.SET_NULL, related_name="op_logs",
                              verbose_name="操作人")
    action = models.CharField("动作标识", max_length=64)   # 如 application.submit
    target_type = models.CharField("目标实体", max_length=32, blank=True)
    target_id = models.CharField("目标主键", max_length=32, blank=True)
    detail = models.JSONField("变更明细", null=True, blank=True)
    ip = models.GenericIPAddressField("来源 IP", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "audit_operationlog"
        indexes = [
            models.Index(fields=["-created_at"]),
            models.Index(fields=["actor", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.action} {self.target_type}:{self.target_id}"

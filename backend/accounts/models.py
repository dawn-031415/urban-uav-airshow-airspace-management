"""accounts 应用：自定义用户模型。

⚠️ settings.py 中必须设置 AUTH_USER_MODEL = "accounts.User"，
且该设置必须在项目第一次 migrate 之前生效。
"""
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        APPLICANT = "applicant", "申请者"
        REVIEWER = "reviewer", "审核人员"
        ADMIN = "admin", "管理员"

    class UserType(models.TextChoices):
        PERSONAL = "personal", "个人"
        ORGANIZATION = "organization", "单位"

    real_name = models.CharField("姓名", max_length=50)
    role = models.CharField("角色", max_length=16,
                            choices=Role.choices, default=Role.APPLICANT)
    user_type = models.CharField("主体类型", max_length=16,
                                 choices=UserType.choices,
                                 default=UserType.PERSONAL)
    org_name = models.CharField("单位名称", max_length=128, blank=True)
    credit_code = models.CharField("统一社会信用代码", max_length=18,
                                   blank=True, null=True, unique=True)
    phone = models.CharField("手机号", max_length=20,
                             blank=True, null=True, unique=True)

    class Meta:
        db_table = "accounts_user"
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(user_type="organization") | models.Q(org_name__gt=""),
                name="ck_user_org_name_required",
            )
        ]

    @property
    def is_reviewer(self) -> bool:
        return self.role in (self.Role.REVIEWER, self.Role.ADMIN)

    @property
    def is_admin(self) -> bool:
        return self.role == self.Role.ADMIN

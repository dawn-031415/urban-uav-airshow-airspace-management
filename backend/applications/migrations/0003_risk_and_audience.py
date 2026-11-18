"""风险评分与合规预审所需的字段。

参考《江西省一体化低空运行管理服务平台》riskScore 算法，补充：
- is_night / expected_audience：风险因子输入
- risk_score / risk_level / risk_factors：风险评估引擎输出
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("applications", "0002_alter_flightapplication_application_no"),
    ]

    operations = [
        migrations.AddField(
            model_name="flightapplication",
            name="is_night",
            field=models.BooleanField("是否夜间飞行", default=False),
        ),
        migrations.AddField(
            model_name="flightapplication",
            name="expected_audience",
            field=models.IntegerField(
                "预计观众人数", default=0,
                help_text="用于风险评分与材料核验，0 表示未采集"),
        ),
        migrations.AddField(
            model_name="flightapplication",
            name="risk_score",
            field=models.IntegerField("风险评分", null=True, blank=True),
        ),
        migrations.AddField(
            model_name="flightapplication",
            name="risk_level",
            field=models.CharField(
                "风险等级", max_length=16,
                choices=[
                    ("unrated", "未评级"),
                    ("low", "低"),
                    ("medium", "中"),
                    ("high", "高"),
                    ("critical", "极高"),
                ],
                default="unrated"),
        ),
        migrations.AddField(
            model_name="flightapplication",
            name="risk_factors",
            field=models.JSONField("风险因子明细", null=True, blank=True),
        ),
    ]

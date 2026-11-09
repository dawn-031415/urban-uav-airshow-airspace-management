"""GeoJSON 与 GEOSGeometry 之间的 DRF 适配层。

库内一律存 WGS84（EPSG:4326）；GCJ-02 只在前端展示层转换，不落库。
"""
from __future__ import annotations

import json

from django.contrib.gis.geos import GEOSGeometry, MultiPolygon, Polygon
from rest_framework import serializers


class GeometryField(serializers.Field):
    """把 GeoJSON geometry 读成 GEOSGeometry，输出为 GeoJSON dict。

    expected 传入 GEOS 类型时做类型校验；Polygon 会在需要时自动包装成
    MultiPolygon，方便前端把地图绘制出的单个面直接提交上来。
    也兼容 GeoJSON Feature 包裹一层的情况。
    """

    default_error_messages = {
        "invalid": "无效的 GeoJSON 几何对象",
        "type": "几何类型必须是 {expected}，实际为 {actual}",
    }

    def __init__(self, *args, expected=None, **kwargs):
        self.expected = expected
        super().__init__(*args, **kwargs)

    def to_representation(self, value):
        if value is None:
            return None
        return json.loads(value.geojson)

    def to_internal_value(self, data):
        if data in (None, ""):
            return None
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except (TypeError, ValueError):
                self.fail("invalid")
        if isinstance(data, dict) and data.get("type") == "Feature":
            data = data.get("geometry")

        try:
            raw = json.dumps(data) if isinstance(data, (dict, list)) else str(data)
            geom = GEOSGeometry(raw)
        except Exception:  # noqa: BLE001 - 解析失败一律视为无效输入
            self.fail("invalid")
        if geom.empty:
            self.fail("invalid")
        geom.srid = 4326

        if isinstance(geom, Polygon) and self.expected is MultiPolygon:
            geom = MultiPolygon(geom)
            geom.srid = 4326
        if self.expected is not None and not isinstance(geom, self.expected):
            self.fail("type", expected=self.expected.__name__,
                      actual=geom.geom_type)
        return geom

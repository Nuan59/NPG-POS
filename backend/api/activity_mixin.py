"""
✅ เขียนบันทึกการทำงานเป็นภาษาคนให้ ModelViewSet (เพิ่ม / แก้ ก่อน → หลัง / ลบ อะไร)
ใช้: class XViewSet(ActivityDetailMixin, viewsets.ModelViewSet): activity_labels = {...}; activity_title(...)
"""
from api import activity


class ActivityDetailMixin:
    activity_labels = {}      # {field: "ชื่อไทย"} ฟิลด์ที่ขึ้นใน "แก้ ก่อน → หลัง"
    activity_hidden = ()      # ฟิลด์ที่ห้ามโชว์ตัวเลข (ราคาทุน) → บอกแค่ว่าแก้

    def activity_title(self, data):
        return str(data.get('name') or data.get('id') or '')

    def perform_create(self, serializer):
        super().perform_create(serializer)
        try:
            activity.note(self.request, self.activity_title(dict(serializer.data)))
        except Exception:
            pass

    def perform_update(self, serializer):
        try:
            before = dict(self.get_serializer(serializer.instance).data)
        except Exception:
            before = {}
        super().perform_update(serializer)
        try:
            after = dict(serializer.data)
            activity.note(self.request, self.activity_title(after))
            activity.diff_note(self.request, before, after, self.activity_labels, hidden=self.activity_hidden)
        except Exception:
            pass

    def perform_destroy(self, instance):
        try:
            title = self.activity_title(dict(self.get_serializer(instance).data))
        except Exception:
            title = ''
        super().perform_destroy(instance)
        activity.note(self.request, title)

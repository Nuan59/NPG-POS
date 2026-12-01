"""
✅ JSON parser กลาง: body ของทุก API ต้องเป็น object ({...}) เท่านั้น
ถ้าส่ง list / ข้อความ / ตัวเลข มา (เช่น [1,2,3] หรือ "text") → ตอบ 400 ทันที
เดิมหลาย endpoint เรียก request.data.get(...) แล้วพังเป็น 500 (AttributeError)
ไม่มี endpoint ไหนในระบบรับ list ที่ชั้นบนสุดของ body
"""
from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser


class ObjectJSONParser(JSONParser):
    def parse(self, stream, media_type=None, parser_context=None):
        data = super().parse(stream, media_type, parser_context)
        if not isinstance(data, dict):
            raise ParseError("ข้อมูลที่ส่งมาต้องเป็น JSON object ({...})")
        return data

"""✅ ล้างแคตตาล็อกเว็บร้านครั้งเดียว (เจ้าของร้านสั่ง: ให้พนักงานลงใหม่หมด)
ลบเฉพาะ 3 ตารางของเว็บ: catalog_image (รูปรุ่น/สี), catalog_model_info (รายละเอียดรุ่น), catalog_listed_models (รุ่นที่ลง)
ไม่แตะข้อมูล POS (สต็อก ขาย ลูกค้า ฯลฯ) และไม่แตะโปรโมชั่น/รูปหน้าร้าน (site_settings, site_media)"""
from django.db import migrations

WEB_CATALOG_TABLES = ("catalog_image", "catalog_model_info", "catalog_listed_models")


def clear(apps, schema_editor):
    conn = schema_editor.connection
    have = set(conn.introspection.table_names())
    with conn.cursor() as c:
        for t in WEB_CATALOG_TABLES:
            if t in have:
                c.execute(f"DELETE FROM {t}")


class Migration(migrations.Migration):
    dependencies = [("api", "0022_npgaccount_account_type")]
    operations = [migrations.RunPython(clear, migrations.RunPython.noop)]

# Sharpener Social Cut (ชื่อทำงาน)

สกิลตัดคลิปและทำชุดงานสำหรับโซเชียล (Instagram / TikTok / Facebook)

- `SKILL.md` ขั้นตอนทำงานของสกิล (ด่าน 0–7)
- `data/limits.json` เพดานตัวอักษร/แฮชแท็ก/สัดส่วนปก **แก้ที่นี่เมื่อแพลตฟอร์มเปลี่ยน**
- `data/banned-terms.json` ลิสต์คำเสี่ยง ~745 รายการ แยกหมวด general (สคบ.) / food (อย.) / cosmetic (อย.) / clinic (สบส.) ทุกรายการระดับ "เตือน" ไม่บล็อก มีแหล่งอ้างอิงรายข้อ เลือกหมวดด้วย `--category` ข้อควรรู้: รายการ food และ clinic ถอดจากภาพ/ไฟล์แปลง ควรเทียบต้นฉบับ, clinic มาจากสำเนา Hfocus ไม่ใช่เว็บ สบส., cosmetic เป็นกฎเชิงข้อความ ไม่ใช่รายการคำ (อยู่ใน `rules`), หมวดรอบ 2: infant (นมผง อ่านจากตัวบทผ่านสำเนากรมอนามัย) และ drug / herbal / device / alcohol / caffeine (แหล่งรอง บทความ/ข่าว ยังไม่ได้อ่านตัวบท มีป้ายกำกับในผลตรวจ)
- `scripts/check_caption.py` ตรวจแคปชัน, `scripts/video_info.py` ตรวจสัดส่วนวิดีโอ
- `templates/` Brand Brief และใบถอดสูตร
- ทดสอบ: `python3 -m unittest discover -s tests`

ต้องมี Python 3 (ตรวจแคปชัน) และ ffprobe (ตรวจวิดีโอ)

## หน้าเลือกภาพและเสียง (เพิ่มใหม่)
- `assets/gallery.html` เลือกสไตล์ โมชั่นกราฟิก เอฟเฟกต์ และสี (สร้างใหม่ด้วย `python3 scripts/build_gallery.py` หลังแก้ `data/gallery.json`)
- `assets/audio-library.html` ฟังและเลือกเพลงพื้นหลัง/เสียงเอฟเฟกต์ (สร้างเสียงด้วย `python3 scripts/make_audio.py` ต้องมี numpy และ ffmpeg, สร้างหน้าด้วย `python3 scripts/build_audio_library.py`)
- เปิดด้วย `python3 scripts/open_page.py gallery` หรือ `audio`
- ทดสอบ: `python3 -m unittest discover -s tests`

## เครดิต
Sharpener Social Cut โดย Sharpener Creative Hub ดู `NOTICE.md`

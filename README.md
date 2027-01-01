# Noni AI Desktop 3.2

مساعد سطح مكتب عربي بواجهة داكنة عصرية مبني على `PySide6`.

## التثبيت والتشغيل على Windows

```bat
py -m pip install -r requirements.txt
py Noni_AI_Desktop_3.2.py
```

> ملاحظة: إذا واجهت مشكلة في تثبيت `PyAudio` يمكنك تشغيل البرنامج بدونه (الكتابة والبحث والأوامر المحفوظة والذكاء الاصطناعي تعمل كاملة)، أو تثبيته لاحقًا باستخدام `py -m pip install pipwin` ثم `py -m pipwin install pyaudio`.

## الملفات

- `Noni_AI_Desktop_3.2.py` — ملف البرنامج الكامل (تُنشأ ملفات `commands.json` و`config.json` و`history.json` بجانبه تلقائيًا).
- `test_noni.py` — اختبارات تلقائية لمنطق الأوامر والأمان والبحث والواجهة.
- `requirements.txt` — الحزم المطلوبة.

## تشغيل الاختبارات

```bat
py test_noni.py
```

## اختصارات لوحة المفاتيح

- `Ctrl+M` — بدء الاستماع الصوتي
- `Ctrl+K` — كتابة أمر في الرئيسية
- `Ctrl+F` — الانتقال إلى البحث في الملفات
- `Ctrl+1` إلى `Ctrl+5` — التنقل بين الصفحات
- `Esc` — إلغاء البحث النشط

## التحويل إلى ملف تنفيذي (`.exe`) اختياريًا

```bat
py -m pip install pyinstaller
py -m PyInstaller --noconfirm --onefile --windowed Noni_AI_Desktop_3.2.py
```

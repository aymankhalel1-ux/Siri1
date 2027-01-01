# بناء نسخة ويندوز (NoniAI.exe)

الملف واحد، ومفيش أي تعديل على هيكل المشروع. البناء بصيغة **مجلد (onedir)** مش ملف واحد، لأن PySide6 في وضع onefile بيقرب من 200 ميجا وبيبطأ في الفتح.

## 1) التحضير
```bat
py -m pip install -r requirements.txt
py -m pip install pyinstaller
py -m pip install edge-tts
```
`edge-tts` اختياري لكنه الموصى به لصوت عربي طبيعي. `keyring` مطلوب لحفظ مفتاح API.

## 2) البناء
من نفس مجلد الملفات:
```bat
py -m PyInstaller --noconfirm Noni_AI_Desktop_3.5.spec
```

## 3) مكان الناتج
```
dist\NoniAI\NoniAI.exe
```
شغّل `NoniAI.exe` من داخل مجلد `dist\NoniAI` — مش بتنقل الملف لوحده، لأن بقية ملفات Qt جنبه.

## 4) ملاحظات
- الملفات `commands.json` و`config.json` و`history.json` و`noni-errors.log` و`noni-startup.log` ومجلد `tts-cache` تُنشأ بجوار الملف التنفيذي.
- لو الأنتي فيرس بيعترض: ده طبيعي مع PyInstaller غير الموقّع. استثنِ المجلد أو وقّع الملف.
- لتقليل الحجم: المحذوفات في الـspec بتشيل QtWebEngine وQt3D وQtCharts وQtQuick/QML وQtMultimedia.
- لو حابب ملف واحد رغم البطء: استبدل `COLLECT` بـ `onefile=True` في EXE، بس الحجم هيقرب من 200 ميجا.

## 5) لينكس
```bash
python3 -m pip install -r requirements.txt
sudo apt install espeak-ng xdg-utils   # للنطق المحلي وفتح الملفات
python3 Noni_AI_Desktop_3.4.py
```

# NOTE (CI): the Windows workflow builds this file by name. It always points at the
# newest application version; see Noni_AI_Desktop_3.5.spec for the same recipe.
# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec — onedir (مجلد) وليس onefile.

البناء:
    py -m pip install pyinstaller
    py -m PyInstaller --noconfirm Noni_AI_Desktop_3.4.spec
الناتج:
    dist\\NoniAI\\NoniAI.exe
"""

block_cipher = None

EXCLUDED_QT_MODULES = [
    # أجزاء Qt غير مستخدمة في البرنامج — استثناؤها يصغّر الحزمة كثيرًا
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DExtras",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQml",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtDesigner",
    "PySide6.QtBluetooth",
    "PySide6.QtPositioning",
    "PySide6.QtSerialPort",
    "PySide6.QtSensors",
    "PySide6.QtNetworkAuth",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtStateMachine",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtUiTools",
    "PySide6.QtHelp",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    # مكتبات غير مستخدمة
    "tkinter",
    "PyQt5",
    "PyQt6",
    "matplotlib",
    "numpy",
    "pandas",
    "scipy",
]

HIDDEN_IMPORTS = [
    # keyring يحتاج backends صريحة عند التجميد
    "keyring.backends.Windows",
    "keyring.backends.SecretService",
    "keyring.backends.kwallet",
    "keyring.backends.libsecret",
    "keyring.backends.chainer",
    # edge-tts وaiohttp يعتمدان على استيراد ديناميكي
    "edge_tts",
    "aiohttp",
    "speech_recognition",
    # pyttsx3 يجمع محركاته عبر hook الخاص بـPyInstaller، فلا حاجة لذكرها هنا
]

a = Analysis(
    ["Noni_AI_Desktop_3.5.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=HIDDEN_IMPORTS,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDED_QT_MODULES,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="NoniAI",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="NoniAI",
)

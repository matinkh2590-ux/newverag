# PyInstaller onedir build. Static UI files stay beside the bundled Python runtime.
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

root = Path(SPECPATH).resolve()
datas = [
    (str(root / "index.html"), "."),
    (str(root / "screens"), "screens"),
    (str(root / "assets"), "assets"),
    # Original VERAG brand artwork exported from the approved Stitch design.
    (str(root / "stitch_verag_business_desktop_ui_ux" / "brand_full_78dbe5.png"), "stitch_verag_business_desktop_ui_ux/brand_full_78dbe5.png"),
    # SQL migrations are runtime data read from the filesystem by the migration runner.
    (str(root / "app" / "infrastructure" / "database" / "migrations"), "app/infrastructure/database/migrations"),
]
datas += collect_data_files("webview")
hiddenimports = collect_submodules("webview")

a = Analysis(
    [str(root / "app" / "main.py")],
    pathex=[str(root)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VeragBusiness",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="VeragBusiness",
)

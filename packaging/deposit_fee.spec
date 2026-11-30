# PyInstaller build configuration for the standalone Windows executable.
# Build from the repository root:
#   pyinstaller --clean --noconfirm --distpath dist --workpath build packaging\deposit_fee.spec
# Result: dist\deposit-fee.exe (one file, console app, standard library only).

from pathlib import Path

root = Path(SPECPATH).parent

a = Analysis(
    [str(root / "src" / "deposit_fee" / "__main__.py")],
    pathex=[str(root / "src")],
    binaries=[],
    datas=[],
    hiddenimports=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="deposit-fee",
    console=True,
    upx=False,
    debug=False,
    strip=False,
)

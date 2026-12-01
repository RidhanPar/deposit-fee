# -*- mode: python ; coding: utf-8 -*-
# One-file Windows executable. Build from the repository root:
#   pyinstaller packaging\deposit_fee.spec
# Output: dist\deposit-fee.exe
# Paths are built from SPECPATH (this file's folder), so no editable install is needed.

import os

a = Analysis(
    [os.path.join(SPECPATH, '..', 'src', 'deposit_fee', '__main__.py')],
    pathex=[os.path.join(SPECPATH, '..', 'src')],
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='deposit-fee',
    console=True,
)

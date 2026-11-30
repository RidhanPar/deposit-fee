# -*- mode: python ; coding: utf-8 -*-
# One-file Windows executable. Build from the repository root:
#   pyinstaller packaging\deposit_fee.spec
# Output: dist\deposit-fee.exe

a = Analysis(['../src/deposit_fee/__main__.py'])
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

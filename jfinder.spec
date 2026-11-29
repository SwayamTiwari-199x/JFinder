# -*- mode: python ; coding: utf-8 -*-
import os

datas = [
    ("jfinder/templates", "jfinder/templates"),
    ("jfinder/static", "jfinder/static"),
    ("jfinder/model_catalog.toml", "jfinder/model_catalog.toml"),
    ("skills.toml", "."),
]
if os.path.exists("companies.seed.toml"):
    datas.append(("companies.seed.toml", "."))

a = Analysis(
    ["jfinder/__main__.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "uvicorn.logging",
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan.on",
    ],
    hookspath=[],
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
    name="JFinder",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)

coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="JFinder")

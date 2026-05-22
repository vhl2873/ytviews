# -*- mode: python ; coding: utf-8 -*-
# PyInstaller 6.x compatible spec

a = Analysis(
    ['ytviews.pyw'],
    pathex=['.'],
    binaries=[],
    datas=[
        ('app/static', 'app/static'),
        ('ytviews.ico', '.'),
    ],
    hiddenimports=[
        # uvicorn
        'uvicorn',
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.loops.asyncio',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.http.h11_impl',
        'uvicorn.protocols.websockets',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
        'uvicorn.lifespan.off',
        'uvicorn.main',
        'uvicorn.config',
        'uvicorn.server',
        # gui
        'gui',
        'gui.desktop',
        'gui.tray',
        # app
        'app',
        'app.main',
        'app.auth',
        'app.config',
        'app.scheduler',
        'app.store',
        'app.youtube_feed',
        'app.schemas',
        'app.services',
        'app.services.one_dg',
        # web stack
        'fastapi',
        'fastapi.routing',
        'fastapi.staticfiles',
        'fastapi.responses',
        'starlette',
        'starlette.routing',
        'starlette.staticfiles',
        'h11',
        'httpx',
        'anyio',
        'anyio._backends._asyncio',
        # other
        'pydantic',
        'dotenv',
        'pystray._win32',
        'PIL',
        'PIL.Image',
        'PIL.ImageDraw',
        'PIL.ImageTk',
        'xml.etree.ElementTree',
    ],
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
    name='ytviews',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon='ytviews.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ytviews',
)

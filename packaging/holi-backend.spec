# PyInstaller spec for bundling Holi backend on Windows 10/11 (64-bit / x64)
# Usage: pyinstaller --noconfirm --clean packaging\holi-backend.spec

import os

block_cipher = None
BACKEND_DIR = os.path.abspath(os.path.join(SPECPATH, '..', 'backend'))

a = Analysis(
    [os.path.join(BACKEND_DIR, 'run_holi.py')],
    pathex=[BACKEND_DIR],
    binaries=[],
    datas=[],
    hiddenimports=[
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.websockets',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
        'holi.api.main',
        'holi.agents.orchestrator',
        'holi.grounding.som_parser',
        'holi.grounding.windows_uia',
        'holi.control.desktop_driver',
        'holi.control.code_runner',
        'holi.control.browser_agent',
        'holi.control.pc_actions',
        'holi.live.session',
        'websockets',
        'websockets.asyncio.client',
        'holi.workflows.engine',
        'holi.mcp.server',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    name='holi-backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    target_arch='x64',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='holi-backend',
)

# -*- mode: python ; coding: utf-8 -*-
# Gera MigracaoMix.exe (arquivo único). Rodar a partir da pasta agent/packaging:
#   pyinstaller --noconfirm --clean migracaomix.spec
# Requer: frontend/dist já gerado (npm run build) e Python 32 bits para usar o
# fbclient.dll do Firebird 2.5 x86.
import os

from PyInstaller.utils.hooks import collect_submodules

AGENT = os.path.abspath(os.path.join(SPECPATH, ".."))
ROOT = os.path.abspath(os.path.join(AGENT, ".."))
DIST_UI = os.path.join(ROOT, "frontend", "dist")
if not os.path.isfile(os.path.join(DIST_UI, "index.html")):
    raise SystemExit("frontend/dist não encontrado: rode 'npm run build' na pasta frontend antes.")

datas = [
    (DIST_UI, "frontend_dist"),
    (os.path.join(AGENT, "app", "modelos"), os.path.join("app", "modelos")),
    (os.path.join(AGENT, "app", "perfis", "*.json"), os.path.join("app", "perfis")),
    (os.path.join(AGENT, "app", "sistemas", "*.json"), os.path.join("app", "sistemas")),
]

hiddenimports = collect_submodules("app") + collect_submodules("uvicorn") + ["fdb", "tkinter", "tkinter.filedialog"]

a = Analysis(
    [os.path.join(SPECPATH, "entry.py")],
    pathex=[AGENT],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["pandas", "numpy", "matplotlib", "PIL", "pytest", "IPython"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="MigracaoMix",
    console=True,
    icon=os.path.join(SPECPATH, "migracaomix.ico"),
    version=os.path.join(SPECPATH, "version_info.txt"),
    upx=False,
    disable_windowed_traceback=False,
)

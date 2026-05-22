import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

# When frozen (PyInstaller console=False), sys.stdout/stderr are None.
# uvicorn's logging formatter calls stream.isatty() which crashes on None.
# Redirect to devnull so the formatter never sees None.
if getattr(sys, 'frozen', False):
    import os as _os
    _null = open(_os.devnull, 'w')
    sys.stdout = _null
    sys.stderr = _null

from gui import desktop
desktop.main()

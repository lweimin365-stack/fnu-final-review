import os
import sys

import uvicorn

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

uvicorn.run("backend.main:app", host="127.0.0.1", port=8011, log_level="info")
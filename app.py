import os
import runpy
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

if FRONTEND_DIR not in sys.path:
    sys.path.insert(0, FRONTEND_DIR)

# Run the existing Streamlit frontend entrypoint from project root.
runpy.run_path(os.path.join(FRONTEND_DIR, "app.py"), run_name="__main__")

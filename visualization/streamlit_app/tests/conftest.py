import os
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
os.environ["FINDASH_FIXTURES"] = str(APP / "tests" / "fixtures")
os.environ["DASHBOARD_AUTH"] = "off"
os.environ.pop("K_SERVICE", None)

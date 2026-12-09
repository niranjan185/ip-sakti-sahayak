import os
import sys
from pathlib import Path

# Add project root and venv site-packages
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / ".venv" / "Lib" / "site-packages"))

os.environ["HF_HUB_OFFLINE"] = "1"

import pytest

if __name__ == "__main__":
    args = sys.argv[1:] if len(sys.argv) > 1 else ["tests/test_international_ingestion.py", "-v"]
    exit_code = pytest.main(args)
    sys.exit(exit_code)


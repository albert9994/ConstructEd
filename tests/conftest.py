import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# An isolated test database, set before the application is imported.
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="constructed-test-")
os.environ["DATABASE_URL"] = ""
os.environ["DEMO_MODE"] = "true"
os.environ["GEMINI_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["PUBLIC_BASE_URL"] = ""

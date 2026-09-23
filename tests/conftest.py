"""Isolate every test run from the developer's real database and state."""

import os
import tempfile

# Must run before anything imports backend.config.
os.environ.setdefault("AIRIS_STATE_DIR", tempfile.mkdtemp(prefix="airis-test-"))
for var in ("AIRIS_API_KEY", "AIRIS_ENABLE_LIVE_COLLECT"):
    os.environ.pop(var, None)

"""Point Freedive at a throwaway home before it is imported, so tests never
touch the real ~/.freedive (settings, packs, history)."""

import os
import tempfile

os.environ["FREEDIVE_HOME"] = tempfile.mkdtemp(prefix="freedive-test-")

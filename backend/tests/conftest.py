import os
import tempfile

# A gateway key for building the model; tests never call it (see ALLOW_MODEL_REQUESTS below). The key
# has to name a region, as real ones do.
os.environ.setdefault('PYDANTIC_AI_GATEWAY_API_KEY', 'pylf_v1_us_test')
# Before the app reads its settings: tests never send traces, even with a token in .env.
os.environ['LOGFIRE_TOKEN'] = ''
# Keep saved places from tests out of the real backend/data/.
os.environ['DATA_DIR'] = tempfile.mkdtemp(prefix='minecraft-agent-test-')

import pytest  # noqa: E402
from pydantic_ai import models  # noqa: E402

from app.services.memory import memory  # noqa: E402

# A test that forgets to replace the model fails instead of calling a real one.
models.ALLOW_MODEL_REQUESTS = False


@pytest.fixture(autouse=True)
def fresh_conversation_memory():
    """Each test starts with no remembered conversations."""
    memory._conversations.clear()

import logging
from logging.handlers import RotatingFileHandler

from app.core.config import BACKEND_DIR

LOG_DIR = BACKEND_DIR / 'logs'
LOG_FORMAT = '%(asctime)s %(levelname)s %(name)s: %(message)s'


# Asked for every few seconds by the bot and the dashboard; their access lines would bury the rest.
POLLED = ('/status', '/api/')


def not_polling(record: logging.LogRecord) -> bool:
    """False for uvicorn's access line of a successful polling request."""
    if not isinstance(record.args, tuple) or len(record.args) != 5:
        return True
    _client, _method, path, _version, status = record.args
    return not (str(path).startswith(POLLED) and status == 200)


def setup_logging(level: str = 'INFO') -> None:
    """Send `app.*` logs to backend/logs/agent.log (rotated at 5 MB) and the console."""
    LOG_DIR.mkdir(exist_ok=True)
    formatter = logging.Formatter(LOG_FORMAT)

    file_handler = RotatingFileHandler(LOG_DIR / 'agent.log', maxBytes=5_000_000, backupCount=5, encoding='utf-8')
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger = logging.getLogger('app')
    logger.handlers.clear()
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.setLevel(level.upper())
    logging.getLogger('uvicorn.access').addFilter(not_polling)

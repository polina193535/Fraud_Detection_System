# app/logger.py
from loguru import logger
import sys

# stdout в сериализованном (JSON) виде
logger.remove()
# serialize=True -> JSON output
logger.add(sys.stdout, serialize=True, level="INFO", backtrace=False, diagnose=False)

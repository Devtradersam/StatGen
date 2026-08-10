import logging
import sys


def setup_logger():
    logger = logging.getLogger("StatGen")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    formatter = logging.Formatter("[%(asctime)s] %(levelname)s - %(message)s")

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)

    if not logger.handlers:
        logger.addHandler(console)

    return logger


logger = setup_logger()

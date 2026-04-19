import time
from invoicing.logging import logger


def retry_operation(operation, retries=3, delay=2, description="operation"):
    """
    Generic retry wrapper for ZATCA operations.
    """
    for attempt in range(1, retries + 1):
        try:
            return operation()
        except Exception as e:
            logger.error(f"{description} failed (attempt {attempt}/{retries}): {e}")
            if attempt == retries:
                raise
            time.sleep(delay)

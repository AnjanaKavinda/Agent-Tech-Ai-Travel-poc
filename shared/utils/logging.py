# shared/utils/logging.py
import logging
import os
########################################################
# 🚧 THIS IS A PLACEHOLDER CODE. TO BE IMPLEMENTED 🚧 #
########################################################

def setup_logging(service_name: str):
    log_level_str = os.getenv("LOG_LEVEL", "INFO").upper()
    log_level = getattr(logging, log_level_str, logging.INFO)

    logging.basicConfig(
        level=log_level,
        format=f"%(asctime)s - {service_name} - %(levelname)s - %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    # Silence overly verbose loggers from other libraries if needed
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)

# Example usage in main.py of a service:
# from shared.utils.logging import setup_logging
# setup_logging("my-service-name")
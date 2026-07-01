import logging
import functools
from argparse import Namespace
import yaml
from pathlib import Path
from re import sub
from typing import Optional, Any

# Logger configuration constants
DEFAULT_LOG_LEVEL = logging.INFO
DEFAULT_LOG_FILE = 'newLog.log'


def load_config() -> Optional[Namespace]:
    """
    Load configuration from YAML file.
    
    This function reads a config.yaml file from the same directory as this script
    and converts it into a Namespace object for easy access to configuration values.
    
    Returns:
        Optional[Namespace]: Configuration object if successful, None if loading fails
        
    Example:
        >>> config = load_config()
        >>> if config:
        ...     print(config.logging_level)
    """
    try:
        # Get the path to the config file in the same directory as this script
        config_filepath = Path(__file__).absolute().resolve().parent / "config.yaml"
        
        # Read and parse the YAML configuration file
        with config_filepath.open('r', encoding='utf-8') as f:
            config_dict = yaml.load(f, Loader=yaml.FullLoader)
        
        # Convert dictionary to Namespace object for easier attribute access
        config = Namespace()
        for key, value in config_dict.items():
            setattr(config, key, value)
            
        return config
        
    except Exception as ex:
        # Log the error and return None if configuration loading fails
        print(f"Failed to load configuration: {ex}")
        return None

# Load configuration at module level
config=load_config()

def get_level(detected_level:str) -> int:
    """
    Convert string log level to numeric logging level.
    
    This function maps string representations of log levels to their corresponding
    numeric values used by Python's logging module.
    
    Args:
        detected_level (str): String representation of log level (e.g., 'DEBUG', 'INFO')
        
    Returns:
        int: Numeric logging level, defaults to INFO if unknown level provided
        
    Example:
        >>> get_level('DEBUG')
        10
        >>> get_level('UNKNOWN')
        20
    """
    if not isinstance(detected_level, str) or detected_level is None or not detected_level.strip():
        return DEFAULT_LOG_LEVEL

    detected_level=detected_level.strip().upper()

    return {
        'DEBUG': logging.DEBUG,
        'INFO': logging.INFO,
        'WARNING': logging.WARNING ,
        'ERROR': logging.ERROR,
        'CRITICAL': logging.CRITICAL
    }.get(detected_level, DEFAULT_LOG_LEVEL)


# Configure logging settings based on configuration or defaults
logging_level=DEFAULT_LOG_LEVEL

# Set logging level from configuration if available
if config is not None and hasattr(config, 'logging_level'):
    logging_level=get_level(config.logging_level)

file_log=DEFAULT_LOG_FILE

# Set log file name from configuration if available and valid
if config is not None and hasattr(config, 'log_file') and sub(r'[^a-zA-Z0-9]', '', config.log_file):
    # Sanitize log file name to contain only alphanumeric characters
    file_log = sub(r'[^a-zA-Z0-9]', '', config.log_file) + '.log'

# Setup the logging configuration
"""
logger = logging
logger.basicConfig( format='[%(asctime)s] {%(pathname)s:%(lineno)d} %(levelname)s - %(message)s', 
                    level=logging_level, 
                    filename=file_log, 
                    encoding='utf-8'
)
"""

logger = logging.getLogger("databuilder")
logger.setLevel(logging_level)

handler = logging.FileHandler(file_log, encoding="utf-8")
formatter = logging.Formatter(
    '[%(asctime)s] {%(pathname)s:%(lineno)d} %(levelname)s - %(message)s'
)
handler.setFormatter(formatter)

logger.addHandler(handler)
logger.propagate = False

logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
logging.getLogger("transformers").setLevel(logging.WARNING)
logging.getLogger("torch").setLevel(logging.WARNING)


def wrap_try_catch(log_func=None):
    """
    Decorator to wrap functions with try-catch error handling.
    
    This decorator automatically catches exceptions in decorated functions and logs them
    using the specified logging function. It provides consistent error handling across
    the application.
    
    Args:
        log_func (callable, optional): Logging function to use for error messages.
            If None, defaults to logger.error. Defaults to None.
            
    Returns:
        callable: Decorator function that wraps the decorated function
        
    Example:
        >>> @wrap_try_catch()
        ... def risky_function():
        ...     raise ValueError("Something went wrong")
        >>> risky_function()  # Will log the error and continue
    """
    def decorator(f):
        @functools.wraps(f)
        def inner(*args, **kwargs):
            try:
                # Execute the decorated function
                return f(*args, **kwargs)
            except Exception as ex:
                # Log the exception using the specified logging function
                if log_func:
                    log_func(ex, stacklevel=3)
                    log_func(ex, stacklevel=2)
                    log_func(ex, stacklevel=1)
                else:
                    logger.error(ex, stacklevel=3)
                    logger.error(ex, stacklevel=2)
                    logger.error(ex, stacklevel=1)
        return inner
    return decorator

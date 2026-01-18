import os
from dotenv import load_dotenv

load_dotenv()

def get_base_url() -> str:
    return os.getenv("BASE_URL", "https://www.saucedemo.com")

def get_standard_user() -> str:
    return os.getenv("STANDARD_USER", "standard_user")

def get_locked_user() -> str:
    return os.getenv("LOCKED_USER", "locked_out_user")

def get_password() -> str:
    return os.getenv("PASSWORD", "secret_sauce")

def get_browser_name() -> str:
    return os.getenv("BROWSER", "chromium").lower()

def get_headless() -> bool:
    val = os.getenv("HEADLESS", "false").lower().strip()
    return val in ["1", "true", "yes"]

def get_slow_mo() -> int:
    return int(os.getenv("SLOW_MO", "0"))

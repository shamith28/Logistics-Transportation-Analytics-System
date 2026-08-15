"""
Logout logic for Logistics and Transportation Analytics.
Clears the active session and navigates the main interface back to the login screen.
"""

import logging
from authentication.authentication_service import clear_session

logger = logging.getLogger(__name__)

def logout_user(app_instance) -> None:
    """
    Clears the active user session and redirects the GUI back to the Login Screen.
    
    Args:
        app_instance: The main application window containing view transition handlers.
    """
    logger.info("Initiating logout workflow.")
    
    # 1. Clear session data
    clear_session()
    
    # 2. Transition the UI back to login screen
    if hasattr(app_instance, "show_login_screen"):
        app_instance.show_login_screen()
    else:
        logger.error("App instance does not have 'show_login_screen' method. Cannot redirect.")

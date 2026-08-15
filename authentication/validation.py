"""
Validation module for Logistics and Transportation Analytics Authentication Module.
Provides helper functions for login and password reset field validations.
"""

def validate_login_fields(user_id: str, password: str) -> tuple[bool, str]:
    """
    Validates login input fields.
    
    Args:
        user_id (str): Entered User ID
        password (str): Entered Password
        
    Returns:
        tuple[bool, str]: (is_valid, error_message)
    """
    cleaned_uid = user_id.strip() if user_id else ""
    cleaned_pwd = password.strip() if password else ""
    
    if not cleaned_uid:
        return False, "User ID is required."
        
    if not cleaned_pwd:
        return False, "Password is required."
        
    return True, ""


def validate_password_reset_fields(user_id: str, new_password: str, confirm_password: str) -> tuple[bool, str]:
    """
    Validates fields required for a password reset request.
    
    Args:
        user_id (str): User ID requesting reset
        new_password (str): Desired new password
        confirm_password (str): Confirmation of new password
        
    Returns:
        tuple[bool, str]: (is_valid, error_message)
    """
    cleaned_uid = user_id.strip() if user_id else ""
    
    if not cleaned_uid:
        return False, "User ID is required for password reset."
        
    if not new_password:
        return False, "New Password is required."
        
    if not confirm_password:
        return False, "Confirm Password is required."
        
    if len(new_password) < 6:
        return False, "Password must be at least 6 characters long."
        
    if new_password != confirm_password:
        return False, "New Password and Confirm Password do not match."
        
    return True, ""

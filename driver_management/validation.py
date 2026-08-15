"""
Validation module for Logistics and Transportation Analytics - Driver Management.
Provides functions to check correctness of driver profiles before updates/inserts.
"""

import re


def validate_driver_profile(driver_data: dict) -> tuple[bool, str]:
    """
    Validates driver data fields.
    
    Args:
        driver_data (dict): Dictionary of driver details:
            - name (str): Driver Name (Required)
            - mobile (str): Mobile Number (Required, 10 digits)
            - license_no (str): Driving License Number (Required)
            - status (str): Driver Status (Required)
            - gender (str): Gender (Required)
            - age (str): Driver Age (Required, integer 18-75)
            - email (str): Email Address (Required, valid format)
            - address (str): Address (Required)
            
    Returns:
        tuple[bool, str]: (is_valid, error_message)
    """
    # 1. Driver Name check
    name = str(driver_data.get("name") or "").strip()
    if not name:
        return False, "Driver Name is required."

    # 2. Mobile Number check (Required, exactly 10 digits)
    mobile = str(driver_data.get("mobile") or "").strip()
    if not mobile:
        return False, "Mobile Number is required."
    if not re.match(r"^\d{10}$", mobile):
        return False, "Mobile Number must be a valid 10-digit number."

    # 3. License Number check
    license_no = str(driver_data.get("license_no") or "").strip()
    if not license_no:
        return False, "License Number is required."

    # 4. Driver Status check
    status = str(driver_data.get("status") or "").strip()
    if not status:
        return False, "Driver Status is required."
    valid_statuses = ["Available", "On Trip", "Leave", "Inactive"]
    if status not in valid_statuses:
        return False, f"Driver Status must be one of: {', '.join(valid_statuses)}."

    # 5. Gender check
    gender = str(driver_data.get("gender") or "").strip()
    if not gender:
        return False, "Gender is required."
    valid_genders = ["Male", "Female", "Other"]
    if gender not in valid_genders:
        return False, f"Gender must be one of: {', '.join(valid_genders)}."

    # 6. Age check (Required, integer between 18 and 75)
    age_str = str(driver_data.get("age") or "").strip()
    if not age_str:
        return False, "Age is required."
    try:
        age = int(age_str)
        if age < 18 or age > 75:
            return False, "Driver Age must be between 18 and 75."
    except ValueError:
        return False, "Driver Age must be a valid integer."

    # 7. Email Address check (Required, valid format)
    email = str(driver_data.get("email") or "").strip()
    if not email:
        return False, "Email Address is required."
    email_regex = r"^[\w\.-]+@[\w\.-]+\.\w+$"
    if not re.match(email_regex, email):
        return False, "Invalid Email Address format."

    # 8. Address check
    address = str(driver_data.get("address") or "").strip()
    if not address:
        return False, "Address is required."

    return True, ""


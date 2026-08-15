"""
Validation module for Logistics and Transportation Analytics - Truck Management.
Provides logic for validating truck information before insertions/updates.
"""


def validate_truck_profile(truck_data: dict) -> tuple[bool, str]:
    """
    Validates truck entry data.
    
    Args:
        truck_data (dict): Dictionary containing:
            - truck_number (str)
            - truck_type (str)
            - capacity (str/float)
            - fuel_type (str)
            - truck_status (str)
            
    Returns:
        tuple[bool, str]: (is_valid, error_message)
    """
    # 1. Required Field Presence Checks
    num = str(truck_data.get("truck_number") or "").strip()
    ttype = str(truck_data.get("truck_type") or "").strip()
    cap_str = str(truck_data.get("capacity") or "").strip()
    fuel = str(truck_data.get("fuel_type") or "").strip()
    status = str(truck_data.get("truck_status") or "").strip()
    
    if not num:
        return False, "Truck Number is required."
    if not ttype:
        return False, "Truck Type is required."
    if not cap_str:
        return False, "Capacity is required."
    if not fuel:
        return False, "Fuel Type is required."
    if not status:
        return False, "Truck Status is required."
        
    # 2. Capacity Validation (Float/Int > 0)
    try:
        capacity = float(cap_str)
        if capacity <= 0:
            return False, "Capacity must be greater than zero."
    except ValueError:
        return False, "Capacity must be a valid number."
        
    # 3. Fuel Type Enum check
    valid_fuels = ["Diesel", "Petrol", "CNG", "Electric"]
    if fuel not in valid_fuels:
        return False, f"Fuel Type must be one of: {', '.join(valid_fuels)}."
        
    # 4. Status Enum check
    valid_statuses = ["Available", "On Trip", "Under Maintenance", "Out of Service"]
    if status not in valid_statuses:
        return False, f"Truck Status must be one of: {', '.join(valid_statuses)}."
        
    return True, ""


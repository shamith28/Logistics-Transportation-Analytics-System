"""
Validation module for Logistics and Transportation Analytics - Trip Management.
Provides logic for validating trip information before database insertions and updates.
"""

import re
from datetime import datetime

def validate_trip_profile(trip_data: dict) -> tuple[bool, str]:
    """
    Validates trip entry fields.
    
    Args:
        trip_data (dict): Dictionary containing trip details:
            - driver_id (str)
            - truck_id (str)
            - source (str)
            - destination (str)
            - distance (str/float)
            - cargo_type (str)
            - start_date (str/YYYY-MM-DD)
            - end_date (str/YYYY-MM-DD)
            - trip_status (str)
            
    Returns:
        tuple[bool, str]: (is_valid, error_message)
    """
    # 1. Required Field Checks
    driver_id = trip_data.get("driver_id", "")
    driver_id = driver_id.strip() if driver_id is not None else ""
    
    truck_id = trip_data.get("truck_id", "")
    truck_id = truck_id.strip() if truck_id is not None else ""
    
    source = trip_data.get("source", "")
    source = source.strip() if source is not None else ""
    
    destination = trip_data.get("destination", "")
    destination = destination.strip() if destination is not None else ""
    
    distance_raw = trip_data.get("distance", "")
    distance_str = str(distance_raw).strip() if distance_raw is not None else ""
    
    cargo_type = trip_data.get("cargo_type", "")
    cargo_type = cargo_type.strip() if cargo_type is not None else ""
    
    start_date = trip_data.get("start_date", "")
    start_date = start_date.strip() if start_date is not None else ""
    
    end_date = trip_data.get("end_date", "")
    end_date = end_date.strip() if end_date is not None else ""
    
    trip_status = trip_data.get("trip_status", "")
    trip_status = trip_status.strip() if trip_status is not None else ""
    
    if not driver_id:
        return False, "Please select Driver ID."
    if not truck_id:
        return False, "Please select Truck ID."
    if not source:
        return False, "Please enter Source."
    if not destination:
        return False, "Please enter Destination."
    if not distance_str:
        return False, "Please enter Distance (KM)."
    if not cargo_type:
        return False, "Please select Cargo Type."
    if not start_date:
        return False, "Please select Start Date."
    if not end_date:
        return False, "Please select End Date."
    if not trip_status:
        return False, "Please select Trip Status."
        
    # 2. Distance Validation (Float > 0)
    try:
        distance = float(distance_str)
        if distance <= 0:
            return False, "Distance must be greater than zero."
    except ValueError:
        return False, "Distance must be a valid number."
        
    # 3. Cargo Type Validation
    valid_cargos = ["Food", "Electronics", "Furniture", "Steel", "Cement", "Medicine", "Textiles", "Other"]
    if cargo_type not in valid_cargos:
        return False, f"Cargo Type must be one of: {', '.join(valid_cargos)}."
        
    # 4. Trip Status Validation
    valid_statuses = ["Scheduled", "In Progress", "Completed", "Cancelled", "Rejected"]
    if trip_status not in valid_statuses:
        return False, f"Trip Status must be one of: {', '.join(valid_statuses)}."
        
    # 5. Date Format and Range Validations (YYYY-MM-DD)
    date_regex = r"^\d{4}-\d{2}-\d{2}$"
    
    if not re.match(date_regex, start_date):
        return False, "Start Date must be in YYYY-MM-DD format."
    try:
        s_date = datetime.strptime(start_date, "%Y-%m-%d")
    except ValueError:
        return False, "Start Date is an invalid calendar date."
        
    if not re.match(date_regex, end_date):
        return False, "End Date must be in YYYY-MM-DD format."
    try:
        e_date = datetime.strptime(end_date, "%Y-%m-%d")
    except ValueError:
        return False, "End Date is an invalid calendar date."
        
    # Check start date is not before today
    today = datetime.now().date()
    if s_date.date() < today:
        return False, "Start date cannot be in the past."
        
    # Check end date is not before today
    if e_date.date() < today:
        return False, "End date cannot be in the past."
        
    # Check start date is not after end date
    if e_date.date() < s_date.date():
        return False, "End date cannot be earlier than start date."
        
    # 6. Driver Trip Salary Validation
    salary_raw = trip_data.get("driver_trip_salary")
    if salary_raw is not None:
        salary_str = str(salary_raw).strip()
        if salary_str:
            try:
                salary = float(salary_str)
                if salary < 0:
                    return False, "Driver Trip Salary cannot be negative."
            except ValueError:
                return False, "Driver Trip Salary must be a valid number."
        
    return True, ""


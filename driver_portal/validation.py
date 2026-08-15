"""
Validation module for Logistics and Transportation Analytics - Driver Portal.
Provides validation checking for driver portal forms, such as trip rejection.
"""

def validate_rejection(reason_type: str, custom_reason: str) -> tuple[bool, str]:
    """
    Validates trip rejection reason data.
    
    Args:
        reason_type (str): Selected reason category.
        custom_reason (str): Accompanying text for custom reasons.
        
    Returns:
        tuple[bool, str]: (is_valid, error_message)
    """
    clean_type = reason_type.strip() if reason_type else ""
    clean_custom = custom_reason.strip() if custom_reason else ""
    
    if not clean_type:
        return False, "⚠️ Please select a rejection reason."
        
    if clean_type == "Other" and not clean_custom:
        return False, "⚠️ Please enter a custom explanation for 'Other'."
        
    return True, ""


def validate_trip_expenses(
    fuel_expense_str: str,
    other_expense_str: str,
    other_desc: str = "",
    fuel_bill_path: str = ""
) -> tuple[bool, str, float, float, float]:
    """
    Validates trip expense inputs and calculates total expense.
    
    Args:
        fuel_expense_str (str): Entered fuel expense amount.
        other_expense_str (str): Entered other expense amount.
        other_desc (str): Description for other expenses.
        fuel_bill_path (str): File path for uploaded fuel receipt/bill.
        
    Returns:
        tuple[bool, str, float, float, float]: 
            (is_valid, error_message, fuel_expense_val, other_expense_val, total_expense_val)
    """
    fuel_clean = fuel_expense_str.strip() if fuel_expense_str else "0"
    other_clean = other_expense_str.strip() if other_expense_str else "0"
    desc_clean = other_desc.strip() if other_desc else ""
    
    # If both fields are completely empty
    if not fuel_expense_str.strip() and not other_expense_str.strip():
        return False, "⚠️ Please enter at least a Fuel Expense or Other Expense amount.", 0.0, 0.0, 0.0
        
    # Validate Fuel Expense
    try:
        fuel_val = float(fuel_clean)
        if fuel_val < 0:
            return False, "⚠️ Fuel Expense cannot be negative.", 0.0, 0.0, 0.0
    except ValueError:
        return False, "⚠️ Fuel Expense must be a valid numeric amount (e.g. 1500.00).", 0.0, 0.0, 0.0
        
    # Validate Other Expense
    try:
        other_val = float(other_clean)
        if other_val < 0:
            return False, "⚠️ Other Expense cannot be negative.", 0.0, 0.0, 0.0
    except ValueError:
        return False, "⚠️ Other Expense must be a valid numeric amount (e.g. 250.00).", 0.0, 0.0, 0.0
        
    total_val = round(fuel_val + other_val, 2)
    if total_val <= 0:
        return False, "⚠️ Total Expense must be greater than ₹0.00.", 0.0, 0.0, 0.0
        
    if other_val > 0 and not desc_clean:
        return False, "⚠️ Please provide a description for the Other Expense amount.", fuel_val, other_val, total_val
        
    return True, "", fuel_val, other_val, total_val


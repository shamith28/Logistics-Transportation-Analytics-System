"""
Trip Expenses Service module for Logistics & Transportation Analytics System.
Manages database operations (CRUD & Read) for the existing TRIP_EXPENSES Snowflake table.
Provides administrative retrieval, search, and PDF retrieval functionality.
"""

import os
import sys
import time
import logging
import traceback
import subprocess
from database.snowflake_connection import get_connection

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_trip_expenses_for_admin(trip_id: str = None) -> dict | None:
    """
    Fetches the trip expense record for a specific trip ID from the existing TRIP_EXPENSES table.
    
    Args:
        trip_id (str): The Trip ID to search for.
        
    Returns:
        dict | None: Dictionary of the expense record or None if not found.
    """
    if not trip_id:
        return None
        
    clean_trip = trip_id.strip().upper()
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return None
            
        cursor = conn.cursor()
        cursor.execute("""
            SELECT EXPENSE_ID, TRIP_ID, DRIVER_ID, TRUCK_ID,
                   FUEL_EXPENSE, FUEL_BILL_PATH, OTHER_EXPENSE,
                   OTHER_EXPENSE_DESC, TOTAL_EXPENSE, CREATED_AT
            FROM TRIP_EXPENSES
            WHERE UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))
            ORDER BY CREATED_AT DESC
            LIMIT 1
        """, (clean_trip,))
        
        row = cursor.fetchone()
        if not row:
            return None
            
        created_at_str = ""
        if row[9]:
            try:
                created_at_str = row[9].strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                created_at_str = str(row[9])
                
        return {
            "expense_id": row[0] or "",
            "trip_id": row[1] or "",
            "driver_id": row[2] or "",
            "truck_id": row[3] or "",
            "fuel_expense": float(row[4] or 0.0),
            "fuel_bill_path": row[5] or "",
            "other_expense": float(row[6] or 0.0),
            "other_expense_desc": row[7] or "",
            "total_expense": float(row[8] or 0.0),
            "created_at": created_at_str
        }
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error fetching expense for trip '{clean_trip}': {e}", exc_info=True)
        return None
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception:
                pass
        if conn:
            try:
                conn.close()
            except Exception:
                pass


def has_expense(trip_id: str) -> bool:
    """
    Checks if an expense record already exists for the specified Trip ID in TRIP_EXPENSES.
    """
    if not trip_id:
        return False
        
    clean_trip = trip_id.strip().upper()
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False
            
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM TRIP_EXPENSES WHERE UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))", (clean_trip,))
        row = cursor.fetchone()
        return bool(row and row[0] > 0)
    except Exception as e:
        logger.error(f"Error checking if trip has expenses: {e}")
        return False
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception:
                pass
        if conn:
            try:
                conn.close()
            except Exception:
                pass


def get_all_trip_expenses(search_query: str = None) -> list[dict]:
    """
    Retrieves all records from the existing TRIP_EXPENSES table in Snowflake with optional search filtering.
    
    Args:
        search_query (str, optional): Search term for filtering by Expense ID, Trip ID, Driver ID, Truck ID, or description.
        
    Returns:
        list[dict]: List of expense records.
    """
    start_time = time.time()
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return []
            
        cursor = conn.cursor()
        
        base_query = """
            SELECT EXPENSE_ID, TRIP_ID, DRIVER_ID, TRUCK_ID,
                   FUEL_EXPENSE, FUEL_BILL_PATH, OTHER_EXPENSE,
                   OTHER_EXPENSE_DESC, TOTAL_EXPENSE, CREATED_AT
            FROM TRIP_EXPENSES
        """
        
        params = []
        if search_query and str(search_query).strip():
            term = f"%{str(search_query).strip().upper()}%"
            base_query += """
                WHERE UPPER(TRIM(EXPENSE_ID)) LIKE %s
                   OR UPPER(TRIM(TRIP_ID)) LIKE %s
                   OR UPPER(TRIM(DRIVER_ID)) LIKE %s
                   OR UPPER(TRIM(TRUCK_ID)) LIKE %s
                   OR UPPER(TRIM(COALESCE(OTHER_EXPENSE_DESC, ''))) LIKE %s
            """
            params = [term, term, term, term, term]
            
        base_query += " ORDER BY CREATED_AT DESC, EXPENSE_ID DESC"
        
        if params:
            cursor.execute(base_query, tuple(params))
        else:
            cursor.execute(base_query)
            
        rows = cursor.fetchall()
        results = []
        for r in rows:
            created_at_str = ""
            if r[9]:
                try:
                    created_at_str = r[9].strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    created_at_str = str(r[9])
                    
            results.append({
                "expense_id": r[0] or "",
                "trip_id": r[1] or "",
                "driver_id": r[2] or "",
                "truck_id": r[3] or "",
                "fuel_expense": float(r[4] or 0.0),
                "fuel_bill_path": r[5] or "",
                "other_expense": float(r[6] or 0.0),
                "other_expense_desc": r[7] or "",
                "total_expense": float(r[8] or 0.0),
                "created_at": created_at_str
            })
            
        elapsed = time.time() - start_time
        logger.info(f"get_all_trip_expenses returned {len(results)} rows in {elapsed:.2f}s")
        return results
        
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error fetching all trip expenses: {e}", exc_info=True)
        return []
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception:
                pass
        if conn:
            try:
                conn.close()
            except Exception:
                pass


def open_fuel_bill_pdf(file_path: str) -> tuple[bool, str]:
    """
    Opens the actual PDF uploaded by the driver using the operating system's default viewer.
    Handles relative paths, absolute paths, and archives in assets/fuel_bills.
    
    Args:
        file_path (str): The stored FUEL_BILL_PATH.
        
    Returns:
        tuple[bool, str]: (is_success, status_message)
    """
    if not file_path or not str(file_path).strip():
        return False, "No PDF Uploaded"
        
    clean_path = str(file_path).strip()
    
    # Candidate lookup paths
    candidate_paths = [
        clean_path,
        os.path.abspath(clean_path),
        os.path.join(PROJECT_ROOT, clean_path),
        os.path.join(PROJECT_ROOT, "assets", "fuel_bills", os.path.basename(clean_path)),
        os.path.join(PROJECT_ROOT, "assets", clean_path),
    ]
    
    resolved_path = None
    for p in candidate_paths:
        if p and os.path.exists(p) and os.path.isfile(p):
            resolved_path = os.path.abspath(p)
            break
            
    if not resolved_path:
        logger.error(f"Fuel bill PDF not found on disk. Looked at candidate paths: {candidate_paths}")
        return False, f"PDF file could not be found.\n\nExpected path: {clean_path}"
        
    try:
        if sys.platform.startswith("win"):
            os.startfile(resolved_path)
        elif sys.platform.startswith("darwin"):
            subprocess.run(["open", resolved_path], check=True)
        else:
            subprocess.run(["xdg-open", resolved_path], check=True)
            
        logger.info(f"Successfully launched default viewer for PDF: {resolved_path}")
        return True, f"Opened {os.path.basename(resolved_path)}"
    except Exception as e:
        logger.error(f"Failed to launch PDF viewer for '{resolved_path}': {e}", exc_info=True)
        return False, f"Unable to open PDF.\n\n{str(e)}"

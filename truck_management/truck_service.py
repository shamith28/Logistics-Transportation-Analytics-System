"""
Truck Service module for Logistics & Transportation Analytics System.
Acts as a decoupled service layer managing database operations (CRUD) for Truck records.
"""

import logging
from database.snowflake_connection import get_connection

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def _row_to_dict(row) -> dict:
    """
    Helper function to convert a Snowflake TRUCKS table row to a dictionary matching the UI model.
    """
    return {
        "truck_id": row[0],
        "truck_number": row[1] if row[1] is not None else "",
        "truck_type": row[2] if row[2] is not None else "",
        "capacity": str(row[3]) if row[3] is not None else "0.0",
        "fuel_type": row[4] if row[4] is not None else "Diesel",
        "truck_status": row[5] if row[5] is not None else "Available"
    }


def _generate_next_truck_id(cursor) -> str:
    """
    Auto-generates the next sequential Truck ID in format TRKxxx by querying the TRUCKS table.
    """
    cursor.execute("SELECT TRUCK_ID FROM TRUCKS")
    rows = cursor.fetchall()
    
    ids = []
    for row in rows:
        key = row[0]
        if key:
            key_clean = key.strip().upper()
            if key_clean.startswith("TRK") and len(key_clean) > 3:
                try:
                    num = int(key_clean[3:])
                    ids.append(num)
                except ValueError:
                    pass
                
    if not ids:
        return "TRK001"
        
    next_num = max(ids) + 1
    return f"TRK{next_num:03d}"


def is_truck_on_active_trip(truck_id: str) -> bool:
    """
    Checks if a truck is currently assigned to an active 'In Progress' trip in TRIPS.
    """
    if not truck_id:
        return False
    clean_id = truck_id.strip().upper()
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) 
            FROM TRIPS 
            WHERE UPPER(TRIM(TRUCK_ID)) = %s 
              AND UPPER(TRIM(TRIP_STATUS)) = 'IN PROGRESS'
        """, (clean_id,))
        row = cursor.fetchone()
        return bool(row and row[0] > 0)
    except Exception as e:
        logger.error(f"Error checking if truck {clean_id} is on active trip: {e}")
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


def get_all_trucks() -> list[dict]:
    """
    Retrieves all truck records with dynamic status reflecting active trips.
    
    Returns:
        list[dict]: A list of truck records.
    """
    logger.info("Service: Fetching all truck records from Snowflake.")
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            logger.error("Database connection failed.")
            return []
        
        cursor = conn.cursor()
        cursor.execute("""
            SELECT t.TRUCK_ID, t.TRUCK_NUMBER, t.TRUCK_TYPE, t.CAPACITY_TONS, t.FUEL_TYPE,
                   CASE 
                       WHEN EXISTS (
                           SELECT 1 FROM TRIPS tr 
                           WHERE UPPER(TRIM(tr.TRUCK_ID)) = UPPER(TRIM(t.TRUCK_ID))
                             AND UPPER(TRIM(tr.TRIP_STATUS)) = 'IN PROGRESS'
                       ) THEN 'On Trip'
                       WHEN UPPER(TRIM(COALESCE(t.TRUCK_STATUS, ''))) = 'ON TRIP' AND NOT EXISTS (
                           SELECT 1 FROM TRIPS tr 
                           WHERE UPPER(TRIM(tr.TRUCK_ID)) = UPPER(TRIM(t.TRUCK_ID))
                             AND UPPER(TRIM(tr.TRIP_STATUS)) = 'IN PROGRESS'
                       ) THEN 'Available'
                       ELSE COALESCE(t.TRUCK_STATUS, 'Available')
                   END AS DYNAMIC_TRUCK_STATUS
            FROM TRUCKS t
            ORDER BY t.TRUCK_ID
        """)
        rows = cursor.fetchall()
        return [_row_to_dict(row) for row in rows]
    except Exception as e:
        logger.error(f"Error fetching all trucks: {e}", exc_info=True)
        return []
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception as ce:
                logger.error(f"Error closing cursor: {ce}")
        if conn:
            try:
                conn.close()
            except Exception as ce:
                logger.error(f"Error closing connection: {ce}")


def get_truck_by_id(truck_id: str) -> dict | None:
    """
    Retrieves a truck record by its unique ID (case-insensitive) with dynamic status.
    
    Args:
        truck_id (str): The truck's ID.
        
    Returns:
        dict | None: The truck record or None if not found.
    """
    clean_id = truck_id.strip().upper() if truck_id else ""
    logger.info(f"Service: Fetching truck record for ID: {clean_id}")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            logger.error("Database connection failed.")
            return None
        
        cursor = conn.cursor()
        cursor.execute("""
            SELECT t.TRUCK_ID, t.TRUCK_NUMBER, t.TRUCK_TYPE, t.CAPACITY_TONS, t.FUEL_TYPE,
                   CASE 
                       WHEN EXISTS (
                           SELECT 1 FROM TRIPS tr 
                           WHERE UPPER(TRIM(tr.TRUCK_ID)) = UPPER(TRIM(t.TRUCK_ID))
                             AND UPPER(TRIM(tr.TRIP_STATUS)) = 'IN PROGRESS'
                       ) THEN 'On Trip'
                       WHEN UPPER(TRIM(COALESCE(t.TRUCK_STATUS, ''))) = 'ON TRIP' AND NOT EXISTS (
                           SELECT 1 FROM TRIPS tr 
                           WHERE UPPER(TRIM(tr.TRUCK_ID)) = UPPER(TRIM(t.TRUCK_ID))
                             AND UPPER(TRIM(tr.TRIP_STATUS)) = 'IN PROGRESS'
                       ) THEN 'Available'
                       ELSE COALESCE(t.TRUCK_STATUS, 'Available')
                   END AS DYNAMIC_TRUCK_STATUS
            FROM TRUCKS t
            WHERE UPPER(TRIM(t.TRUCK_ID)) = %s
        """, (clean_id,))
        row = cursor.fetchone()
        return _row_to_dict(row) if row else None
    except Exception as e:
        logger.error(f"Error fetching truck by ID '{clean_id}': {e}", exc_info=True)
        return None
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception as ce:
                logger.error(f"Error closing cursor: {ce}")
        if conn:
            try:
                conn.close()
            except Exception as ce:
                logger.error(f"Error closing connection: {ce}")


def add_truck(truck_data: dict) -> tuple[bool, str, str]:
    """
    Inserts a new truck record. Auto-generates the Truck ID.
    
    Args:
        truck_data (dict): The truck information (excluding truck_id).
        
    Returns:
        tuple[bool, str, str]: (success_status, message, generated_truck_id)
    """
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Unable to connect to Snowflake database.", ""
        
        cursor = conn.cursor()
        
        # Auto-generate next truck ID
        truck_id = _generate_next_truck_id(cursor)
        logger.info(f"Service: Adding new truck record. Assigned ID: {truck_id}")
        
        # Convert capacity safely
        capacity_val = 0.0
        if str(truck_data.get("capacity", "")).strip():
            try:
                capacity_val = float(str(truck_data.get("capacity", "")).strip())
            except ValueError:
                pass
                
        cursor.execute("""
            INSERT INTO TRUCKS (TRUCK_ID, TRUCK_NUMBER, TRUCK_TYPE, CAPACITY_TONS, FUEL_TYPE, TRUCK_STATUS, CREATED_AT, UPDATED_AT)
            VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP())
        """, (
            truck_id,
            str(truck_data.get("truck_number") or "").strip(),
            str(truck_data.get("truck_type") or "").strip(),
            capacity_val,
            str(truck_data.get("fuel_type") or "Diesel"),
            str(truck_data.get("truck_status") or "Available")
        ))
        
        conn.commit()
        logger.info(f"Truck {truck_id} added successfully. Transaction committed.")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            create_notification(
                event_type="Truck Added",
                title="New Truck Added",
                message=f"Truck {truck_id} ({str(truck_data.get('truck_number') or '').strip()}) was added successfully.",
                module_name="Trucks",
                record_id=truck_id,
                truck_id=truck_id
            )
        except Exception as ne:
            logger.error(f"Failed to create notification for truck addition: {ne}")
            
        return True, "✅ Truck added successfully.", truck_id
    except Exception as e:
        logger.error(f"Error adding truck: {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"❌ Failed to add truck: {str(e)}", ""
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception as ce:
                logger.error(f"Error closing cursor: {ce}")
        if conn:
            try:
                conn.close()
            except Exception as ce:
                logger.error(f"Error closing connection: {ce}")


def update_truck(truck_id: str, truck_data: dict) -> tuple[bool, str]:
    """
    Updates details for an existing truck record.
    Rejects update if truck is currently on an active trip.
    
    Args:
        truck_id (str): The ID of the truck to update.
        truck_data (dict): Dictionary containing updated fields.
        
    Returns:
        tuple[bool, str]: (success_status, message)
    """
    clean_id = truck_id.strip().upper() if truck_id else ""
    logger.info(f"Service: Updating truck record for ID: {clean_id}")
    
    # Requirement: Prevent editing while On Trip through all edit paths
    if is_truck_on_active_trip(clean_id):
        logger.warning(f"Update rejected: Truck '{clean_id}' is on an active trip and cannot be edited.")
        return False, "Truck is currently on an active trip and cannot be edited."
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Unable to connect to Snowflake database."
        
        cursor = conn.cursor()
        
        # Get old status for comparison before updating
        old_status = None
        try:
            cursor.execute("SELECT TRUCK_STATUS FROM TRUCKS WHERE TRUCK_ID = %s", (clean_id,))
            old_status_row = cursor.fetchone()
            old_status = old_status_row[0].strip() if old_status_row and old_status_row[0] else None
        except Exception as ge:
            logger.error(f"Could not fetch old status: {ge}")
        
        # Convert capacity safely
        capacity_val = 0.0
        if str(truck_data.get("capacity", "")).strip():
            try:
                capacity_val = float(str(truck_data.get("capacity", "")).strip())
            except ValueError:
                pass
                
        # Update truck details
        cursor.execute("""
            UPDATE TRUCKS
            SET TRUCK_NUMBER = %s,
                TRUCK_TYPE = %s,
                CAPACITY_TONS = %s,
                FUEL_TYPE = %s,
                TRUCK_STATUS = %s,
                UPDATED_AT = CURRENT_TIMESTAMP()
            WHERE TRUCK_ID = %s
        """, (
            str(truck_data.get("truck_number") or "").strip(),
            str(truck_data.get("truck_type") or "").strip(),
            capacity_val,
            str(truck_data.get("fuel_type") or "Diesel"),
            str(truck_data.get("truck_status") or "Available"),
            clean_id
        ))
        
        rowcount = cursor.rowcount
        if rowcount == 0:
            conn.rollback()
            logger.warning(f"Update failed: Truck ID '{clean_id}' not found.")
            return False, "❌ Truck ID not found."
            
        conn.commit()
        logger.info(f"Truck {clean_id} updated. Transaction committed.")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            new_status = str(truck_data.get("truck_status") or "Available").strip()
            
            create_notification(
                event_type="Truck Updated",
                title="Truck Updated",
                message=f"Truck {clean_id} details were updated.",
                module_name="Trucks",
                record_id=clean_id,
                truck_id=clean_id
            )
            
            if old_status and old_status != new_status:
                create_notification(
                    event_type="Truck Status Updated",
                    title="Truck Status Updated",
                    message=f"Truck {clean_id} status changed to {new_status}.",
                    module_name="Trucks",
                    record_id=clean_id,
                    truck_id=clean_id
                )
        except Exception as ne:
            logger.error(f"Failed to create notification for truck update: {ne}")
            
        return True, "✅ Truck updated successfully."
    except Exception as e:
        logger.error(f"Error updating truck '{clean_id}': {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"❌ Failed to update truck: {str(e)}"
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception as ce:
                logger.error(f"Error closing cursor: {ce}")
        if conn:
            try:
                conn.close()
            except Exception as ce:
                logger.error(f"Error closing connection: {ce}")


def delete_truck(truck_id: str) -> tuple[bool, str]:
    """
    Deletes a truck record.
    
    Args:
        truck_id (str): The ID of the truck to remove.
        
    Returns:
        tuple[bool, str]: (success_status, message)
    """
    clean_id = truck_id.strip().upper() if truck_id else ""
    logger.info(f"Service: Deleting truck record for ID: {clean_id}")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Unable to connect to Snowflake database."
        
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM TRUCKS WHERE TRUCK_ID = %s", (clean_id,))
        
        rowcount = cursor.rowcount
        if rowcount == 0:
            conn.rollback()
            logger.warning(f"Delete failed: Truck ID '{clean_id}' not found.")
            return False, "❌ Truck ID not found."
            
        conn.commit()
        logger.info(f"Truck {clean_id} deleted. Transaction committed.")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            create_notification(
                event_type="Truck Removed",
                title="Truck Removed",
                message=f"Truck {clean_id} was removed.",
                module_name="Trucks",
                record_id=clean_id,
                truck_id=clean_id
            )
        except Exception as ne:
            logger.error(f"Failed to create notification for truck deletion: {ne}")
            
        return True, "✅ Truck deleted successfully."
    except Exception as e:
        logger.error(f"Error deleting truck '{clean_id}': {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"❌ Failed to delete truck: {str(e)}"
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception as ce:
                logger.error(f"Error closing cursor: {ce}")
        if conn:
            try:
                conn.close()
            except Exception as ce:
                logger.error(f"Error closing connection: {ce}")


def search_trucks(truck_id_query: str) -> list[dict]:
    """
    Searches exact Truck ID (case-insensitive) with dynamic status.
    
    Args:
        truck_id_query (str): The truck ID search query.
        
    Returns:
        list[dict]: A list containing the matched truck, or empty list.
    """
    query = truck_id_query.strip().upper() if truck_id_query else ""
    logger.info(f"Service: Searching trucks matching ID: '{query}'")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            logger.error("Database connection failed.")
            return []
        
        cursor = conn.cursor()
        cursor.execute("""
            SELECT t.TRUCK_ID, t.TRUCK_NUMBER, t.TRUCK_TYPE, t.CAPACITY_TONS, t.FUEL_TYPE,
                   CASE 
                       WHEN EXISTS (
                           SELECT 1 FROM TRIPS tr 
                           WHERE UPPER(TRIM(tr.TRUCK_ID)) = UPPER(TRIM(t.TRUCK_ID))
                             AND UPPER(TRIM(tr.TRIP_STATUS)) = 'IN PROGRESS'
                       ) THEN 'On Trip'
                       WHEN UPPER(TRIM(COALESCE(t.TRUCK_STATUS, ''))) = 'ON TRIP' AND NOT EXISTS (
                           SELECT 1 FROM TRIPS tr 
                           WHERE UPPER(TRIM(tr.TRUCK_ID)) = UPPER(TRIM(t.TRUCK_ID))
                             AND UPPER(TRIM(tr.TRIP_STATUS)) = 'IN PROGRESS'
                       ) THEN 'Available'
                       ELSE COALESCE(t.TRUCK_STATUS, 'Available')
                   END AS DYNAMIC_TRUCK_STATUS
            FROM TRUCKS t
            WHERE UPPER(TRIM(t.TRUCK_ID)) = %s
        """, (query,))
        row = cursor.fetchone()
        return [_row_to_dict(row)] if row else []
    except Exception as e:
        logger.error(f"Error searching trucks query '{query}': {e}", exc_info=True)
        return []
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception as ce:
                logger.error(f"Error closing cursor: {ce}")
        if conn:
            try:
                conn.close()
            except Exception as ce:
                logger.error(f"Error closing connection: {ce}")





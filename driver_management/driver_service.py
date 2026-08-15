"""
Driver Service module for Logistics & Transportation Analytics System.
Manages Snowflake database storage and CRUD operations for Driver records.
"""

import logging
from database.snowflake_connection import get_connection

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def _row_to_dict(row) -> dict:
    """
    Helper function to convert a Snowflake DRIVERS table row to a dictionary matching the UI model.
    """
    return {
        "driver_id": row[0],
        "name": row[1] if row[1] is not None else "",
        "mobile": row[2] if row[2] is not None else "",
        "email": row[3] if row[3] is not None else "",
        "address": row[4] if row[4] is not None else "",
        "gender": row[5] if row[5] is not None else "Male",
        "age": str(row[6]) if row[6] is not None else "",
        "license_no": row[7] if row[7] is not None else "",
        "status": row[8] if row[8] is not None else "Available"
    }


def _generate_next_driver_id(cursor) -> str:
    """
    Auto-generates the next sequential Driver ID in format DRVxxx by querying the DRIVERS table.
    """
    cursor.execute("SELECT DRIVER_ID FROM DRIVERS")
    rows = cursor.fetchall()
    
    ids = []
    for row in rows:
        key = row[0]
        if key:
            key_clean = key.strip().upper()
            if key_clean.startswith("DRV") and len(key_clean) > 3:
                try:
                    num = int(key_clean[3:])
                    ids.append(num)
                except ValueError:
                    pass
                
    if not ids:
        return "DRV001"
        
    next_num = max(ids) + 1
    return f"DRV{next_num:03d}"


def get_all_drivers() -> list[dict]:
    """
    Retrieves all driver records from the database.
    
    Returns:
        list[dict]: A list of driver records (each as a dict).
    """
    logger.info("Fetching all driver records from Snowflake.")
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            logger.error("Database connection failed.")
            return []
        
        cursor = conn.cursor()
        cursor.execute("""
            SELECT DRIVER_ID, DRIVER_NAME, MOBILE_NUMBER, EMAIL, ADDRESS, GENDER, AGE, DRIVING_LICENSE_NUMBER, DRIVER_STATUS
            FROM DRIVERS
            ORDER BY DRIVER_ID
        """)
        rows = cursor.fetchall()
        return [_row_to_dict(row) for row in rows]
    except Exception as e:
        logger.error(f"Error fetching all drivers: {e}", exc_info=True)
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


def get_driver_by_id(driver_id: str) -> dict | None:
    """
    Retrieves a driver record by their unique ID (case-insensitive).
    
    Args:
        driver_id (str): The driver's ID.
        
    Returns:
        dict | None: The driver record or None if not found.
    """
    clean_id = driver_id.strip().upper() if driver_id else ""
    logger.info(f"Fetching driver record for ID: {clean_id}")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            logger.error("Database connection failed.")
            return None
        
        cursor = conn.cursor()
        cursor.execute("""
            SELECT DRIVER_ID, DRIVER_NAME, MOBILE_NUMBER, EMAIL, ADDRESS, GENDER, AGE, DRIVING_LICENSE_NUMBER, DRIVER_STATUS
            FROM DRIVERS
            WHERE DRIVER_ID = %s
        """, (clean_id,))
        row = cursor.fetchone()
        return _row_to_dict(row) if row else None
    except Exception as e:
        logger.error(f"Error fetching driver by ID '{clean_id}': {e}", exc_info=True)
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


def add_driver(driver_data: dict) -> tuple[bool, str, str]:
    """
    Inserts a new driver record. Auto-generates the Driver ID.
    
    Args:
        driver_data (dict): The driver information (excluding driver_id).
        
    Returns:
        tuple[bool, str, str]: (success_status, message, generated_driver_id)
    """
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Unable to connect to Snowflake database.", ""
        
        cursor = conn.cursor()
        
        # Auto-generate next driver ID using the current database transaction
        driver_id = _generate_next_driver_id(cursor)
        logger.info(f"Adding new driver record. Assigned ID: {driver_id}")
        
        # Parse age to integer safely
        age_val = None
        age_str = str(driver_data.get("age") or "").strip()
        if age_str:
            try:
                age_val = int(age_str)
            except ValueError:
                pass

        cursor.execute("""
            INSERT INTO DRIVERS (DRIVER_ID, DRIVER_NAME, MOBILE_NUMBER, EMAIL, ADDRESS, GENDER, AGE, DRIVING_LICENSE_NUMBER, DRIVER_STATUS, CREATED_AT, UPDATED_AT)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP())
        """, (
            driver_id,
            str(driver_data.get("name") or "").strip(),
            str(driver_data.get("mobile") or "").strip(),
            str(driver_data.get("email") or "").strip(),
            str(driver_data.get("address") or "").strip(),
            str(driver_data.get("gender") or "Male"),
            age_val,
            str(driver_data.get("license_no") or "").strip(),
            str(driver_data.get("status") or "Available")
        ))
        
        conn.commit()
        logger.info(f"Driver {driver_id} added successfully and committed.")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            create_notification(
                event_type="Driver Added",
                title="New Driver Added",
                message=f"Driver {driver_id} - {str(driver_data.get('name') or '').strip()} was added successfully.",
                module_name="Drivers",
                record_id=driver_id,
                driver_id=driver_id
            )
        except Exception as ne:
            logger.error(f"Failed to create notification for driver addition: {ne}")
            
        return True, f"Driver registered successfully with ID: {driver_id}.", driver_id
    except Exception as e:
        logger.error(f"Error adding driver: {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"Failed to add driver: {str(e)}", ""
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

def update_driver(driver_id: str, driver_data: dict) -> tuple[bool, str]:
    """
    Updates details for an existing driver record.
    
    Args:
        driver_id (str): The ID of the driver to update.
        driver_data (dict): Dictionary containing updated fields.
        
    Returns:
        tuple[bool, str]: (success_status, message)
    """
    clean_id = driver_id.strip().upper() if driver_id else ""
    logger.info(f"Updating driver record for ID: {clean_id}")
    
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
            cursor.execute("SELECT DRIVER_STATUS FROM DRIVERS WHERE DRIVER_ID = %s", (clean_id,))
            old_status_row = cursor.fetchone()
            old_status = old_status_row[0].strip() if old_status_row and old_status_row[0] else None
        except Exception as ge:
            logger.error(f"Could not fetch old status: {ge}")
            
        if old_status and old_status.strip().title() == "On Trip":
            cursor.close()
            conn.close()
            logger.warning(f"Update rejected: Driver '{clean_id}' is currently On Trip.")
            return False, "Updates are prohibited for drivers currently On Trip."
        
        # Parse age to integer safely
        age_val = None
        age_str = str(driver_data.get("age") or "").strip()
        if age_str:
            try:
                age_val = int(age_str)
            except ValueError:
                pass
                
        cursor.execute("""
            UPDATE DRIVERS
            SET DRIVER_NAME = %s,
                MOBILE_NUMBER = %s,
                EMAIL = %s,
                ADDRESS = %s,
                GENDER = %s,
                AGE = %s,
                DRIVING_LICENSE_NUMBER = %s,
                DRIVER_STATUS = %s,
                UPDATED_AT = CURRENT_TIMESTAMP()
            WHERE DRIVER_ID = %s
        """, (
            str(driver_data.get("name") or "").strip(),
            str(driver_data.get("mobile") or "").strip(),
            str(driver_data.get("email") or "").strip(),
            str(driver_data.get("address") or "").strip(),
            str(driver_data.get("gender") or "Male"),
            age_val,
            str(driver_data.get("license_no") or "").strip(),
            str(driver_data.get("status") or "Available"),
            clean_id
        ))
        
        rowcount = cursor.rowcount
        if rowcount == 0:
            conn.rollback()
            logger.warning(f"Update failed: Driver ID '{clean_id}' not found.")
            return False, f"Driver ID '{clean_id}' not found."
            
        conn.commit()
        logger.info(f"Driver ID '{clean_id}' updated successfully and committed. Rows affected: {rowcount}")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            new_status = str(driver_data.get("status") or "Available").strip()
            
            create_notification(
                event_type="Driver Updated",
                title="Driver Updated",
                message=f"Driver {clean_id} details were updated.",
                module_name="Drivers",
                record_id=clean_id,
                driver_id=clean_id
            )
            
            if old_status and old_status != new_status:
                create_notification(
                    event_type="Driver Status Updated",
                    title="Driver Status Updated",
                    message=f"Driver {clean_id} status changed to {new_status}.",
                    module_name="Drivers",
                    record_id=clean_id,
                    driver_id=clean_id
                )
        except Exception as ne:
            logger.error(f"Failed to create notification for driver update: {ne}")
            
        return True, f"Driver ID '{clean_id}' updated successfully."
    except Exception as e:
        logger.error(f"Error updating driver '{clean_id}': {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"Failed to update driver: {str(e)}"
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


def delete_driver(driver_id: str) -> tuple[bool, str]:
    """
    Deletes a driver record from the database.
    
    Args:
        driver_id (str): The ID of the driver to remove.
        
    Returns:
        tuple[bool, str]: (success_status, message)
    """
    clean_id = driver_id.strip().upper() if driver_id else ""
    logger.info(f"Deleting driver record for ID: {clean_id}")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Unable to connect to Snowflake database."
        
        cursor = conn.cursor()
        cursor.execute("""
            DELETE FROM DRIVERS
            WHERE DRIVER_ID = %s
        """, (clean_id,))
        
        rowcount = cursor.rowcount
        if rowcount == 0:
            conn.rollback()
            logger.warning(f"Delete failed: Driver ID '{clean_id}' not found.")
            return False, f"Driver ID '{clean_id}' not found."
            
        conn.commit()
        logger.info(f"Driver ID '{clean_id}' deleted successfully. Rows affected: {rowcount}")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            create_notification(
                event_type="Driver Removed",
                title="Driver Removed",
                message=f"Driver {clean_id} was removed.",
                module_name="Drivers",
                record_id=clean_id,
                driver_id=clean_id
            )
        except Exception as ne:
            logger.error(f"Failed to create notification for driver deletion: {ne}")
            
        return True, f"Driver ID '{clean_id}' deleted successfully."
    except Exception as e:
        logger.error(f"Error deleting driver '{clean_id}': {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"Failed to delete driver: {str(e)}"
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


def search_drivers(driver_id_query: str) -> list[dict]:
    """
    Searches exact Driver ID (case-insensitive search).
    
    Args:
        driver_id_query (str): The driver ID or part of the ID.
        
    Returns:
        list[dict]: A list containing the matched driver, or empty list.
    """
    query = driver_id_query.strip().upper() if driver_id_query else ""
    logger.info(f"Searching drivers matching ID: '{query}'")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            logger.error("Database connection failed.")
            return []
        
        cursor = conn.cursor()
        cursor.execute("""
            SELECT DRIVER_ID, DRIVER_NAME, MOBILE_NUMBER, EMAIL, ADDRESS, GENDER, AGE, DRIVING_LICENSE_NUMBER, DRIVER_STATUS
            FROM DRIVERS
            WHERE DRIVER_ID = %s
        """, (query,))
        row = cursor.fetchone()
        return [_row_to_dict(row)] if row else []
    except Exception as e:
        logger.error(f"Error searching driver for query '{query}': {e}", exc_info=True)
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

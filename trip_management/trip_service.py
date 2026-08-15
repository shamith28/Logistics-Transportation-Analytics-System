"""
Trip Service module for Logistics & Transportation Analytics System.
Manages Snowflake database storage and CRUD operations for Trip records.
Contains automatic Driver and Truck status synchronization logic.
"""

import logging
from database.snowflake_connection import get_connection

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def _row_to_dict(row) -> dict:
    """
    Helper function to convert a Snowflake TRIPS table row to a dictionary matching the UI model.
    """
    return {
        "trip_id": row[0],
        "driver_id": row[1] if row[1] is not None else "",
        "truck_id": row[2] if row[2] is not None else "",
        "source": row[3] if row[3] is not None else "",
        "destination": row[4] if row[4] is not None else "",
        "distance": str(row[5]) if row[5] is not None else "0.0",
        "cargo_type": row[6] if row[6] is not None else "Other",
        "start_date": row[7].strftime("%Y-%m-%d") if row[7] is not None else "",
        "end_date": row[8].strftime("%Y-%m-%d") if row[8] is not None else "",
        "trip_status": row[9] if row[9] is not None else "Scheduled",
        "driver_trip_salary": float(row[10]) if len(row) > 10 and row[10] is not None else None
    }


def _generate_next_trip_id(cursor) -> str:
    """
    Auto-generates the next sequential Trip ID in format TRPxxx by querying the TRIPS table.
    """
    cursor.execute("SELECT TRIP_ID FROM TRIPS")
    rows = cursor.fetchall()
    
    ids = []
    for row in rows:
        key = row[0]
        if key:
            key_clean = key.strip().upper()
            if key_clean.startswith("TRP") and len(key_clean) > 3:
                try:
                    num = int(key_clean[3:])
                    ids.append(num)
                except ValueError:
                    pass
                
    if not ids:
        return "TRP001"
        
    next_num = max(ids) + 1
    return f"TRP{next_num:03d}"


def _sync_driver_and_truck_status(cursor, driver_ids: list, truck_ids: list):
    """
    Synchronizes status of drivers and trucks based on active trips in TRIPS table.
    Active trip statuses: 'Scheduled', 'In Progress'
    """
    for driver_id in filter(None, driver_ids):
        clean_driver_id = driver_id.strip().upper()
        cursor.execute("""
            SELECT COUNT(*) 
            FROM TRIPS 
            WHERE DRIVER_ID = %s AND TRIP_STATUS IN ('Scheduled', 'In Progress')
        """, (clean_driver_id,))
        active_count = cursor.fetchone()[0]
        
        new_status = "On Trip" if active_count > 0 else "Available"
        logger.info(f"Sync: Driver '{clean_driver_id}' has {active_count} active trips. Setting status to '{new_status}'.")
        cursor.execute("""
            UPDATE DRIVERS 
            SET DRIVER_STATUS = %s,
                UPDATED_AT = CURRENT_TIMESTAMP()
            WHERE DRIVER_ID = %s
        """, (new_status, clean_driver_id))

    for truck_id in filter(None, truck_ids):
        clean_truck_id = truck_id.strip().upper()
        cursor.execute("""
            SELECT COUNT(*) 
            FROM TRIPS 
            WHERE UPPER(TRIM(TRUCK_ID)) = %s AND UPPER(TRIM(TRIP_STATUS)) = 'IN PROGRESS'
        """, (clean_truck_id,))
        active_count = cursor.fetchone()[0]
        
        new_status = "On Trip" if active_count > 0 else "Available"
        logger.info(f"Sync: Truck '{clean_truck_id}' has {active_count} active in-progress trips. Setting status to '{new_status}'.")
        cursor.execute("""
            UPDATE TRUCKS 
            SET TRUCK_STATUS = %s,
                UPDATED_AT = CURRENT_TIMESTAMP()
            WHERE UPPER(TRIM(TRUCK_ID)) = %s
        """, (new_status, clean_truck_id))


def get_all_trips() -> list[dict]:
    """
    Retrieves all trip records from Snowflake database.
    
    Returns:
        list[dict]: A list of trip records.
    """
    logger.info("Service: Fetching all trip records from Snowflake.")
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return []
        cursor = conn.cursor()
        cursor.execute("""
            SELECT TRIP_ID, DRIVER_ID, TRUCK_ID, SOURCE, DESTINATION, DISTANCE_KM, CARGO_TYPE, START_DATE, END_DATE, TRIP_STATUS, DRIVER_TRIP_SALARY
            FROM TRIPS
            ORDER BY TRIP_ID
        """)
        rows = cursor.fetchall()
        return [_row_to_dict(row) for row in rows]
    except Exception as e:
        logger.error(f"Error fetching all trips: {e}", exc_info=True)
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


def get_trips_bundle() -> tuple[list[dict], list[str], list[str]]:
    """
    Fetches all trips, available drivers, and available trucks in a single database connection.
    Returns: (trips_list, available_drivers_list, available_trucks_list)
    """
    logger.info("Service: Fetching trips bundle (trips, drivers, trucks) from Snowflake.")
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return [], [], []
        cursor = conn.cursor()
        
        # 1. Fetch trips
        cursor.execute("""
            SELECT TRIP_ID, DRIVER_ID, TRUCK_ID, SOURCE, DESTINATION, DISTANCE_KM, CARGO_TYPE, START_DATE, END_DATE, TRIP_STATUS, DRIVER_TRIP_SALARY
            FROM TRIPS
            ORDER BY TRIP_ID
        """)
        trips = [_row_to_dict(row) for row in cursor.fetchall()]
        
        # 2. Fetch available drivers
        cursor.execute("""
            SELECT DRIVER_ID
            FROM DRIVERS
            WHERE UPPER(DRIVER_STATUS) = 'AVAILABLE'
            ORDER BY DRIVER_ID
        """)
        drivers = [row[0] for row in cursor.fetchall()]
        
        # 3. Fetch available trucks
        cursor.execute("""
            SELECT TRUCK_ID
            FROM TRUCKS
            WHERE UPPER(TRUCK_STATUS) = 'AVAILABLE'
            ORDER BY TRUCK_ID
        """)
        trucks = [row[0] for row in cursor.fetchall()]
        
        return trips, drivers, trucks
    except Exception as e:
        logger.error(f"Error in get_trips_bundle: {e}", exc_info=True)
        return [], [], []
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


def get_trip_by_id(trip_id: str) -> dict | None:
    """
    Retrieves a trip record by its unique ID (case-insensitive).
    
    Args:
        trip_id (str): The trip's ID.
        
    Returns:
        dict | None: The trip record or None if not found.
    """
    clean_id = trip_id.strip().upper() if trip_id else ""
    logger.info(f"Service: Fetching trip record for ID: {clean_id}")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return None
        cursor = conn.cursor()
        cursor.execute("""
            SELECT TRIP_ID, DRIVER_ID, TRUCK_ID, SOURCE, DESTINATION, DISTANCE_KM, CARGO_TYPE, START_DATE, END_DATE, TRIP_STATUS, DRIVER_TRIP_SALARY
            FROM TRIPS
            WHERE TRIP_ID = %s
        """, (clean_id,))
        row = cursor.fetchone()
        return _row_to_dict(row) if row else None
    except Exception as e:
        logger.error(f"Error fetching trip ID '{clean_id}': {e}", exc_info=True)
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


def add_trip(trip_data: dict) -> tuple[bool, str, str]:
    """
    Inserts a new trip record, automatically updating driver/truck status.
    
    Args:
        trip_data (dict): Trip information.
        
    Returns:
        tuple[bool, str, str]: (success, message, generated_id)
    """
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Unable to connect to Snowflake.", ""
            
        cursor = conn.cursor()
        
        # Parse fields
        driver_id = trip_data.get("driver_id", "").strip().upper()
        truck_id = trip_data.get("truck_id", "").strip().upper()
        
        # Check driver availability in database
        if driver_id:
            cursor.execute("SELECT DRIVER_STATUS FROM DRIVERS WHERE UPPER(TRIM(DRIVER_ID)) = %s", (driver_id,))
            d_row = cursor.fetchone()
            if not d_row:
                return False, f"❌ Selected driver '{driver_id}' does not exist.", ""
            d_status = str(d_row[0]).strip().upper()
            if d_status != "AVAILABLE":
                return False, f"❌ Selected driver is currently unavailable (Current status: {d_row[0]}). Please select another driver.", ""
                
        # Check truck availability in database
        if truck_id:
            cursor.execute("SELECT TRUCK_STATUS FROM TRUCKS WHERE UPPER(TRIM(TRUCK_ID)) = %s", (truck_id,))
            t_row = cursor.fetchone()
            if not t_row:
                return False, f"❌ Selected truck '{truck_id}' does not exist.", ""
            t_status = str(t_row[0]).strip().upper()
            if t_status != "AVAILABLE":
                return False, "Selected truck is currently unavailable. Please select another truck.", ""
                
        # 1. Generate ID
        trip_id = _generate_next_trip_id(cursor)
        
        distance_val = float(str(trip_data.get("distance", "0")).strip())
        start_date = trip_data.get("start_date", "").strip()
        end_date = trip_data.get("end_date", "").strip()
        
        salary_raw = trip_data.get("driver_trip_salary")
        try:
            salary_val = float(str(salary_raw).strip()) if salary_raw is not None and str(salary_raw).strip() != "" else None
        except ValueError:
            salary_val = None
            
        # 2. Insert record
        cursor.execute("""
            INSERT INTO TRIPS (TRIP_ID, DRIVER_ID, TRUCK_ID, SOURCE, DESTINATION, DISTANCE_KM, CARGO_TYPE, START_DATE, END_DATE, TRIP_STATUS, CREATED_AT, UPDATED_AT, DRIVER_TRIP_SALARY)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP(), %s)
        """, (
            trip_id,
            driver_id if driver_id else None,
            truck_id if truck_id else None,
            trip_data.get("source", "").strip(),
            trip_data.get("destination", "").strip(),
            distance_val,
            trip_data.get("cargo_type", "Other"),
            start_date if start_date else None,
            end_date if end_date else None,
            trip_data.get("trip_status", "Scheduled"),
            salary_val
        ))
        
        # 3. Synchronize driver and truck statuses
        _sync_driver_and_truck_status(cursor, [driver_id], [truck_id])
        
        conn.commit()
        logger.info(f"Trip {trip_id} added successfully and transaction committed.")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            create_notification(
                event_type="Trip Scheduled",
                title="Trip Scheduled",
                message=f"Trip {trip_id} ({trip_data.get('source')} to {trip_data.get('destination')}) has been scheduled.",
                module_name="Trips",
                record_id=trip_id,
                driver_id=driver_id,
                truck_id=truck_id,
                trip_id=trip_id
            )
        except Exception as ne:
            logger.error(f"Failed to create notification for trip addition: {ne}")
            
        return True, "✅ Trip added successfully.", trip_id
        
    except Exception as e:
        logger.error(f"Error adding trip: {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"❌ Failed to add trip: {str(e)}", ""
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


def update_trip(trip_id: str, trip_data: dict) -> tuple[bool, str]:
    """
    Updates an existing trip record and adjusts driver and truck statuses if reallocated.
    """
    clean_id = trip_id.strip().upper() if trip_id else ""
    logger.info(f"Service: Updating trip record for ID: {clean_id}")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Unable to connect to Snowflake."
            
        cursor = conn.cursor()
        
        # 1. Fetch current record to verify status and identify pre-existing driver & truck
        cursor.execute("SELECT TRIP_STATUS, DRIVER_ID, TRUCK_ID FROM TRIPS WHERE TRIP_ID = %s", (clean_id,))
        row = cursor.fetchone()
        if not row:
            cursor.close()
            conn.close()
            return False, "❌ Trip ID not found."
            
        current_status = row[0].strip().title() if row[0] else ""
        if current_status in ("In Progress", "Completed"):
            cursor.close()
            conn.close()
            logger.warning(f"Update rejected: Trip '{clean_id}' is {current_status} and cannot be edited.")
            return False, "This trip cannot be edited because it is already In Progress or Completed."
            
        old_driver = row[1].strip().upper() if row[1] else ""
        old_truck = row[2].strip().upper() if row[2] else ""
        
        new_status = str(trip_data.get("trip_status", "Scheduled")).strip()
        
        # Parse update fields
        new_driver = trip_data.get("driver_id", "").strip().upper()
        new_truck = trip_data.get("truck_id", "").strip().upper()
        
        # Check driver availability if changed
        if new_driver and new_driver != old_driver:
            cursor.execute("SELECT DRIVER_STATUS FROM DRIVERS WHERE UPPER(TRIM(DRIVER_ID)) = %s", (new_driver,))
            d_row = cursor.fetchone()
            if not d_row:
                cursor.close()
                conn.close()
                return False, f"Selected driver '{new_driver}' does not exist."
            d_status = str(d_row[0]).strip().upper()
            if d_status != "AVAILABLE":
                cursor.close()
                conn.close()
                return False, f"Selected driver is currently unavailable (Current status: {d_row[0]}). Please select another driver."
                
        # Check truck availability if changed
        if new_truck and new_truck != old_truck:
            cursor.execute("SELECT TRUCK_STATUS FROM TRUCKS WHERE UPPER(TRIM(TRUCK_ID)) = %s", (new_truck,))
            t_row = cursor.fetchone()
            if not t_row:
                cursor.close()
                conn.close()
                return False, f"Selected truck '{new_truck}' does not exist."
            t_status = str(t_row[0]).strip().upper()
            if t_status != "AVAILABLE":
                cursor.close()
                conn.close()
                return False, "Selected truck is currently unavailable. Please select another truck."
        distance_val = float(str(trip_data.get("distance", "0")).strip())
        start_date = trip_data.get("start_date", "").strip()
        end_date = trip_data.get("end_date", "").strip()
        
        salary_raw = trip_data.get("driver_trip_salary")
        try:
            salary_val = float(str(salary_raw).strip()) if salary_raw is not None and str(salary_raw).strip() != "" else None
        except ValueError:
            salary_val = None
            
        # 2. Perform update
        cursor.execute("""
            UPDATE TRIPS
            SET DRIVER_ID = %s,
                TRUCK_ID = %s,
                SOURCE = %s,
                DESTINATION = %s,
                DISTANCE_KM = %s,
                CARGO_TYPE = %s,
                START_DATE = %s,
                END_DATE = %s,
                TRIP_STATUS = %s,
                UPDATED_AT = CURRENT_TIMESTAMP(),
                DRIVER_TRIP_SALARY = %s
            WHERE TRIP_ID = %s
        """, (
            new_driver if new_driver else None,
            new_truck if new_truck else None,
            trip_data.get("source", "").strip(),
            trip_data.get("destination", "").strip(),
            distance_val,
            trip_data.get("cargo_type", "Other"),
            start_date if start_date else None,
            end_date if end_date else None,
            new_status,
            salary_val,
            clean_id
        ))
        
        # 3. Synchronize driver and truck statuses for affected rows
        _sync_driver_and_truck_status(cursor, [old_driver, new_driver], [old_truck, new_truck])
        
        conn.commit()
        logger.info(f"Trip {clean_id} updated successfully and transaction committed.")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            new_status = str(trip_data.get("trip_status") or "Scheduled").strip()
            
            create_notification(
                event_type="Trip Updated",
                title="Trip Updated",
                message=f"Trip {clean_id} details were updated.",
                module_name="Trips",
                record_id=clean_id,
                driver_id=new_driver,
                truck_id=new_truck,
                trip_id=clean_id
            )
            
            if current_status and current_status.upper() != new_status.upper():
                create_notification(
                    event_type="Trip Status Updated",
                    title="Trip Status Updated",
                    message=f"Trip {clean_id} status changed to {new_status}.",
                    module_name="Trips",
                    record_id=clean_id,
                    driver_id=new_driver,
                    truck_id=new_truck,
                    trip_id=clean_id
                )
        except Exception as ne:
            logger.error(f"Failed to create notification for trip update: {ne}")
            
        return True, "✅ Trip updated successfully."
        
    except Exception as e:
        logger.error(f"Error updating trip {clean_id}: {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"❌ Failed to update trip: {str(e)}"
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


def delete_trip(trip_id: str) -> tuple[bool, str]:
    """
    Deletes a trip record and resets driver/truck statuses.
    """
    clean_id = trip_id.strip().upper() if trip_id else ""
    logger.info(f"Service: Deleting trip record for ID: {clean_id}")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Unable to connect to Snowflake."
            
        cursor = conn.cursor()
        
        # 1. Fetch assigned driver and truck before deletion
        cursor.execute("SELECT DRIVER_ID, TRUCK_ID FROM TRIPS WHERE TRIP_ID = %s", (clean_id,))
        row = cursor.fetchone()
        if not row:
            cursor.close()
            conn.close()
            return False, "❌ Trip ID not found."
            
        assigned_driver = row[0].strip().upper() if row[0] else ""
        assigned_truck = row[1].strip().upper() if row[1] else ""
        
        # 2. Delete trip
        cursor.execute("DELETE FROM TRIPS WHERE TRIP_ID = %s", (clean_id,))
        
        # 3. Synchronize statuses (reverts them to Available if no other active trips)
        _sync_driver_and_truck_status(cursor, [assigned_driver], [assigned_truck])
        
        conn.commit()
        logger.info(f"Trip {clean_id} deleted successfully and transaction committed.")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            create_notification(
                event_type="Trip Removed",
                title="Trip Removed",
                message=f"Trip {clean_id} was removed.",
                module_name="Trips",
                record_id=clean_id,
                driver_id=assigned_driver,
                truck_id=assigned_truck,
                trip_id=clean_id
            )
        except Exception as ne:
            logger.error(f"Failed to create notification for trip deletion: {ne}")
            
        return True, "✅ Trip deleted successfully."
        
    except Exception as e:
        logger.error(f"Error deleting trip {clean_id}: {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"❌ Failed to delete trip: {str(e)}"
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


def search_trips(trip_id_query: str) -> list[dict]:
    """
    Searches exact Trip ID (case-insensitive).
    """
    query = trip_id_query.strip().upper() if trip_id_query else ""
    logger.info(f"Service: Searching trips matching ID: '{query}'")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return []
        cursor = conn.cursor()
        cursor.execute("""
            SELECT TRIP_ID, DRIVER_ID, TRUCK_ID, SOURCE, DESTINATION, DISTANCE_KM, CARGO_TYPE, START_DATE, END_DATE, TRIP_STATUS, DRIVER_TRIP_SALARY
            FROM TRIPS
            WHERE TRIP_ID = %s
        """, (query,))
        row = cursor.fetchone()
        return [_row_to_dict(row)] if row else []
    except Exception as e:
        logger.error(f"Error searching trips query '{query}': {e}", exc_info=True)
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


def get_available_drivers() -> list[str]:
    """
    Queries live list of available Driver IDs from Snowflake.
    """
    logger.info("Service: Querying available Driver IDs from Snowflake.")
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return []
        cursor = conn.cursor()
        cursor.execute("""
            SELECT DRIVER_ID
            FROM DRIVERS
            WHERE UPPER(DRIVER_STATUS) = 'AVAILABLE'
            ORDER BY DRIVER_ID
        """)
        rows = cursor.fetchall()
        return [row[0] for row in rows]
    except Exception as e:
        logger.error(f"Error fetching available drivers: {e}", exc_info=True)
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


def get_available_trucks() -> list[str]:
    """
    Queries live list of available Truck IDs from Snowflake.
    """
    logger.info("Service: Querying available Truck IDs from Snowflake.")
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return []
        cursor = conn.cursor()
        cursor.execute("""
            SELECT TRUCK_ID
            FROM TRUCKS
            WHERE UPPER(TRUCK_STATUS) = 'AVAILABLE'
            ORDER BY TRUCK_ID
        """)
        rows = cursor.fetchall()
        return [row[0] for row in rows]
    except Exception as e:
        logger.error(f"Error fetching available trucks: {e}", exc_info=True)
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

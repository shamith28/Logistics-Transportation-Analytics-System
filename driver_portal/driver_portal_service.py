"""
Driver Portal Service module for Logistics & Transportation Analytics System.
Acts as a decoupled service layer managing database operations (CRUD) for the Driver Portal.
Uses Snowflake connection and manages driver/truck status synchronization.
Features session-level query timeouts and query execution logging.
"""

import time
import logging
import traceback
from database.snowflake_connection import get_connection

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def _trip_row_to_dict(row) -> dict:
    """
    Helper function to convert a Snowflake TRIPS table row to a dictionary matching the UI model.
    """
    return {
        "trip_id": row[0],
        "truck_id": row[1] if row[1] is not None else "",
        "source": row[2] if row[2] is not None else "",
        "destination": row[3] if row[3] is not None else "",
        "distance": str(row[4]) if row[4] is not None else "0.0",
        "cargo_type": row[5] if row[5] is not None else "Other",
        "start_date": row[6].strftime("%Y-%m-%d") if row[6] is not None else "",
        "end_date": row[7].strftime("%Y-%m-%d") if row[7] is not None else "",
        "trip_status": row[8] if row[8] is not None else "Scheduled",
        "driver_trip_salary": float(row[9]) if len(row) > 9 and row[9] is not None else None
    }


def check_driver_exists(driver_id: str) -> bool:
    """
    Checks if the given driver ID exists in the DRIVERS table in Snowflake.
    """
    start_time = time.time()
    clean_id = driver_id.strip().upper() if driver_id else ""
    logger.info(f"Portal Service: Checking if driver exists: {clean_id}")
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM DRIVERS WHERE UPPER(TRIM(DRIVER_ID)) = UPPER(TRIM(%s))", (clean_id,))
        count = cursor.fetchone()[0]
        return count > 0
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error checking driver existence for {clean_id}: {e}", exc_info=True)
        return False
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
        elapsed = time.time() - start_time
        logger.info(f"check_driver_exists executed in {elapsed:.2f} seconds.")


def get_driver_kpis(driver_id: str) -> dict:
    """
    Loads Driver dashboard metric counts directly from Snowflake using a single consolidated query.
    Calculates KPI values based strictly on the specified driver_id:
    - assigned: Count of trips assigned to this DRIVER_ID
    - in_progress: Count of trips where TRIP_STATUS = 'In Progress'
    - completed: Count of trips where TRIP_STATUS = 'Completed'
    - rejected: Count of trips where TRIP_STATUS = 'Rejected'
    - today: Count of trips where the relevant date (START_DATE / END_DATE) is today
    """
    start_time = time.time()
    clean_id = driver_id.strip().upper() if driver_id else ""
    logger.info(f"Portal Service: Calculating KPIs for driver: '{clean_id}'")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            err_msg = "Snowflake connection failed (get_connection returned None). Check credentials and network."
            logger.error(err_msg)
            raise ConnectionError(err_msg)
            
        cursor = conn.cursor()
        
        # Single consolidated query for performance, avoiding multiple round-trips
        kpi_sql = """
            SELECT 
                COUNT(*) AS total_assigned,
                COUNT(CASE WHEN UPPER(TRIM(TRIP_STATUS)) = 'IN PROGRESS' THEN 1 END) AS in_progress,
                COUNT(CASE WHEN UPPER(TRIM(TRIP_STATUS)) = 'COMPLETED' THEN 1 END) AS completed,
                COUNT(CASE WHEN UPPER(TRIM(TRIP_STATUS)) = 'REJECTED' THEN 1 END) AS rejected,
                COUNT(CASE WHEN (
                    START_DATE = CURRENT_DATE() 
                    OR END_DATE = CURRENT_DATE() 
                    OR (START_DATE <= CURRENT_DATE() AND END_DATE >= CURRENT_DATE())
                ) THEN 1 END) AS today_trips
            FROM TRIPS
            WHERE UPPER(TRIM(DRIVER_ID)) = UPPER(TRIM(%s))
        """
        
        cursor.execute(kpi_sql, (clean_id,))
        row = cursor.fetchone()
        
        if not row:
            kpis = {"assigned": 0, "in_progress": 0, "completed": 0, "rejected": 0, "today": 0}
        else:
            kpis = {
                "assigned": int(row[0]) if row[0] is not None else 0,
                "in_progress": int(row[1]) if row[1] is not None else 0,
                "completed": int(row[2]) if row[2] is not None else 0,
                "rejected": int(row[3]) if row[3] is not None else 0,
                "today": int(row[4]) if row[4] is not None else 0
            }
            
        logger.info(f"Portal Service: Successfully calculated KPIs for '{clean_id}': {kpis}")
        return kpis
        
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Snowflake KPI Query Exception for driver '{clean_id}': {type(e).__name__} - {e}", exc_info=True)
        raise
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
        elapsed = time.time() - start_time
        logger.info(f"get_driver_kpis executed in {elapsed:.2f} seconds.")


def get_driver_dashboard_bundle(driver_id: str) -> tuple[dict, list[dict]]:
    """
    Fetches both KPI metrics and assigned trips for the specified driver in a single database connection.
    Returns: (kpis_dict, trips_list)
    """
    start_time = time.time()
    clean_id = driver_id.strip().upper() if driver_id else ""
    logger.info(f"Portal Service: Fetching dashboard bundle for driver: '{clean_id}'")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            raise ConnectionError("Unable to connect to Snowflake database (get_connection returned None).")
            
        cursor = conn.cursor()
        
        # 1. Fetch KPIs
        kpi_sql = """
            SELECT 
                COUNT(*) AS total_assigned,
                COUNT(CASE WHEN UPPER(TRIM(TRIP_STATUS)) = 'IN PROGRESS' THEN 1 END) AS in_progress,
                COUNT(CASE WHEN UPPER(TRIM(TRIP_STATUS)) = 'COMPLETED' THEN 1 END) AS completed,
                COUNT(CASE WHEN UPPER(TRIM(TRIP_STATUS)) = 'REJECTED' THEN 1 END) AS rejected,
                COUNT(CASE WHEN (
                    START_DATE = CURRENT_DATE() 
                    OR END_DATE = CURRENT_DATE() 
                    OR (START_DATE <= CURRENT_DATE() AND END_DATE >= CURRENT_DATE())
                ) THEN 1 END) AS today_trips
            FROM TRIPS
            WHERE UPPER(TRIM(DRIVER_ID)) = UPPER(TRIM(%s))
        """
        cursor.execute(kpi_sql, (clean_id,))
        row = cursor.fetchone()
        if not row:
            kpis = {"assigned": 0, "in_progress": 0, "completed": 0, "rejected": 0, "today": 0}
        else:
            kpis = {
                "assigned": int(row[0]) if row[0] is not None else 0,
                "in_progress": int(row[1]) if row[1] is not None else 0,
                "completed": int(row[2]) if row[2] is not None else 0,
                "rejected": int(row[3]) if row[3] is not None else 0,
                "today": int(row[4]) if row[4] is not None else 0
            }
            
        # 2. Fetch Trips
        cursor.execute("""
            SELECT TRIP_ID, TRUCK_ID, SOURCE, DESTINATION, DISTANCE_KM, CARGO_TYPE, START_DATE, END_DATE, TRIP_STATUS, DRIVER_TRIP_SALARY
            FROM TRIPS
            WHERE UPPER(TRIM(DRIVER_ID)) = UPPER(TRIM(%s))
            ORDER BY TRIP_ID
        """, (clean_id,))
        rows = cursor.fetchall()
        trips = [_trip_row_to_dict(r) for r in rows]
        
        return kpis, trips
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error fetching dashboard bundle for driver '{clean_id}': {e}", exc_info=True)
        raise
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
        elapsed = time.time() - start_time
        logger.info(f"get_driver_dashboard_bundle executed in {elapsed:.2f} seconds.")


def get_driver_profile(driver_id: str) -> dict | None:
    """
    Loads profile details for the logged-in driver from Snowflake. Excludes Driver Status.
    """
    t0 = time.time()
    clean_id = driver_id.strip().upper() if driver_id else ""
    logger.info(f"Portal Service: Loading profile details for: {clean_id}")
    
    conn = None
    cursor = None
    try:
        t_conn_start = time.time()
        print("[Driver Portal] Connecting to Snowflake...")
        logger.info("[Driver Portal] Connecting to Snowflake...")
        conn = get_connection()
        t_conn = time.time() - t_conn_start
        print(f"[Driver Portal] Connection established ({t_conn:.2f}s)")
        logger.info(f"[Driver Portal] Connection established ({t_conn:.2f}s)")
        
        if conn is None:
            raise ConnectionError("Failed to connect to Snowflake database (get_connection returned None).")
            
        cursor = conn.cursor()
        
        t_query_start = time.time()
        print("[Driver Portal] Executing profile query...")
        logger.info("[Driver Portal] Executing profile query...")
        cursor.execute("""
            SELECT DRIVER_ID, DRIVER_NAME, MOBILE_NUMBER, EMAIL, ADDRESS, DRIVING_LICENSE_NUMBER
            FROM DRIVERS
            WHERE UPPER(TRIM(DRIVER_ID)) = UPPER(TRIM(%s))
        """, (clean_id,))
        t_query = time.time() - t_query_start
        print(f"[Driver Portal] Query completed ({t_query:.2f}s)")
        logger.info(f"[Driver Portal] Query completed ({t_query:.2f}s)")
        
        t_fetch_start = time.time()
        row = cursor.fetchone()
        t_fetch = time.time() - t_fetch_start
        print(f"[Driver Portal] Fetch completed ({t_fetch:.2f}s)")
        logger.info(f"[Driver Portal] Fetch completed ({t_fetch:.2f}s)")
        
        if row:
            return {
                "driver_id": row[0],
                "driver_name": row[1] if row[1] is not None else "",
                "mobile_number": row[2] if row[2] is not None else "",
                "email": row[3] if row[3] is not None else "",
                "address": row[4] if row[4] is not None else "",
                "driving_license_number": row[5] if row[5] is not None else ""
            }
        return None
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error loading profile for driver {clean_id}: {e}", exc_info=True)
        raise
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
        elapsed = time.time() - t0
        print(f"[Driver Portal] Connection closed. Total elapsed: {elapsed:.2f}s")
        logger.info(f"[Driver Portal] Connection closed. Total elapsed: {elapsed:.2f}s")


def get_assigned_trips(driver_id: str) -> list[dict]:
    """
    Queries and returns all trips assigned to a specific driver.
    """
    start_time = time.time()
    clean_id = driver_id.strip().upper() if driver_id else ""
    logger.info(f"Portal Service: Querying assigned trips for: {clean_id}")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return []
        cursor = conn.cursor()
        cursor.execute("""
            SELECT TRIP_ID, TRUCK_ID, SOURCE, DESTINATION, DISTANCE_KM, CARGO_TYPE, START_DATE, END_DATE, TRIP_STATUS, DRIVER_TRIP_SALARY
            FROM TRIPS
            WHERE UPPER(TRIM(DRIVER_ID)) = UPPER(TRIM(%s))
            ORDER BY TRIP_ID
        """, (clean_id,))
        rows = cursor.fetchall()
        return [_trip_row_to_dict(row) for row in rows]
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error fetching assigned trips for {clean_id}: {e}", exc_info=True)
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
        elapsed = time.time() - start_time
        logger.info(f"get_assigned_trips executed in {elapsed:.2f} seconds.")


def get_trip_by_id(trip_id: str) -> dict | None:
    """
    Fetches the full details of a specific trip record, including rejection reasons.
    """
    start_time = time.time()
    clean_id = trip_id.strip().upper() if trip_id else ""
    logger.info(f"Portal Service: Fetching complete trip details for: {clean_id}")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return None
        cursor = conn.cursor()
        cursor.execute("""
            SELECT TRIP_ID, DRIVER_ID, TRUCK_ID, SOURCE, DESTINATION, DISTANCE_KM, CARGO_TYPE, START_DATE, END_DATE, TRIP_STATUS,
                   REJECTION_REASON, REJECTED_BY, REJECTED_AT, DRIVER_TRIP_SALARY
            FROM TRIPS
            WHERE UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))
        """, (clean_id,))
        row = cursor.fetchone()
        if row:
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
                "rejection_reason": row[10] if row[10] is not None else "",
                "rejected_by": row[11] if row[11] is not None else "",
                "rejected_at": row[12].strftime("%Y-%m-%d %H:%M:%S") if row[12] is not None else "",
                "driver_trip_salary": float(row[13]) if len(row) > 13 and row[13] is not None else None
            }
        return None
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error loading full trip '{clean_id}': {e}", exc_info=True)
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
        elapsed = time.time() - start_time
        logger.info(f"get_trip_by_id executed in {elapsed:.2f} seconds.")
def search_driver_trips(driver_id: str, trip_id_query: str) -> list[dict]:
    """
    Searches assigned trips matching a query ID (case-insensitive) for a specific driver.
    """
    start_time = time.time()
    clean_driver = driver_id.strip().upper() if driver_id else ""
    clean_query = trip_id_query.strip().upper() if trip_id_query else ""
    logger.info(f"Portal Service: Searching trips matching '{clean_query}' for driver '{clean_driver}'")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return []
        cursor = conn.cursor()
        cursor.execute("""
            SELECT TRIP_ID, TRUCK_ID, SOURCE, DESTINATION, DISTANCE_KM, CARGO_TYPE, START_DATE, END_DATE, TRIP_STATUS, DRIVER_TRIP_SALARY
            FROM TRIPS
            WHERE UPPER(TRIM(DRIVER_ID)) = UPPER(TRIM(%s)) AND UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))
        """, (clean_driver, clean_query))
        row = cursor.fetchone()
        return [_trip_row_to_dict(row)] if row else []
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error searching trips query '{clean_query}' for driver '{clean_driver}': {e}", exc_info=True)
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
        elapsed = time.time() - start_time
        logger.info(f"search_driver_trips executed in {elapsed:.2f} seconds.")


def start_trip(trip_id: str, driver_id: str) -> tuple[bool, str]:
    """
    Transitions trip status to 'In Progress', setting Driver and Truck to 'On Trip'.
    """
    start_time = time.time()
    clean_trip = trip_id.strip().upper() if trip_id else ""
    clean_driver = driver_id.strip().upper() if driver_id else ""
    logger.info(f"Portal Service: Starting trip '{clean_trip}' by driver '{clean_driver}'")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Database connection failed."
        cursor = conn.cursor()
        
        # 1. Verify trip exists and is Scheduled
        cursor.execute("SELECT TRIP_STATUS, TRUCK_ID FROM TRIPS WHERE UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))", (clean_trip,))
        row = cursor.fetchone()
        if not row:
            return False, "❌ Trip ID not found."
        
        status, truck_id = row[0], row[1]
        if status != "Scheduled":
            return False, f"⚠️ Cannot start a trip that is currently '{status}'."
            
        # 2. Update statuses
        cursor.execute("""
            UPDATE TRIPS
            SET TRIP_STATUS = 'In Progress',
                UPDATED_AT = CURRENT_TIMESTAMP()
            WHERE UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))
        """, (clean_trip,))
        
        cursor.execute("""
            UPDATE DRIVERS
            SET DRIVER_STATUS = 'On Trip',
                UPDATED_AT = CURRENT_TIMESTAMP()
            WHERE UPPER(TRIM(DRIVER_ID)) = UPPER(TRIM(%s))
        """, (clean_driver,))
        
        if truck_id:
            cursor.execute("""
                UPDATE TRUCKS
                SET TRUCK_STATUS = 'On Trip',
                    UPDATED_AT = CURRENT_TIMESTAMP()
                WHERE UPPER(TRIM(TRUCK_ID)) = UPPER(TRIM(%s))
            """, (truck_id.strip().upper(),))
            
        conn.commit()
        logger.info(f"Trip '{clean_trip}' successfully started. Statuses synchronized.")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            create_notification(
                event_type="Trip Started",
                title="Trip Started",
                message=f"Driver {clean_driver} started Trip {clean_trip}.",
                module_name="Trips",
                record_id=clean_trip,
                driver_id=clean_driver,
                truck_id=truck_id,
                trip_id=clean_trip
            )
        except Exception as ne:
            logger.error(f"Failed to create notification for trip start: {ne}")
            
        return True, "✅ Trip started successfully. Safe travels!"
        
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error starting trip '{clean_trip}': {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"❌ Failed to start trip: {str(e)}"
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
        elapsed = time.time() - start_time
        logger.info(f"start_trip executed in {elapsed:.2f} seconds.")


def complete_trip(trip_id: str, driver_id: str) -> tuple[bool, str]:
    """
    Transitions trip status to 'Completed', setting Driver and Truck to 'Available'.
    """
    start_time = time.time()
    clean_trip = trip_id.strip().upper() if trip_id else ""
    clean_driver = driver_id.strip().upper() if driver_id else ""
    logger.info(f"Portal Service: Completing trip '{clean_trip}' by driver '{clean_driver}'")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Database connection failed."
        cursor = conn.cursor()
        
        # 1. Verify trip exists and is In Progress
        cursor.execute("SELECT TRIP_STATUS, TRUCK_ID FROM TRIPS WHERE UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))", (clean_trip,))
        row = cursor.fetchone()
        if not row:
            return False, "❌ Trip ID not found."
        
        status, truck_id = row[0], row[1]
        if status != "In Progress":
            return False, f"⚠️ Cannot complete a trip that is currently '{status}'."
            
        # 2. Update statuses
        cursor.execute("""
            UPDATE TRIPS
            SET TRIP_STATUS = 'Completed',
                UPDATED_AT = CURRENT_TIMESTAMP()
            WHERE UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))
        """, (clean_trip,))
        
        cursor.execute("""
            UPDATE DRIVERS
            SET DRIVER_STATUS = 'Available',
                UPDATED_AT = CURRENT_TIMESTAMP()
            WHERE UPPER(TRIM(DRIVER_ID)) = UPPER(TRIM(%s))
        """, (clean_driver,))
        
        if truck_id:
            cursor.execute("""
                UPDATE TRUCKS
                SET TRUCK_STATUS = 'Available',
                    UPDATED_AT = CURRENT_TIMESTAMP()
                WHERE UPPER(TRIM(TRUCK_ID)) = UPPER(TRIM(%s))
            """, (truck_id.strip().upper(),))
            
        conn.commit()
        logger.info(f"Trip '{clean_trip}' successfully completed. Statuses synchronized.")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            create_notification(
                event_type="Trip Completed",
                title="Trip Completed",
                message=f"Driver {clean_driver} completed Trip {clean_trip}.",
                module_name="Trips",
                record_id=clean_trip,
                driver_id=clean_driver,
                truck_id=truck_id,
                trip_id=clean_trip
            )
        except Exception as ne:
            logger.error(f"Failed to create notification for trip completion: {ne}")
            
        return True, "✅ Trip completed successfully! Driver and Vehicle are now Available."
        
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error completing trip '{clean_trip}': {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"❌ Failed to complete trip: {str(e)}"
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
        elapsed = time.time() - start_time
        logger.info(f"complete_trip executed in {elapsed:.2f} seconds.")


def reject_trip(trip_id: str, driver_id: str, reason: str) -> tuple[bool, str]:
    """
    Transitions trip status to 'Rejected', storing rejection reasons.
    Driver and Truck statuses remain 'Available'.
    """
    start_time = time.time()
    clean_trip = trip_id.strip().upper() if trip_id else ""
    clean_driver = driver_id.strip().upper() if driver_id else ""
    clean_reason = reason.strip() if reason else ""
    logger.info(f"Portal Service: Rejecting trip '{clean_trip}' by driver '{clean_driver}' due to: {clean_reason}")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Database connection failed."
        cursor = conn.cursor()
        
        # 1. Verify trip exists and is Scheduled
        cursor.execute("SELECT TRIP_STATUS, TRUCK_ID FROM TRIPS WHERE UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))", (clean_trip,))
        row = cursor.fetchone()
        if not row:
            return False, "❌ Trip ID not found."
        
        status, truck_id = row[0], row[1]
        if status != "Scheduled":
            return False, f"⚠️ Cannot reject a trip that is currently '{status}'."
            
        # 2. Update status and rejection columns in transaction
        cursor.execute("""
            UPDATE TRIPS
            SET TRIP_STATUS = 'Rejected',
                REJECTION_REASON = %s,
                REJECTED_BY = %s,
                REJECTED_AT = CURRENT_TIMESTAMP(),
                UPDATED_AT = CURRENT_TIMESTAMP()
            WHERE UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))
        """, (clean_reason, clean_driver, clean_trip))
        
        # Revert statuses to 'Available' (since the scheduled trip was rejected and never started)
        cursor.execute("""
            UPDATE DRIVERS
            SET DRIVER_STATUS = 'Available',
                UPDATED_AT = CURRENT_TIMESTAMP()
            WHERE UPPER(TRIM(DRIVER_ID)) = UPPER(TRIM(%s))
        """, (clean_driver,))
        
        if truck_id:
            cursor.execute("""
                UPDATE TRUCKS
                SET TRUCK_STATUS = 'Available',
                    UPDATED_AT = CURRENT_TIMESTAMP()
                WHERE UPPER(TRIM(TRUCK_ID)) = UPPER(TRIM(%s))
            """, (truck_id.strip().upper(),))
            
        conn.commit()
        logger.info(f"Trip '{clean_trip}' successfully rejected. Rejection reason filed.")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            create_notification(
                event_type="Trip Rejected",
                title="Trip Rejected",
                message=f"Driver {clean_driver} rejected Trip {clean_trip}. Reason: {clean_reason}",
                module_name="Trips",
                record_id=clean_trip,
                driver_id=clean_driver,
                truck_id=truck_id,
                trip_id=clean_trip
            )
        except Exception as ne:
            logger.error(f"Failed to create notification for trip rejection: {ne}")
            
        return True, "✅ Trip rejected successfully."
        
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error rejecting trip '{clean_trip}': {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"❌ Failed to reject trip: {str(e)}"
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
        elapsed = time.time() - start_time
        logger.info(f"reject_trip executed in {elapsed:.2f} seconds.")


def get_all_drivers_list() -> list[str]:
    """
    Helper function for standalone testing mode. Queries all driver IDs in Snowflake.
    """
    start_time = time.time()
    logger.info("Portal Service: Fetching full drivers list for standalone dropdown.")
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return []
        cursor = conn.cursor()
        cursor.execute("SELECT DRIVER_ID FROM DRIVERS ORDER BY DRIVER_ID")
        rows = cursor.fetchall()
        return [row[0] for row in rows]
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error fetching drivers list: {e}", exc_info=True)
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
        elapsed = time.time() - start_time
        logger.info(f"get_all_drivers_list executed in {elapsed:.2f} seconds.")


def _init_expenses_table(cursor):
    """
    Ensures the TRIP_EXPENSES table exists in Snowflake.
    """
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS TRIP_EXPENSES (
                EXPENSE_ID VARCHAR(50) PRIMARY KEY,
                TRIP_ID VARCHAR(50) NOT NULL,
                DRIVER_ID VARCHAR(50) NOT NULL,
                TRUCK_ID VARCHAR(50) NOT NULL,
                FUEL_EXPENSE NUMBER(12, 2) DEFAULT 0.00,
                FUEL_BILL_PATH VARCHAR(1000),
                OTHER_EXPENSE NUMBER(12, 2) DEFAULT 0.00,
                OTHER_EXPENSE_DESC VARCHAR(1000),
                TOTAL_EXPENSE NUMBER(12, 2) DEFAULT 0.00,
                CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
            )
        """)
        logger.info("Portal Service: TRIP_EXPENSES table checked/initialized.")
    except Exception as e:
        logger.warning(f"Error checking/initializing TRIP_EXPENSES table: {e}")


def _generate_next_expense_id(cursor) -> str:
    """
    Auto-generates sequential Expense ID in format EXPxxx by querying TRIP_EXPENSES table.
    """
    cursor.execute("SELECT EXPENSE_ID FROM TRIP_EXPENSES")
    rows = cursor.fetchall()
    
    ids = []
    for row in rows:
        key = row[0]
        if key:
            key_clean = key.strip().upper()
            if key_clean.startswith("EXP") and len(key_clean) > 3:
                try:
                    num = int(key_clean[3:])
                    ids.append(num)
                except ValueError:
                    pass
                
    if not ids:
        return "EXP001"
        
    next_num = max(ids) + 1
    return f"EXP{next_num:03d}"


def get_trip_for_expenses(trip_id: str, logged_in_driver_id: str) -> tuple[bool, str, dict | None]:
    """
    Queries Snowflake TRIPS table using the selected TRIP_ID, retrieves TRIP_ID, DRIVER_ID, TRUCK_ID,
    verifies that DRIVER_ID matches currently logged-in driver, and verifies trip status is 'In Progress'.
    
    Args:
        trip_id (str): Selected Trip ID.
        logged_in_driver_id (str): Driver ID of currently authenticated driver session.
        
    Returns:
        tuple[bool, str, dict | None]: (is_valid, message, trip_details_dict)
    """
    start_time = time.time()
    clean_trip = trip_id.strip().upper() if trip_id else ""
    clean_driver = logged_in_driver_id.strip().upper() if logged_in_driver_id else ""
    
    logger.info(f"Portal Service: Verifying trip '{clean_trip}' for expenses by driver '{clean_driver}'")
    
    if not clean_trip:
        return False, "⚠️ No Trip ID provided.", None
        
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "❌ Unable to connect to Snowflake database.", None
            
        cursor = conn.cursor()
        
        # Query Snowflake TRIPS table
        cursor.execute("""
            SELECT TRIP_ID, DRIVER_ID, TRUCK_ID, TRIP_STATUS
            FROM TRIPS
            WHERE UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))
        """, (clean_trip,))
        
        row = cursor.fetchone()
        if not row:
            return False, f"❌ Trip '{clean_trip}' was not found in Snowflake.", None
            
        retrieved_trip_id = row[0]
        retrieved_driver_id = (row[1] or "").strip().upper()
        retrieved_truck_id = (row[2] or "").strip().upper()
        retrieved_status = (row[3] or "").strip()
        
        # Verify DRIVER_ID matches currently logged-in driver
        if retrieved_driver_id != clean_driver:
            logger.warning(f"Driver mismatch: Trip belongs to '{retrieved_driver_id}', session is '{clean_driver}'")
            return False, f"⚠️ Unauthorized: Trip '{clean_trip}' is assigned to Driver '{retrieved_driver_id}', not '{clean_driver}'.", None
            
        # Verify Trip Status is 'In Progress'
        if retrieved_status != "In Progress":
            logger.warning(f"Status mismatch: Trip '{clean_trip}' is in state '{retrieved_status}', expected 'In Progress'")
            return False, f"⚠️ Trip expenses can only be submitted for 'In Progress' trips. Current status is '{retrieved_status}'.", None
            
        trip_data = {
            "trip_id": retrieved_trip_id,
            "driver_id": retrieved_driver_id,
            "truck_id": retrieved_truck_id,
            "trip_status": retrieved_status
        }
        
        return True, "Verification successful.", trip_data
        
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error verifying trip '{clean_trip}' for expenses: {e}", exc_info=True)
        return False, f"❌ Database error: {str(e)}", None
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
        elapsed = time.time() - start_time
        logger.info(f"get_trip_for_expenses executed in {elapsed:.2f} seconds.")


def save_trip_expenses(
    trip_id: str,
    driver_id: str,
    truck_id: str,
    fuel_expense: float,
    fuel_bill_path: str,
    other_expense: float,
    other_expense_desc: str,
    total_expense: float
) -> tuple[bool, str]:
    """
    Saves a verified trip expense record directly to Snowflake.
    
    Args:
        trip_id (str): Verified Trip ID.
        driver_id (str): Verified Driver ID.
        truck_id (str): Verified Truck ID.
        fuel_expense (float): Fuel expense amount.
        fuel_bill_path (str): Fuel receipt/bill file path.
        other_expense (float): Other expense amount.
        other_expense_desc (str): Description for other expenses.
        total_expense (float): Total calculated expense.
        
    Returns:
        tuple[bool, str]: (is_success, status_message)
    """
    start_time = time.time()
    clean_trip = trip_id.strip().upper() if trip_id else ""
    clean_driver = driver_id.strip().upper() if driver_id else ""
    clean_truck = truck_id.strip().upper() if truck_id else ""
    clean_bill_path = fuel_bill_path.strip() if fuel_bill_path else ""
    clean_desc = other_expense_desc.strip() if other_expense_desc else ""
    
    logger.info(f"Portal Service: Saving expenses for Trip '{clean_trip}', Driver '{clean_driver}', Truck '{clean_truck}'")
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "❌ Unable to connect to Snowflake database."
            
        cursor = conn.cursor()
        
        # Ensure table exists
        _init_expenses_table(cursor)
        
        # Validate that trip is still 'In Progress' and matches driver
        cursor.execute("""
            SELECT TRIP_STATUS, DRIVER_ID, TRUCK_ID 
            FROM TRIPS 
            WHERE UPPER(TRIM(TRIP_ID)) = UPPER(TRIM(%s))
        """, (clean_trip,))
        trip_row = cursor.fetchone()
        
        if not trip_row:
            return False, f"❌ Trip '{clean_trip}' does not exist in Snowflake."
            
        curr_status, curr_driver, curr_truck = trip_row[0], (trip_row[1] or "").strip().upper(), (trip_row[2] or "").strip().upper()
        
        if curr_driver != clean_driver:
            return False, f"⚠️ Driver mismatch: Trip belongs to '{curr_driver}'."
            
        if curr_status != "In Progress":
            return False, f"⚠️ Cannot submit expenses for trip with status '{curr_status}'. Status must be 'In Progress'."
            
        # Process fuel bill path & archive to assets/fuel_bills if local file was provided
        stored_bill_path = ""
        if clean_bill_path:
            try:
                import os
                import shutil
                if os.path.exists(clean_bill_path) and os.path.isfile(clean_bill_path):
                    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                    target_dir = os.path.join(project_root, "assets", "fuel_bills")
                    os.makedirs(target_dir, exist_ok=True)
                    
                    ext = os.path.splitext(clean_bill_path)[1].lower() or ".pdf"
                    timestamp = time.strftime("%Y%m%d_%H%M%S")
                    dest_filename = f"{clean_trip}_{clean_driver}_{timestamp}{ext}"
                    dest_path = os.path.join(target_dir, dest_filename)
                    
                    if os.path.abspath(clean_bill_path) != os.path.abspath(dest_path):
                        shutil.copy2(clean_bill_path, dest_path)
                        
                    stored_bill_path = f"assets/fuel_bills/{dest_filename}"
                else:
                    stored_bill_path = clean_bill_path
            except Exception as fe:
                logger.error(f"Error archiving fuel bill: {fe}")
                stored_bill_path = clean_bill_path

        expense_id = _generate_next_expense_id(cursor)
        
        cursor.execute("""
            INSERT INTO TRIP_EXPENSES (
                EXPENSE_ID, TRIP_ID, DRIVER_ID, TRUCK_ID,
                FUEL_EXPENSE, FUEL_BILL_PATH, OTHER_EXPENSE,
                OTHER_EXPENSE_DESC, TOTAL_EXPENSE, CREATED_AT
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP())
        """, (
            expense_id,
            clean_trip,
            clean_driver,
            curr_truck or clean_truck,
            fuel_expense,
            stored_bill_path,
            other_expense,
            clean_desc,
            total_expense
        ))
        
        conn.commit()
        logger.info(f"Expense record '{expense_id}' saved successfully for trip '{clean_trip}'.")
        
        # Central Notification Hook
        try:
            from authentication.notification_service import create_notification
            create_notification(
                event_type="Trip Expense Submitted",
                title="Trip Expense Submitted",
                message=f"Driver {clean_driver} submitted expense claim {expense_id} (Total: ₹{total_expense:,.2f}) for Trip {clean_trip}.",
                module_name="Expenses",
                record_id=expense_id,
                driver_id=clean_driver,
                truck_id=curr_truck or clean_truck,
                trip_id=clean_trip
            )
        except Exception as ne:
            logger.error(f"Failed to create notification for expense submission: {ne}")
            
        return True, f"✅ Expense record '{expense_id}' successfully saved to Snowflake!"
        
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error saving trip expenses: {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        return False, f"❌ Failed to save expenses to Snowflake: {str(e)}"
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
        elapsed = time.time() - start_time
        logger.info(f"save_trip_expenses executed in {elapsed:.2f} seconds.")


def has_expense(trip_id: str) -> bool:
    """
    Checks if an expense record already exists for the given trip ID in TRIP_EXPENSES.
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




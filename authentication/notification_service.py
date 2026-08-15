"""
Central Notification Service for Admin Portal in Logistics & Transportation Analytics System.
Manages database initialization, notification generation, and read status updates.
"""

import time
import logging
import traceback
import uuid
from database.snowflake_connection import get_connection

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def initialize_notifications_db():
    """
    Ensures that the ADMIN_NOTIFICATIONS table exists in Snowflake.
    """
    logger.info("Initializing ADMIN_NOTIFICATIONS database table...")
    conn = get_connection()
    if conn is None:
        logger.error("DB Connection failed during notifications initialization.")
        return
        
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ADMIN_NOTIFICATIONS (
                NOTIFICATION_ID VARCHAR(50) PRIMARY KEY,
                EVENT_TYPE VARCHAR(50) NOT NULL,
                TITLE VARCHAR(100) NOT NULL,
                MESSAGE VARCHAR(1000) NOT NULL,
                MODULE_NAME VARCHAR(50) NOT NULL,
                RECORD_ID VARCHAR(50),
                RELATED_DRIVER_ID VARCHAR(10),
                RELATED_TRUCK_ID VARCHAR(10),
                RELATED_TRIP_ID VARCHAR(10),
                IS_READ BOOLEAN DEFAULT FALSE,
                CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
            )
        """)
        conn.commit()
        logger.info("ADMIN_NOTIFICATIONS table verified successfully.")
    except Exception as e:
        logger.error(f"Error creating ADMIN_NOTIFICATIONS table: {e}")
    finally:
        if cursor:
            cursor.close()
        conn.close()


def _generate_next_notification_id(cursor) -> str:
    """
    Generates the next sequential alert ID in the format NOTxxx.
    """
    try:
        cursor.execute("SELECT NOTIFICATION_ID FROM ADMIN_NOTIFICATIONS")
        rows = cursor.fetchall()
        ids = []
        for r in rows:
            val = r[0]
            if val and val.startswith("NOT"):
                try:
                    ids.append(int(val[3:]))
                except ValueError:
                    pass
        if not ids:
            return "NOT001"
        return f"NOT{max(ids) + 1:03d}"
    except Exception:
        # Fallback to UUID if sequence check fails
        return f"NOT{uuid.uuid4().hex[:8].upper()}"


def create_notification(
    event_type: str,
    title: str,
    message: str,
    module_name: str,
    record_id: str = None,
    driver_id: str = None,
    truck_id: str = None,
    trip_id: str = None
) -> bool:
    """
    Generates and saves a central system notification in Snowflake.
    Safe-fails on connection error to prevent breaking parent business operations.
    """
    logger.info(f"Logging Notification Event: {event_type} - {title}")
    
    conn = get_connection()
    if conn is None:
        logger.error("DB Connection failed. Could not log notification.")
        return False
        
    cursor = None
    try:
        cursor = conn.cursor()
        notif_id = _generate_next_notification_id(cursor)
        
        cursor.execute("""
            INSERT INTO ADMIN_NOTIFICATIONS (
                NOTIFICATION_ID, EVENT_TYPE, TITLE, MESSAGE, MODULE_NAME,
                RECORD_ID, RELATED_DRIVER_ID, RELATED_TRUCK_ID, RELATED_TRIP_ID,
                IS_READ, CREATED_AT
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE, CURRENT_TIMESTAMP())
        """, (
            notif_id,
            event_type,
            title,
            message,
            module_name,
            record_id,
            driver_id,
            truck_id,
            trip_id
        ))
        conn.commit()
        logger.info(f"Notification {notif_id} successfully created.")
        return True
    except Exception as e:
        logger.error(f"Failed to create notification: {e}")
        return False
    finally:
        if cursor:
            cursor.close()
        conn.close()


def get_unread_count() -> int:
    """
    Retrieves the total count of unread alerts dynamically.
    """
    conn = get_connection()
    if conn is None:
        return 0
        
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM ADMIN_NOTIFICATIONS WHERE IS_READ = FALSE")
        row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception as e:
        logger.error(f"Error fetching unread notification count: {e}")
        return 0
    finally:
        if cursor:
            cursor.close()
        conn.close()


def get_notifications(limit: int = 100, module_filter: str = None, read_filter: str = None) -> list[dict]:
    """
    Fetches notification history sorted with newest first.
    Filters:
      - module_filter: 'All', 'Drivers', 'Trucks', 'Trips', 'Expenses', 'Revenue', 'System'
      - read_filter: 'All', 'Read', 'Unread'
    """
    conn = get_connection()
    if conn is None:
        return []
        
    cursor = None
    try:
        cursor = conn.cursor()
        sql = """
            SELECT NOTIFICATION_ID, EVENT_TYPE, TITLE, MESSAGE, MODULE_NAME,
                   RECORD_ID, RELATED_DRIVER_ID, RELATED_TRUCK_ID, RELATED_TRIP_ID,
                   IS_READ, CREATED_AT
            FROM ADMIN_NOTIFICATIONS
        """
        where_clauses = []
        params = []
        
        # Apply Module Filter
        if module_filter and module_filter != "All":
            where_clauses.append("UPPER(TRIM(MODULE_NAME)) = UPPER(TRIM(%s))")
            params.append(module_filter)
            
        # Apply Read/Unread Filter
        if read_filter == "Read":
            where_clauses.append("IS_READ = TRUE")
        elif read_filter == "Unread":
            where_clauses.append("IS_READ = FALSE")
            
        if where_clauses:
            sql += " WHERE " + " AND ".join(where_clauses)
            
        sql += " ORDER BY CREATED_AT DESC, NOTIFICATION_ID DESC LIMIT %s"
        params.append(limit)
        
        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()
        
        results = []
        for r in rows:
            created_at_str = ""
            if r[10]:
                try:
                    created_at_str = r[10].strftime("%d %b %Y • %I:%M %p")
                except Exception:
                    created_at_str = str(r[10])
            results.append({
                "notification_id": r[0],
                "event_type": r[1],
                "title": r[2],
                "message": r[3],
                "module_name": r[4],
                "record_id": r[5] or "",
                "driver_id": r[6] or "",
                "truck_id": r[7] or "",
                "trip_id": r[8] or "",
                "is_read": bool(r[9]),
                "created_at": created_at_str
            })
        return results
    except Exception as e:
        logger.error(f"Error fetching notifications: {e}")
        return []
    finally:
        if cursor:
            cursor.close()
        conn.close()


def mark_as_read(notification_id: str) -> bool:
    """
    Marks a single notification as read.
    """
    conn = get_connection()
    if conn is None:
        return False
        
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE ADMIN_NOTIFICATIONS 
            SET IS_READ = TRUE 
            WHERE NOTIFICATION_ID = %s
        """, (notification_id,))
        conn.commit()
        return True
    except Exception as e:
        logger.error(f"Error marking notification {notification_id} as read: {e}")
        return False
    finally:
        if cursor:
            cursor.close()
        conn.close()


def mark_all_as_read() -> bool:
    """
    Marks all unread notifications as read.
    """
    conn = get_connection()
    if conn is None:
        return False
        
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE ADMIN_NOTIFICATIONS SET IS_READ = TRUE WHERE IS_READ = FALSE")
        conn.commit()
        return True
    except Exception as e:
        logger.error(f"Error marking all notifications as read: {e}")
        return False
    finally:
        if cursor:
            cursor.close()
        conn.close()

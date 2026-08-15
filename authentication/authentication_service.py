"""
Authentication Service for Logistics and Transportation Analytics System
"""

import logging
from database.snowflake_connection import get_connection

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

# Current logged-in session
_current_session = None


def authenticate_user(user_id: str, password: str, expected_role: str):
    """
    Authenticate user using Snowflake USERS table.
    """
    global _current_session

    # Normalize user ID to uppercase and strip spaces
    normalized_uid = user_id.upper().strip() if user_id else ""

    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Unable to connect to Snowflake."

        cursor = conn.cursor()

        cursor.execute("""
            SELECT PASSWORD, ROLE
            FROM USERS
            WHERE USER_ID = %s
        """, (normalized_uid,))

        row = cursor.fetchone()

        if row is None:
            logger.warning(f"Authentication failed: User ID '{normalized_uid}' not found.")
            return False, "Invalid User ID or Password."

        db_password = row[0]
        db_role = row[1]

        # Check password
        if db_password != password:
            logger.warning(f"Authentication failed: Incorrect password for User ID '{normalized_uid}'.")
            return False, "Invalid User ID or Password."

        # Convert database role
        if db_role.upper() == "ADMIN":
            db_role = "Administrator"
        elif db_role.upper() == "DRIVER":
            db_role = "Driver"

        # Verify selected login type
        if db_role != expected_role:
            logger.warning(f"Authentication failed: Role mismatch for '{normalized_uid}'. DB: {db_role}, Expected: {expected_role}.")
            return False, "Incorrect Login Type Selected."

        # Store current session
        _current_session = {
            "user_id": normalized_uid,
            "role": expected_role
        }

        logger.info(f"User '{normalized_uid}' logged in successfully.")
        return True, "Login Successful."

    except Exception as e:
        logger.error(f"Authentication Error for '{normalized_uid}': {e}", exc_info=True)
        return False, str(e)
    finally:
        if cursor:
            try:
                cursor.close()
            except Exception as ce:
                logger.error(f"Error closing cursor in authentication: {ce}")
        if conn:
            try:
                conn.close()
            except Exception as ce:
                logger.error(f"Error closing connection in authentication: {ce}")



def reset_password(user_id: str, new_password: str):
    """
    Reset user password in Snowflake USERS table.
    """
    # Normalize user ID to uppercase and strip spaces
    normalized_uid = user_id.upper().strip() if user_id else ""
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        if conn is None:
            return False, "Unable to connect to Snowflake."

        cursor = conn.cursor()

        # Check if user exists
        cursor.execute("""
            SELECT USER_ID
            FROM USERS
            WHERE USER_ID = %s
        """, (normalized_uid,))

        if cursor.fetchone() is None:
            logger.warning(f"Password reset failed: User ID '{normalized_uid}' not found in USERS table.")
            return False, "User ID not found."

        # Update password
        cursor.execute("""
            UPDATE USERS
            SET PASSWORD = %s
            WHERE USER_ID = %s
        """, (new_password, normalized_uid))

        rowcount = cursor.rowcount
        logger.info(f"UPDATE USERS SET PASSWORD for '{normalized_uid}' affected {rowcount} rows.")

        if rowcount == 0:
            conn.rollback()
            logger.warning(f"Password reset failed: UPDATE affected 0 rows for User ID '{normalized_uid}'. Rolled back.")
            return False, "User ID not found."

        conn.commit()
        logger.info(f"Password updated successfully for User ID '{normalized_uid}'. Committed transaction.")
        return True, "Password Reset Successfully."

    except Exception as e:
        logger.error(f"Password Reset Error for user ID '{normalized_uid}': {e}", exc_info=True)
        if conn:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed during error handling: {rollback_err}")
        return False, str(e)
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


def clear_session():
    """
    Logout current user.
    """

    global _current_session
    _current_session = None


def get_current_session():
    """
    Return current logged-in session.
    """

    return _current_session
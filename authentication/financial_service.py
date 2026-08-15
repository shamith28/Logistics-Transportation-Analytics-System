"""
Financial Service module for Logistics & Transportation Analytics System.
Manages database initialization, DDL, and queries for TRIP_REVENUE.
Calculates dynamic Revenue, Expense, Profit, and Profit Margin metrics.
"""

import time
import logging
import traceback
import uuid
from database.snowflake_connection import get_connection

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def initialize_financial_db():
    """
    Ensures that the TRIP_REVENUE table exists in Snowflake.
    """
    logger.info("Initializing TRIP_REVENUE database table...")
    conn = get_connection()
    if conn is None:
        logger.error("DB Connection failed during financial initialization.")
        return
        
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS TRIP_REVENUE (
                REVENUE_ID VARCHAR(50) PRIMARY KEY,
                TRIP_ID VARCHAR(10) UNIQUE,
                REVENUE_AMOUNT NUMBER(12,2) NOT NULL,
                REVENUE_DATE DATE NOT NULL,
                DESCRIPTION VARCHAR(1000),
                CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
            )
        """)
        conn.commit()
        logger.info("TRIP_REVENUE table verified successfully.")
    except Exception as e:
        logger.error(f"Error creating TRIP_REVENUE table: {e}")
    finally:
        if cursor:
            cursor.close()
        conn.close()


def _generate_next_revenue_id(cursor) -> str:
    """
    Generates the next sequential revenue ID in the format REVxxx.
    """
    try:
        cursor.execute("SELECT REVENUE_ID FROM TRIP_REVENUE")
        rows = cursor.fetchall()
        ids = []
        for r in rows:
            val = r[0]
            if val and val.startswith("REV"):
                try:
                    ids.append(int(val[3:]))
                except ValueError:
                    pass
        if not ids:
            return "REV001"
        return f"REV{max(ids) + 1:03d}"
    except Exception:
        return f"REV{uuid.uuid4().hex[:8].upper()}"


def save_trip_revenue(
    trip_id: str,
    amount: float,
    revenue_date: str,
    description: str = ""
) -> tuple[bool, str, str]:
    """
    Saves or updates a trip's revenue in the TRIP_REVENUE table.
    Enforces that there is at most one revenue record per Trip ID.
    
    Returns: (success_status, message, action_performed)
      action_performed: 'INSERT' or 'UPDATE'
    """
    clean_trip = trip_id.strip().upper() if trip_id else ""
    clean_desc = description.strip() if description else ""
    
    if not clean_trip:
        return False, "❌ Trip ID is required.", ""
        
    if amount < 0:
        return False, "❌ Revenue amount cannot be negative.", ""
        
    conn = get_connection()
    if conn is None:
        return False, "❌ Database connection failed.", ""
        
    cursor = None
    try:
        cursor = conn.cursor()
        
        # 1. Verify trip exists in TRIPS table
        cursor.execute("SELECT COUNT(*) FROM TRIPS WHERE UPPER(TRIM(TRIP_ID)) = %s", (clean_trip,))
        count_trip = cursor.fetchone()[0]
        if count_trip == 0:
            return False, f"❌ Trip ID '{clean_trip}' does not exist in the system.", ""
            
        # 2. Check if a revenue record already exists for this trip_id
        cursor.execute("SELECT REVENUE_ID FROM TRIP_REVENUE WHERE UPPER(TRIM(TRIP_ID)) = %s", (clean_trip,))
        row = cursor.fetchone()
        
        if row:
            rev_id = row[0]
            # Perform UPDATE
            cursor.execute("""
                UPDATE TRIP_REVENUE 
                SET REVENUE_AMOUNT = %s,
                    REVENUE_DATE = %s,
                    DESCRIPTION = %s
                WHERE REVENUE_ID = %s
            """, (amount, revenue_date, clean_desc, rev_id))
            conn.commit()
            logger.info(f"Revenue record {rev_id} updated for Trip {clean_trip}.")
            try:
                from authentication.notification_service import create_notification
                create_notification(
                    event_type="Revenue Updated",
                    title="Revenue Updated",
                    message=f"Revenue for Trip {clean_trip} was updated.",
                    module_name="Revenue",
                    trip_id=clean_trip
                )
            except Exception as ne:
                logger.error(f"Failed to log update notification: {ne}")
            return True, "✅ Revenue updated successfully.", "UPDATE"
        else:
            # Perform INSERT
            rev_id = _generate_next_revenue_id(cursor)
            cursor.execute("""
                INSERT INTO TRIP_REVENUE (
                    REVENUE_ID, TRIP_ID, REVENUE_AMOUNT, REVENUE_DATE, DESCRIPTION
                ) VALUES (%s, %s, %s, %s, %s)
            """, (rev_id, clean_trip, amount, revenue_date, clean_desc))
            conn.commit()
            logger.info(f"Revenue record {rev_id} created for Trip {clean_trip}.")
            try:
                from authentication.notification_service import create_notification
                create_notification(
                    event_type="Revenue Added",
                    title="Revenue Added",
                    message=f"Revenue of ₹{amount:,.2f} was recorded for Trip {clean_trip}.",
                    module_name="Revenue",
                    trip_id=clean_trip
                )
            except Exception as ne:
                logger.error(f"Failed to log insert notification: {ne}")
            return True, "✅ Revenue recorded successfully.", "INSERT"
            
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Error saving revenue for trip '{clean_trip}': {e}")
        if conn:
            try:
                conn.rollback()
            except Exception:
                pass
        return False, f"❌ Failed to save revenue: {str(e)}", ""
    finally:
        if cursor:
            cursor.close()
        conn.close()


def get_trip_revenue(trip_id: str) -> dict | None:
    """
    Fetches the recorded revenue for a specific trip.
    """
    clean_trip = trip_id.strip().upper() if trip_id else ""
    if not clean_trip:
        return None
        
    conn = get_connection()
    if conn is None:
        return None
        
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT REVENUE_ID, TRIP_ID, REVENUE_AMOUNT, REVENUE_DATE, DESCRIPTION
            FROM TRIP_REVENUE
            WHERE UPPER(TRIM(TRIP_ID)) = %s
        """, (clean_trip,))
        row = cursor.fetchone()
        if row:
            date_str = ""
            if row[3]:
                try:
                    date_str = row[3].strftime("%Y-%m-%d")
                except Exception:
                    date_str = str(row[3])
            return {
                "revenue_id": row[0],
                "trip_id": row[1],
                "revenue_amount": float(row[2]),
                "revenue_date": date_str,
                "description": row[4] or ""
            }
        return None
    except Exception as e:
        logger.error(f"Error fetching revenue for trip '{clean_trip}': {e}")
        return None
    finally:
        if cursor:
            cursor.close()
        conn.close()


def get_trip_financial_details() -> list[dict]:
    """
    Queries financial breakdowns for all trips (Revenue, Expenses, and Profit).
    Enforces rule: profit is 'Not Available' if revenue has not been recorded.
    """
    conn = get_connection()
    if conn is None:
        return []
        
    cursor = None
    try:
        cursor = conn.cursor()
        # Query joining TRIPS, TRIP_EXPENSES (sums), and TRIP_REVENUE
        cursor.execute("""
            SELECT 
                T.TRIP_ID,
                T.DRIVER_ID,
                T.TRUCK_ID,
                T.TRIP_STATUS,
                T.START_DATE,
                T.END_DATE,
                R.REVENUE_AMOUNT,
                E.SUM_EXPENSE,
                T.SOURCE,
                T.DESTINATION,
                T.DRIVER_TRIP_SALARY
            FROM TRIPS T
            LEFT JOIN TRIP_REVENUE R ON T.TRIP_ID = R.TRIP_ID
            LEFT JOIN (
                SELECT TRIP_ID, SUM(COALESCE(TOTAL_EXPENSE, 0.0)) AS SUM_EXPENSE
                FROM TRIP_EXPENSES
                GROUP BY TRIP_ID
            ) E ON T.TRIP_ID = E.TRIP_ID
            ORDER BY T.TRIP_ID DESC
        """)
        rows = cursor.fetchall()
        
        results = []
        for r in rows:
            trip_id = r[0]
            driver_id = r[1] or ""
            truck_id = r[2] or ""
            status = r[3] or "Scheduled"
            
            start_date_str = r[4].strftime("%Y-%m-%d") if r[4] else ""
            end_date_str = r[5].strftime("%Y-%m-%d") if r[5] else ""
            
            revenue = float(r[6]) if r[6] is not None else None
            expenses = float(r[7]) if r[7] is not None else 0.0
            source = r[8] or ""
            destination = r[9] or ""
            driver_trip_salary = float(r[10]) if len(r) > 10 and r[10] is not None else 0.0
            
            # Profit logic
            profit = None
            if revenue is not None:
                profit = revenue - expenses - driver_trip_salary
                
            results.append({
                "trip_id": trip_id,
                "driver_id": driver_id,
                "truck_id": truck_id,
                "status": status,
                "start_date": start_date_str,
                "end_date": end_date_str,
                "revenue": revenue,       # float or None
                "expenses": expenses,     # float
                "driver_trip_salary": driver_trip_salary,
                "profit": profit,          # float or None
                "source": source,
                "destination": destination
            })
        return results
    except Exception as e:
        logger.error(f"Error fetching trip financial details: {e}")
        return []
    finally:
        if cursor:
            cursor.close()
        conn.close()


def get_financial_dashboard_stats() -> dict:
    """
    Computes system-level financial aggregations:
    - Total Revenue (SUM of actual recorded revenues)
    - Total Expenses (SUM of actual trip expenses)
    - Net Profit (Total Revenue - Total Expenses - Total Driver Salaries)
    - Avg Revenue per Trip (Total Revenue / count of trips with revenue)
    - Avg Expense per Trip (Total Expenses / count of trips with expenses)
    - Profit Margin ((Net Profit / Total Revenue) * 100)
    - Monthly Finance Trend
    """
    stats = {
        "total_revenue": 0.0,
        "total_expenses": 0.0,
        "net_profit": 0.0,
        "avg_revenue": 0.0,
        "avg_expense": 0.0,
        "profit_margin": 0.0,
        "monthly_revenue_trend": [],
        "monthly_expense_trend": [],
        "monthly_profit_trend": [],
        "monthly_combined_trend": []
    }
    
    conn = get_connection()
    if conn is None:
        return stats
        
    cursor = None
    try:
        cursor = conn.cursor()
        
        # 1. Total Revenue & Count
        cursor.execute("SELECT SUM(REVENUE_AMOUNT), COUNT(*) FROM TRIP_REVENUE")
        row = cursor.fetchone()
        total_rev = float(row[0]) if row and row[0] is not None else 0.0
        count_rev = int(row[1]) if row and row[1] is not None else 0
        stats["total_revenue"] = total_rev
        
        # 2. Total Expenses & Count
        cursor.execute("SELECT SUM(TOTAL_EXPENSE), COUNT(DISTINCT TRIP_ID) FROM TRIP_EXPENSES")
        row = cursor.fetchone()
        total_exp = float(row[0]) if row and row[0] is not None else 0.0
        count_exp = int(row[1]) if row and row[1] is not None else 0
        stats["total_expenses"] = total_exp
        
        # 2.5 Total Driver Salaries
        cursor.execute("SELECT SUM(COALESCE(DRIVER_TRIP_SALARY, 0.0)) FROM TRIPS")
        row = cursor.fetchone()
        total_salaries = float(row[0]) if row and row[0] is not None else 0.0
        
        # 3. Net Profit & Profit Margin
        stats["net_profit"] = total_rev - total_exp - total_salaries
        if total_rev > 0:
            stats["profit_margin"] = (stats["net_profit"] / total_rev) * 100
            
        # 4. Averages
        if count_rev > 0:
            stats["avg_revenue"] = total_rev / count_rev
        if count_exp > 0:
            stats["avg_expense"] = total_exp / count_exp
            
        # 5. Monthly Revenue Trend
        cursor.execute("""
            SELECT TO_CHAR(REVENUE_DATE, 'YYYY-MM') AS yr_mo, SUM(REVENUE_AMOUNT)
            FROM TRIP_REVENUE
            GROUP BY yr_mo
            ORDER BY yr_mo ASC
        """)
        rows_rev = cursor.fetchall()
        
        # 6. Monthly Expense Trend
        cursor.execute("""
            SELECT TO_CHAR(CREATED_AT, 'YYYY-MM') AS yr_mo, SUM(TOTAL_EXPENSE)
            FROM TRIP_EXPENSES
            GROUP BY yr_mo
            ORDER BY yr_mo ASC
        """)
        rows_exp = cursor.fetchall()
        
        # 7. Monthly Driver Salary Trend
        cursor.execute("""
            SELECT TO_CHAR(CREATED_AT, 'YYYY-MM') AS yr_mo, SUM(COALESCE(DRIVER_TRIP_SALARY, 0.0))
            FROM TRIPS
            GROUP BY yr_mo
            ORDER BY yr_mo ASC
        """)
        rows_sal = cursor.fetchall()
        
        # Merge trends in Python for robustness
        monthly_map = {}
        for r in rows_rev:
            mo = r[0]
            val = float(r[1]) if r[1] is not None else 0.0
            monthly_map[mo] = {"revenue": val, "expense": 0.0, "salary": 0.0}
            
        for r in rows_exp:
            mo = r[0]
            val = float(r[1]) if r[1] is not None else 0.0
            if mo not in monthly_map:
                monthly_map[mo] = {"revenue": 0.0, "expense": val, "salary": 0.0}
            else:
                monthly_map[mo]["expense"] = val
                
        for r in rows_sal:
            mo = r[0]
            if mo is None:
                continue
            val = float(r[1]) if r[1] is not None else 0.0
            if mo not in monthly_map:
                monthly_map[mo] = {"revenue": 0.0, "expense": 0.0, "salary": val}
            else:
                monthly_map[mo]["salary"] = val
                
        # Sort months chronologically
        sorted_months = sorted(monthly_map.keys())
        for mo in sorted_months:
            rev_val = monthly_map[mo]["revenue"]
            exp_val = monthly_map[mo]["expense"]
            sal_val = monthly_map[mo]["salary"]
            prof_val = rev_val - exp_val - sal_val
            stats["monthly_combined_trend"].append({
                "month": mo,
                "revenue": rev_val,
                "expense": exp_val,
                "profit": prof_val
            })
            
    except Exception as e:
        logger.error(f"Error querying financial stats: {e}")
    finally:
        if cursor:
            cursor.close()
        conn.close()
        
    return stats

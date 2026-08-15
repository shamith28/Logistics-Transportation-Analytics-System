"""
Admin Dashboard Service layer for querying operational stats and charts dynamically from Snowflake.
Includes robust error handling and fallback values.
"""

import time
import logging
import traceback
from database.snowflake_connection import get_connection

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def get_admin_dashboard_data() -> dict:
    """
    Fetches dynamic KPI metrics and chart datasets from Snowflake.
    Ensures failure of individual queries does not crash the dashboard.
    """
    start_time = time.time()
    logger.info("Admin Dashboard Service: Fetching dynamic stats bundle from Snowflake...")
    
    conn = None
    cursor = None
    
    data = {
        "kpis": {
            "total_drivers": 0,
            "total_trucks": 0,
            "total_trips": 0,
            "active_trips": 0,
            "completed_trips": 0,
            "scheduled_trips": 0,
            "rejected_trips": 0,
            "total_expenses": 0.0,
        },
        "trips_by_driver": [],
        "trips_by_truck": [],
        "expenses_breakdown": {
            "fuel": 0.0,
            "other": 0.0,
            "total": 0.0
        },
        "monthly_trend": []
    }
    
    try:
        conn = get_connection()
        if conn is None:
            raise ConnectionError("Snowflake get_connection returned None.")
            
        cursor = conn.cursor()
        
        # 1. Total Drivers
        try:
            cursor.execute("SELECT COUNT(*) FROM DRIVERS")
            row = cursor.fetchone()
            if row:
                data["kpis"]["total_drivers"] = int(row[0]) if row[0] is not None else 0
        except Exception as e:
            logger.error(f"Error querying total drivers: {e}")
            
        # 2. Total Trucks
        try:
            cursor.execute("SELECT COUNT(*) FROM TRUCKS")
            row = cursor.fetchone()
            if row:
                data["kpis"]["total_trucks"] = int(row[0]) if row[0] is not None else 0
        except Exception as e:
            logger.error(f"Error querying total trucks: {e}")
            
        # 3. Trips Totals & Status Breakdowns
        try:
            cursor.execute("""
                SELECT 
                    COUNT(*),
                    COUNT(CASE WHEN UPPER(TRIM(TRIP_STATUS)) = 'IN PROGRESS' THEN 1 END),
                    COUNT(CASE WHEN UPPER(TRIM(TRIP_STATUS)) = 'COMPLETED' THEN 1 END),
                    COUNT(CASE WHEN UPPER(TRIM(TRIP_STATUS)) = 'SCHEDULED' THEN 1 END),
                    COUNT(CASE WHEN UPPER(TRIM(TRIP_STATUS)) = 'REJECTED' THEN 1 END)
                FROM TRIPS
            """)
            row = cursor.fetchone()
            if row:
                data["kpis"]["total_trips"] = int(row[0]) if row[0] is not None else 0
                data["kpis"]["active_trips"] = int(row[1]) if row[1] is not None else 0
                data["kpis"]["completed_trips"] = int(row[2]) if row[2] is not None else 0
                data["kpis"]["scheduled_trips"] = int(row[3]) if row[3] is not None else 0
                data["kpis"]["rejected_trips"] = int(row[4]) if row[4] is not None else 0
        except Exception as e:
            logger.error(f"Error querying trips status KPI breakdown: {e}")
            
        # 4. Total Expenses & breakdown
        try:
            cursor.execute("""
                SELECT 
                    SUM(COALESCE(FUEL_EXPENSE, 0.0)),
                    SUM(COALESCE(OTHER_EXPENSE, 0.0)),
                    SUM(COALESCE(TOTAL_EXPENSE, 0.0))
                FROM TRIP_EXPENSES
            """)
            row = cursor.fetchone()
            if row:
                data["expenses_breakdown"]["fuel"] = float(row[0]) if row[0] is not None else 0.0
                data["expenses_breakdown"]["other"] = float(row[1]) if row[1] is not None else 0.0
                data["expenses_breakdown"]["total"] = float(row[2]) if row[2] is not None else 0.0
                data["kpis"]["total_expenses"] = data["expenses_breakdown"]["total"]
        except Exception as e:
            logger.error(f"Error querying total trip expenses: {e}")
            
        # 5. Trips by Driver
        try:
            cursor.execute("""
                SELECT COALESCE(DRIVER_ID, 'Unknown'), COUNT(*) AS trip_count 
                FROM TRIPS 
                GROUP BY DRIVER_ID 
                ORDER BY trip_count DESC 
                LIMIT 6
            """)
            rows = cursor.fetchall()
            data["trips_by_driver"] = [{"driver_id": r[0], "count": r[1]} for r in rows]
        except Exception as e:
            logger.error(f"Error querying trips by driver: {e}")
            
        # 6. Trips by Truck
        try:
            cursor.execute("""
                SELECT COALESCE(TRUCK_ID, 'Unknown'), COUNT(*) AS trip_count 
                FROM TRIPS 
                GROUP BY TRUCK_ID 
                ORDER BY trip_count DESC 
                LIMIT 6
            """)
            rows = cursor.fetchall()
            data["trips_by_truck"] = [{"truck_id": r[0], "count": r[1]} for r in rows]
        except Exception as e:
            logger.error(f"Error querying trips by truck: {e}")
            
        # 7. Monthly Trend
        try:
            cursor.execute("""
                SELECT 
                    TO_CHAR(START_DATE, 'YYYY-MM') AS yr_mo,
                    COUNT(*)
                FROM TRIPS
                WHERE START_DATE IS NOT NULL
                GROUP BY yr_mo
                ORDER BY yr_mo ASC
                LIMIT 12
            """)
            rows = cursor.fetchall()
            data["monthly_trend"] = [{"month": r[0], "count": r[1]} for r in rows]
        except Exception as e:
            logger.error(f"Error querying monthly trend: {e}")
            
    except Exception as e:
        traceback.print_exc()
        logger.error(f"Dashboard Service general error: {e}")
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
                
    elapsed = time.time() - start_time
    logger.info(f"Dashboard Service load executed in {elapsed:.2f} seconds.")
    return data

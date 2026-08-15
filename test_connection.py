from database.snowflake_connection import get_connection

print("Testing Snowflake Connection...")

conn = get_connection()

if conn:
    print("✅ Connected to Snowflake Successfully")
    conn.close()
else:
    print("❌ Connection Failed")
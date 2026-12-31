
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv('DATABASE_URL')
if DATABASE_URL and DATABASE_URL.startswith('postgres://'):
    DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)

def migrate_schema():
    if not DATABASE_URL:
        print("DATABASE_URL not found!")
        return

    print(f"Connecting to database...")
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cur = conn.cursor()
        
        # Check if users table exists
        cur.execute("SELECT to_regclass('public.users')")
        if not cur.fetchone()[0]:
             print("Users table does not exist. Skipping column migration.")
             return

        # List of columns expected in users table for preferences
        expected_columns = {
            'currency': "VARCHAR(10) DEFAULT 'USD'",
            'date_format': "VARCHAR(20) DEFAULT 'MM/DD/YYYY'",
            'number_format': "VARCHAR(20) DEFAULT '1,000.00'",
            'timezone': "VARCHAR(50) DEFAULT 'UTC'",
            'notifications_enabled': "BOOLEAN DEFAULT TRUE",
            'budget_alerts': "BOOLEAN DEFAULT TRUE",
            'budget_threshold': "INTEGER DEFAULT 80",
            'email_notifications': "BOOLEAN DEFAULT TRUE",
            'fiscal_year_start': "INTEGER DEFAULT 1",
            'week_start_day': "VARCHAR(20) DEFAULT 'Sunday'",
            'default_budget_period': "VARCHAR(20) DEFAULT 'monthly'",
            'auto_logout_minutes': "INTEGER DEFAULT 30",
            'ai_response_language': "VARCHAR(20) DEFAULT 'english'",
            'ai_chat_history_days': "INTEGER DEFAULT 30",
            'ai_suggestions_enabled': "BOOLEAN DEFAULT TRUE",
            'default_page': "VARCHAR(20) DEFAULT 'dashboard'",
            'chart_type': "VARCHAR(20) DEFAULT 'bar'",
            'items_per_page': "INTEGER DEFAULT 10",
            'compact_view': "BOOLEAN DEFAULT FALSE",
            'default_payment_method': "VARCHAR(20) DEFAULT 'cash'",
            'require_notes': "BOOLEAN DEFAULT FALSE",
            'default_category': "VARCHAR(50) DEFAULT 'Other'",
            'font_size': "VARCHAR(20) DEFAULT 'medium'",
            'high_contrast': "BOOLEAN DEFAULT FALSE",
            'reduce_animations': "BOOLEAN DEFAULT FALSE"
        }

        # Check existing columns
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'users'")
        existing_columns = [row[0] for row in cur.fetchall()]
        print(f"Existing columns: {existing_columns}")

        for col, definition in expected_columns.items():
            if col not in existing_columns:
                print(f"Adding missing column: {col}")
                try:
                    cur.execute(f"ALTER TABLE users ADD COLUMN {col} {definition}")
                    conn.commit()
                    print(f"Added {col} successfully.")
                except Exception as e:
                    print(f"Error adding {col}: {e}")
                    conn.rollback()

        cur.close()
        conn.close()
        print("Schema migration complete.")

    except Exception as e:
        print(f"Migration error: {e}")

if __name__ == "__main__":
    migrate_schema()

import sqlite3
import os

def migrate():
    db_path = "finance.db"
    if not os.path.exists(db_path):
        print(f"Database {db_path} not found.")
        return

    conn = sqlite3.connect(db_path)
    c = conn.cursor()

    try:
        # Check if column exists
        c.execute("PRAGMA table_info(expenses)")
        columns = [info[1] for info in c.fetchall()]
        
        if 'payment_method' not in columns:
            print("Adding payment_method column to expenses table...")
            c.execute("ALTER TABLE expenses ADD COLUMN payment_method TEXT DEFAULT 'Cash'")
            print("payment_method column added.")
        else:
            print("payment_method column already exists.")
            
        if 'is_essential' not in columns:
            print("Adding is_essential column to expenses table...")
            c.execute("ALTER TABLE expenses ADD COLUMN is_essential INTEGER DEFAULT 0")
            print("is_essential column added.")
        else:
            print("is_essential column already exists.")

        # Check for workspace_members missing columns
        c.execute("PRAGMA table_info(workspace_members)")
        wm_columns = [info[1] for info in c.fetchall()]
        
        if 'status' not in wm_columns:
            print("Adding status column to workspace_members table...")
            c.execute("ALTER TABLE workspace_members ADD COLUMN status TEXT DEFAULT 'accepted'")
            print("status column added.")
            
        if 'invited_by' not in wm_columns:
            print("Adding invited_by column to workspace_members table...")
            c.execute("ALTER TABLE workspace_members ADD COLUMN invited_by INTEGER")
            print("invited_by column added.")

        conn.commit()
        print("Migration completed successfully.")
        
    except Exception as e:
        print(f"Migration failed: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()

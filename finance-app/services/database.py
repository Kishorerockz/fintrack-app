import sqlite3
import os
import logging
from datetime import datetime
from utils import get_db_connection, sql, is_using_postgres

logger = logging.getLogger(__name__)

def init_db():
    conn = get_db_connection()
    c = conn.cursor()

    if is_using_postgres():
        # PostgreSQL schema
        tables = [
            ("users", """
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username TEXT,
                    email TEXT,
                    phone_number TEXT,
                    password TEXT,
                    full_name TEXT,
                    age INTEGER,
                    occupation TEXT,
                    monthly_income DOUBLE PRECISION DEFAULT 0,
                    gemini_api_key TEXT,
                    profile_pic TEXT,
                    profile_created TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    currency TEXT DEFAULT 'INR',
                    date_format TEXT DEFAULT 'MM/DD/YYYY',
                    number_format TEXT DEFAULT 'auto',
                    timezone TEXT DEFAULT 'UTC',
                    notifications_enabled BOOLEAN DEFAULT TRUE,
                    budget_alerts BOOLEAN DEFAULT TRUE,
                    budget_threshold INTEGER DEFAULT 80,
                    email_notifications BOOLEAN DEFAULT TRUE,
                    fiscal_year_start INTEGER DEFAULT 1,
                    week_start_day TEXT DEFAULT 'Sunday',
                    default_budget_period TEXT DEFAULT 'monthly',
                    auto_logout_minutes INTEGER DEFAULT 30,
                    ai_response_language TEXT DEFAULT 'english',
                    ai_chat_history_days INTEGER DEFAULT 30,
                    ai_suggestions_enabled BOOLEAN DEFAULT TRUE,
                    default_page TEXT DEFAULT 'dashboard',
                    chart_type TEXT DEFAULT 'bar',
                    items_per_page INTEGER DEFAULT 10,
                    compact_view BOOLEAN DEFAULT FALSE,
                    default_payment_method TEXT DEFAULT 'cash',
                    require_notes BOOLEAN DEFAULT FALSE,
                    default_category TEXT DEFAULT 'Other',
                    font_size TEXT DEFAULT 'medium',
                    high_contrast BOOLEAN DEFAULT FALSE,
                    reduce_animations BOOLEAN DEFAULT FALSE,
                    email_verified BOOLEAN DEFAULT FALSE,
                    verification_token TEXT,
                    verification_token_expires TIMESTAMP,
                    reset_token TEXT,
                    reset_token_expires TIMESTAMP,
                    totp_secret TEXT,
                    is_2fa_enabled BOOLEAN DEFAULT FALSE,
                    google_id TEXT
                )
            """),
            ("expenses", """
                CREATE TABLE IF NOT EXISTS expenses (
                    id SERIAL PRIMARY KEY,
                    amount DOUBLE PRECISION,
                    category TEXT,
                    note TEXT,
                    date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    user_id INTEGER REFERENCES users(id),
                    workspace_id INTEGER,
                    day_of_week TEXT,
                    is_essential INTEGER DEFAULT 0,
                    payment_method TEXT DEFAULT 'Cash',
                    is_tax_deductible BOOLEAN DEFAULT FALSE
                )
            """),
            ("budget", """
                CREATE TABLE IF NOT EXISTS budgets (
                    id SERIAL PRIMARY KEY,
                    amount DOUBLE PRECISION,
                    user_id INTEGER REFERENCES users(id),
                    workspace_id INTEGER
                )
            """),
            ("insurance", """
                CREATE TABLE IF NOT EXISTS insurances (
                    id SERIAL PRIMARY KEY,
                    type TEXT,
                    company TEXT,
                    premium_amount DOUBLE PRECISION,
                    frequency TEXT,
                    due_date TEXT,
                    status TEXT DEFAULT 'active',
                    user_id INTEGER REFERENCES users(id),
                    workspace_id INTEGER
                )
            """),
            ("savings", """
                CREATE TABLE IF NOT EXISTS savings (
                    id SERIAL PRIMARY KEY,
                    amount DOUBLE PRECISION,
                    date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    note TEXT,
                    user_id INTEGER REFERENCES users(id),
                    workspace_id INTEGER
                )
            """),
            ("savings_goal", """
                CREATE TABLE IF NOT EXISTS savings_goals (
                    id SERIAL PRIMARY KEY,
                    target_amount DOUBLE PRECISION,
                    current_amount DOUBLE PRECISION DEFAULT 0,
                    deadline TEXT,
                    user_id INTEGER REFERENCES users(id),
                    workspace_id INTEGER
                )
            """),
            ("todos", """
                CREATE TABLE IF NOT EXISTS todos (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    title TEXT,
                    description TEXT,
                    category TEXT,
                    priority TEXT DEFAULT 'medium',
                    due_date TEXT,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("loans", """
                CREATE TABLE IF NOT EXISTS loans (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    type TEXT,
                    entity_name TEXT,
                    principal_amount DOUBLE PRECISION,
                    interest_rate DOUBLE PRECISION,
                    duration INTEGER,
                    start_date TEXT,
                    status TEXT DEFAULT 'Active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("emis", """
                CREATE TABLE IF NOT EXISTS emis (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    product_name TEXT NOT NULL,
                    total_amount DOUBLE PRECISION NOT NULL,
                    monthly_installment DOUBLE PRECISION NOT NULL,
                    remaining_tenure INTEGER NOT NULL,
                    next_due_date DATE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("workspaces", """
                CREATE TABLE IF NOT EXISTS workspaces (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    owner_id INTEGER REFERENCES users(id),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("workspace_members", """
                CREATE TABLE IF NOT EXISTS workspace_members (
                    workspace_id INTEGER REFERENCES workspaces(id) ON DELETE CASCADE,
                    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                    role TEXT DEFAULT 'member',
                    status TEXT DEFAULT 'accepted',
                    invited_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (workspace_id, user_id)
                )
            """),
            ("expense_splits", """
                CREATE TABLE IF NOT EXISTS expense_splits (
                    id SERIAL PRIMARY KEY,
                    expense_id INTEGER REFERENCES expenses(id) ON DELETE CASCADE,
                    owed_by_user_id INTEGER REFERENCES users(id),
                    amount DOUBLE PRECISION NOT NULL,
                    is_settled BOOLEAN DEFAULT FALSE,
                    settled_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("category_budgets", """
                CREATE TABLE IF NOT EXISTS category_budgets (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    category TEXT,
                    amount DOUBLE PRECISION,
                    period TEXT DEFAULT 'monthly',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("notifications", """
                CREATE TABLE IF NOT EXISTS notifications (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    title TEXT,
                    message TEXT,
                    type TEXT,
                    priority TEXT DEFAULT 'medium',
                    is_read BOOLEAN DEFAULT FALSE,
                    action_url TEXT,
                    action_label TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("expense_predictions", """
                CREATE TABLE IF NOT EXISTS expense_predictions (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    category TEXT,
                    predicted_amount DOUBLE PRECISION,
                    confidence REAL DEFAULT 0.0,
                    period TEXT DEFAULT 'next_month',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("chat_history", """
                CREATE TABLE IF NOT EXISTS chat_history (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    role TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at VARCHAR DEFAULT TO_CHAR(CURRENT_TIMESTAMP, 'YYYY-MM-DD"T"HH24:MI:SS')
                )
            """),
            ("recurring_expenses", """
                CREATE TABLE IF NOT EXISTS recurring_expenses (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    name TEXT NOT NULL,
                    amount DOUBLE PRECISION NOT NULL,
                    category TEXT NOT NULL,
                    frequency TEXT DEFAULT 'monthly',
                    start_date DATE NOT NULL,
                    next_due_date DATE NOT NULL,
                    end_date DATE,
                    note TEXT,
                    is_active BOOLEAN DEFAULT TRUE,
                    reminder_days INTEGER DEFAULT 3,
                    last_created_date DATE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("budget_goals", """
                CREATE TABLE IF NOT EXISTS budget_goals (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    name TEXT NOT NULL,
                    target_amount DOUBLE PRECISION NOT NULL,
                    current_amount DOUBLE PRECISION DEFAULT 0,
                    emoji TEXT DEFAULT '💰',
                    color TEXT DEFAULT '#4f46e5',
                    category TEXT,
                    deadline DATE,
                    description TEXT,
                    priority TEXT DEFAULT 'medium',
                    status TEXT DEFAULT 'active',
                    completed_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("user_badges", """
                CREATE TABLE IF NOT EXISTS user_badges (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    badge_key TEXT NOT NULL,
                    earned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, badge_key)
                )
            """),
            ("investments", """
                CREATE TABLE IF NOT EXISTS investments (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    asset_name TEXT NOT NULL,
                    asset_symbol TEXT NOT NULL,
                    quantity DOUBLE PRECISION NOT NULL,
                    purchase_price DOUBLE PRECISION NOT NULL,
                    current_price DOUBLE PRECISION NOT NULL,
                    asset_type TEXT DEFAULT 'Stock',
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("exchange_rates", """
                CREATE TABLE IF NOT EXISTS exchange_rates (
                    id SERIAL PRIMARY KEY,
                    base_currency TEXT NOT NULL,
                    target_currency TEXT NOT NULL,
                    rate DOUBLE PRECISION NOT NULL,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(base_currency, target_currency)
                )
            """),
            ("plaid_items", """
                CREATE TABLE IF NOT EXISTS plaid_items (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    access_token TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    institution_name TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """),
            ("custom_categories", """
                CREATE TABLE IF NOT EXISTS custom_categories (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id),
                    name TEXT NOT NULL,
                    type TEXT NOT NULL DEFAULT 'expense',
                    created_at TEXT DEFAULT TO_CHAR(CURRENT_TIMESTAMP, 'YYYY-MM-DD"T"HH24:MI:SS'),
                    UNIQUE(user_id, name)
                )
            """),
            ("accounts", """
                CREATE TABLE IF NOT EXISTS accounts (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    type TEXT DEFAULT 'Bank Account',
                    balance DOUBLE PRECISION DEFAULT 0,
                    currency TEXT DEFAULT 'INR',
                    is_default BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                ALTER TABLE accounts ENABLE ROW LEVEL SECURITY
            """),
            ("incomes", """
                CREATE TABLE IF NOT EXISTS incomes (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    amount DOUBLE PRECISION NOT NULL,
                    source TEXT NOT NULL,
                    date TEXT,
                    note TEXT,
                    account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL
                );
                ALTER TABLE incomes ENABLE ROW LEVEL SECURITY
            """),
            ("category_rules", """
                CREATE TABLE IF NOT EXISTS category_rules (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    payee_keyword TEXT NOT NULL,
                    category TEXT NOT NULL,
                    use_count INTEGER DEFAULT 1,
                    last_used TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, payee_keyword, category)
                );
                ALTER TABLE category_rules ENABLE ROW LEVEL SECURITY
            """),
            ("alert_log", """
                CREATE TABLE IF NOT EXISTS alert_log (
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    alert_id TEXT NOT NULL,
                    first_seen DOUBLE PRECISION NOT NULL,
                    read_at DOUBLE PRECISION,
                    dismissed_at DOUBLE PRECISION,
                    pushed_at DOUBLE PRECISION,
                    PRIMARY KEY (user_id, alert_id)
                );
                ALTER TABLE alert_log ENABLE ROW LEVEL SECURITY
            """),
            ("push_subscriptions", """
                CREATE TABLE IF NOT EXISTS push_subscriptions (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    endpoint TEXT NOT NULL UNIQUE,
                    p256dh TEXT NOT NULL,
                    auth TEXT NOT NULL,
                    language TEXT,
                    timezone TEXT,
                    created_at DOUBLE PRECISION NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_push_subscriptions_user ON push_subscriptions (user_id);
                ALTER TABLE push_subscriptions ENABLE ROW LEVEL SECURITY
            """),
            ("site_values", """
                CREATE TABLE IF NOT EXISTS site_values (
                    name TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at DOUBLE PRECISION NOT NULL DEFAULT 0
                );
                ALTER TABLE site_values ENABLE ROW LEVEL SECURITY
            """),
            ("phone_links", """
                CREATE TABLE IF NOT EXISTS phone_links (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
                    key_hash TEXT NOT NULL UNIQUE,
                    timezone TEXT,
                    account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_message_at DOUBLE PRECISION,
                    last_result TEXT
                );
                ALTER TABLE phone_links ENABLE ROW LEVEL SECURITY
            """),
            ("phone_payments", """
                CREATE TABLE IF NOT EXISTS phone_payments (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    kind TEXT NOT NULL,
                    record_id INTEGER NOT NULL,
                    amount DOUBLE PRECISION NOT NULL,
                    reference TEXT,
                    channel TEXT NOT NULL,
                    message_hash TEXT NOT NULL,
                    received_at DOUBLE PRECISION NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_phone_payments_user ON phone_payments (user_id, received_at);
                ALTER TABLE phone_payments ENABLE ROW LEVEL SECURITY
            """),
            ("net_worth_history", """
                CREATE TABLE IF NOT EXISTS net_worth_history (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    date TEXT NOT NULL,
                    net_worth DOUBLE PRECISION NOT NULL,
                    UNIQUE(user_id, date)
                );
                ALTER TABLE net_worth_history ENABLE ROW LEVEL SECURITY
            """),
            ("revoked_sessions", """
                CREATE TABLE IF NOT EXISTS revoked_sessions (
                    session_id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    expires_at TIMESTAMP NOT NULL
                );
                ALTER TABLE revoked_sessions ENABLE ROW LEVEL SECURITY
            """),
            ("profile_photos", """
                CREATE TABLE IF NOT EXISTS profile_photos (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
                    image BYTEA NOT NULL
                );
                ALTER TABLE profile_photos ENABLE ROW LEVEL SECURITY
            """)
        ]

        for table_name, schema_sql in tables:
            try:
                c.execute(schema_sql)
                conn.commit()
            except Exception as e:
                conn.rollback()
                error_msg = str(e).lower()
                # PostgreSQL race condition errors during concurrent DDL:
                # - 23505: Unique violation (often on pg_type)
                # - 42P07: Duplicate table (relation already exists)
                # - 42710: Duplicate object (type already exists)
                if any(x in error_msg for x in ["already exists", "duplicate", "23505", "42p07", "42710"]):
                    pass # Ignore if table/type already exists (race condition)
                else:
                    logger.error(f"Error creating table {table_name}: {e}")

        # PostgreSQL Migrations & Indexes
        execute_migrations_postgres(c, conn)

    else:
        # SQLite schema
        c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            email TEXT,
            password TEXT,
            full_name TEXT,
            age INTEGER,
            occupation TEXT,
            monthly_income DOUBLE PRECISION DEFAULT 0,
            gemini_api_key TEXT,
            profile_pic TEXT,
            profile_created TEXT,
            currency TEXT DEFAULT 'INR',
            date_format TEXT DEFAULT 'MM/DD/YYYY',
            number_format TEXT DEFAULT 'auto',
            timezone TEXT DEFAULT 'UTC',
            notifications_enabled INTEGER DEFAULT 1,
            budget_alerts INTEGER DEFAULT 1,
            budget_threshold INTEGER DEFAULT 80,
            email_notifications INTEGER DEFAULT 1,
            fiscal_year_start INTEGER DEFAULT 1,
            week_start_day TEXT DEFAULT 'Sunday',
            default_budget_period TEXT DEFAULT 'monthly',
            auto_logout_minutes INTEGER DEFAULT 30,
            ai_response_language TEXT DEFAULT 'english',
            ai_chat_history_days INTEGER DEFAULT 30,
            ai_suggestions_enabled INTEGER DEFAULT 1,
            default_page TEXT DEFAULT 'dashboard',
            chart_type TEXT DEFAULT 'bar',
            items_per_page INTEGER DEFAULT 10,
            compact_view INTEGER DEFAULT 0,
            default_payment_method TEXT DEFAULT 'cash',
            require_notes INTEGER DEFAULT 0,
            default_category TEXT DEFAULT 'Other',
            font_size TEXT DEFAULT 'medium',
            high_contrast INTEGER DEFAULT 0,
            reduce_animations INTEGER DEFAULT 0,
            private_mode INTEGER DEFAULT 0,
            base_currency TEXT DEFAULT 'INR',
            email_verified INTEGER DEFAULT 0,
            verification_token TEXT,
            verification_token_expires TEXT,
            reset_token TEXT,
            reset_token_expires TEXT,
            totp_secret TEXT,
            is_2fa_enabled INTEGER DEFAULT 0,
            smart_alerts INTEGER DEFAULT 1,
            bill_reminder_days INTEGER DEFAULT 7
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount DOUBLE PRECISION,
            category TEXT,
            note TEXT,
            date TEXT DEFAULT CURRENT_TIMESTAMP,
            user_id INTEGER,
            workspace_id INTEGER,
            day_of_week TEXT,
            is_essential INTEGER DEFAULT 0,
            payment_method TEXT DEFAULT 'Cash',
            is_tax_deductible INTEGER DEFAULT 0
        )
        """)
        
        c.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount DOUBLE PRECISION,
            user_id INTEGER,
            workspace_id INTEGER
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS insurances (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT,
            company TEXT,
            premium_amount DOUBLE PRECISION,
            frequency TEXT,
            due_date TEXT,
            status TEXT DEFAULT 'active',
            user_id INTEGER,
            workspace_id INTEGER
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS savings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount DOUBLE PRECISION,
            date TEXT DEFAULT CURRENT_TIMESTAMP,
            note TEXT,
            user_id INTEGER,
            workspace_id INTEGER
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS savings_goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_amount DOUBLE PRECISION,
            current_amount DOUBLE PRECISION DEFAULT 0,
            deadline TEXT,
            user_id INTEGER,
            workspace_id INTEGER
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            title TEXT,
            description TEXT,
            category TEXT,
            priority TEXT DEFAULT 'medium',
            due_date TEXT,
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS loans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            type TEXT,
            entity_name TEXT,
            principal_amount DOUBLE PRECISION,
            interest_rate DOUBLE PRECISION,
            duration INTEGER,
            start_date TEXT,
            status TEXT DEFAULT 'Active',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS emis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            product_name TEXT,
            total_amount DOUBLE PRECISION,
            monthly_installment DOUBLE PRECISION,
            remaining_tenure INTEGER,
            next_due_date TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """)
        
        c.execute("""
        CREATE TABLE IF NOT EXISTS workspaces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            owner_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (owner_id) REFERENCES users (id)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS workspace_members (
            workspace_id INTEGER,
            user_id INTEGER,
            role TEXT DEFAULT 'member',
            status TEXT DEFAULT 'accepted',
            invited_by INTEGER,
            joined_at TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (workspace_id, user_id),
            FOREIGN KEY (workspace_id) REFERENCES workspaces (id),
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (invited_by) REFERENCES users (id)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS expense_splits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            expense_id INTEGER,
            owed_by_user_id INTEGER,
            amount DOUBLE PRECISION NOT NULL,
            is_settled INTEGER DEFAULT 0,
            settled_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (expense_id) REFERENCES expenses (id),
            FOREIGN KEY (owed_by_user_id) REFERENCES users (id)
        )
        """)
        
        c.execute("""
        CREATE TABLE IF NOT EXISTS category_budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            category TEXT,
            amount DOUBLE PRECISION,
            period TEXT DEFAULT 'monthly',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """)
        
        c.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            title TEXT,
            message TEXT,
            type TEXT,
            priority TEXT DEFAULT 'medium',
            is_read INTEGER DEFAULT 0,
            action_url TEXT,
            action_label TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """)
        
        c.execute("""
        CREATE TABLE IF NOT EXISTS expense_predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            category TEXT,
            predicted_amount DOUBLE PRECISION,
            confidence REAL DEFAULT 0.0,
            period TEXT DEFAULT 'next_month',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            role TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now')),
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS recurring_expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            name TEXT NOT NULL,
            amount DOUBLE PRECISION NOT NULL,
            category TEXT NOT NULL,
            frequency TEXT DEFAULT 'monthly',
            start_date TEXT NOT NULL,
            next_due_date TEXT NOT NULL,
            end_date TEXT,
            note TEXT,
            is_active INTEGER DEFAULT 1,
            reminder_days INTEGER DEFAULT 3,
            last_created_date TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """)
        
        c.execute("""
        CREATE TABLE IF NOT EXISTS budget_goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            name TEXT NOT NULL,
            target_amount DOUBLE PRECISION NOT NULL,
            current_amount DOUBLE PRECISION DEFAULT 0,
            emoji TEXT DEFAULT '💰',
            color TEXT DEFAULT '#4f46e5',
            category TEXT,
            deadline TEXT,
            description TEXT,
            priority TEXT DEFAULT 'medium',
            status TEXT DEFAULT 'active',
            completed_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS user_badges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            badge_key TEXT NOT NULL,
            earned_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id),
            UNIQUE(user_id, badge_key)
        )
        """)
        
        c.execute("""
        CREATE TABLE IF NOT EXISTS investments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            asset_name TEXT NOT NULL,
            asset_symbol TEXT NOT NULL,
            quantity DOUBLE PRECISION NOT NULL,
            purchase_price DOUBLE PRECISION NOT NULL,
            current_price DOUBLE PRECISION NOT NULL,
            asset_type TEXT DEFAULT 'Stock',
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS exchange_rates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            base_currency TEXT NOT NULL,
            target_currency TEXT NOT NULL,
            rate DOUBLE PRECISION NOT NULL,
            last_updated TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(base_currency, target_currency)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS plaid_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            access_token TEXT NOT NULL,
            item_id TEXT NOT NULL,
            institution_name TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS custom_categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            type TEXT NOT NULL DEFAULT 'expense',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id),
            UNIQUE(user_id, name)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            type TEXT DEFAULT 'Bank Account',
            balance DOUBLE PRECISION DEFAULT 0,
            currency TEXT DEFAULT 'INR',
            is_default INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS incomes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount DOUBLE PRECISION NOT NULL,
            source TEXT NOT NULL,
            date TEXT,
            note TEXT,
            account_id INTEGER,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (account_id) REFERENCES accounts (id) ON DELETE SET NULL
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS profile_photos (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL UNIQUE,
            image BLOB NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS category_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            payee_keyword TEXT NOT NULL,
            category TEXT NOT NULL,
            use_count INTEGER DEFAULT 1,
            last_used TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            UNIQUE(user_id, payee_keyword, category)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS alert_log (
            user_id INTEGER NOT NULL,
            alert_id TEXT NOT NULL,
            first_seen REAL NOT NULL,
            read_at REAL,
            dismissed_at REAL,
            pushed_at REAL,
            PRIMARY KEY (user_id, alert_id)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS push_subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            endpoint TEXT NOT NULL UNIQUE,
            p256dh TEXT NOT NULL,
            auth TEXT NOT NULL,
            language TEXT,
            timezone TEXT,
            created_at REAL NOT NULL
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS site_values (
            name TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at REAL NOT NULL DEFAULT 0
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS phone_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            key_hash TEXT NOT NULL UNIQUE,
            timezone TEXT,
            account_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            last_message_at REAL,
            last_result TEXT
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS phone_payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            record_id INTEGER NOT NULL,
            amount DOUBLE PRECISION NOT NULL,
            reference TEXT,
            channel TEXT NOT NULL,
            message_hash TEXT NOT NULL,
            received_at REAL NOT NULL
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS net_worth_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            net_worth REAL NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            UNIQUE(user_id, date)
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS revoked_sessions (
            session_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            expires_at TEXT NOT NULL
        )
        """)

        # SQLite Migrations & Indexes
        execute_migrations_sqlite(c, conn)

    conn.commit()
    conn.close()
    logger.info("Database initialized successfully")

def execute_migrations_postgres(c, conn):
    """PostgreSQL specific migrations and index creation"""
    try:
        # Prevent parallel migrations from multiple workers causing deadlocks
        # pg_advisory_xact_lock will wait for the lock and release it on transaction end
        c.execute("SELECT pg_advisory_xact_lock(1572)")
        print("Acquired PostgreSQL migration lock...")
    except Exception as e:
        print(f"Could not acquire advisory lock: {e}")

    print("Creating database indexes for PostgreSQL...")
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_expenses_user_id ON expenses(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_expenses_user_date ON expenses(user_id, date DESC)",
        "CREATE INDEX IF NOT EXISTS idx_expenses_category ON expenses(category)",
        "CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses(date DESC)",
        "CREATE INDEX IF NOT EXISTS idx_expenses_user_cat_date ON expenses(user_id, category, date DESC)",
        "CREATE INDEX IF NOT EXISTS idx_budget_user_id ON budgets(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_insurance_user_id ON insurances(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_insurance_user_status ON insurances(user_id, status)",
        "CREATE INDEX IF NOT EXISTS idx_savings_user_id ON savings(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_savings_user_date ON savings(user_id, date DESC)",
        "CREATE INDEX IF NOT EXISTS idx_savings_goal_user_id ON savings_goals(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_chat_history_user_id ON chat_history(user_id, created_at DESC)",
        "CREATE INDEX IF NOT EXISTS idx_todos_user_id ON todos(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_todos_user_status ON todos(user_id, status)",
        "CREATE INDEX IF NOT EXISTS idx_todos_due_date ON todos(due_date)",
        "CREATE INDEX IF NOT EXISTS idx_loans_user_id ON loans(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_loans_user_status ON loans(user_id, status)",
        "CREATE INDEX IF NOT EXISTS idx_emis_user_id ON emis(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)",
        "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)",
        "CREATE INDEX IF NOT EXISTS idx_recurring_expenses_user_id ON recurring_expenses(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_recurring_expenses_next_due ON recurring_expenses(next_due_date)",
        "CREATE INDEX IF NOT EXISTS idx_recurring_expenses_active ON recurring_expenses(is_active)",
        "CREATE INDEX IF NOT EXISTS idx_budget_goals_user_id ON budget_goals(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_budget_goals_deadline ON budget_goals(deadline)",
        "CREATE INDEX IF NOT EXISTS idx_budget_goals_completed ON budget_goals(status)",
        "CREATE INDEX IF NOT EXISTS idx_user_badges_user_id ON user_badges(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_investments_user_id ON investments(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_accounts_user_id ON accounts(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_incomes_user_id ON incomes(user_id)",
    ]
    
    for index_sql in indexes:
        try:
            c.execute(index_sql)
        except Exception as e:
            conn.rollback()
            print(f"Index creation note (skipped): {e}")
    
    print("PostgreSQL indexes created successfully")

    # Column migrations
    try:
        c.execute("SELECT column_name FROM information_schema.columns WHERE table_name='users'")
        columns = [row[0] for row in c.fetchall()]
        
        migrations = [
            ('full_name', "ALTER TABLE users ADD COLUMN full_name TEXT"),
            ('age', "ALTER TABLE users ADD COLUMN age INTEGER"),
            ('occupation', "ALTER TABLE users ADD COLUMN occupation TEXT"),
            ('monthly_income', "ALTER TABLE users ADD COLUMN monthly_income DOUBLE PRECISION DEFAULT 0"),
            ('gemini_api_key', "ALTER TABLE users ADD COLUMN gemini_api_key TEXT"),
            ('profile_created', "ALTER TABLE users ADD COLUMN profile_created TIMESTAMP DEFAULT CURRENT_TIMESTAMP"),
            ('currency', "ALTER TABLE users ADD COLUMN currency TEXT DEFAULT 'INR'"),
            ('date_format', "ALTER TABLE users ADD COLUMN date_format TEXT DEFAULT 'MM/DD/YYYY'"),
            ('number_format', "ALTER TABLE users ADD COLUMN number_format TEXT DEFAULT 'auto'"),
            ('timezone', "ALTER TABLE users ADD COLUMN timezone TEXT DEFAULT 'UTC'"),
            ('notifications_enabled', "ALTER TABLE users ADD COLUMN notifications_enabled INTEGER DEFAULT 1"),
            ('budget_alerts', "ALTER TABLE users ADD COLUMN budget_alerts INTEGER DEFAULT 1"),
            ('budget_threshold', "ALTER TABLE users ADD COLUMN budget_threshold INTEGER DEFAULT 80"),
            ('email_notifications', "ALTER TABLE users ADD COLUMN email_notifications INTEGER DEFAULT 1"),
            ('fiscal_year_start', "ALTER TABLE users ADD COLUMN fiscal_year_start INTEGER DEFAULT 1"),
            ('week_start_day', "ALTER TABLE users ADD COLUMN week_start_day TEXT DEFAULT 'Sunday'"),
            ('default_budget_period', "ALTER TABLE users ADD COLUMN default_budget_period TEXT DEFAULT 'monthly'"),
            ('auto_logout_minutes', "ALTER TABLE users ADD COLUMN auto_logout_minutes INTEGER DEFAULT 30"),
            ('ai_response_language', "ALTER TABLE users ADD COLUMN ai_response_language TEXT DEFAULT 'english'"),
            ('ai_chat_history_days', "ALTER TABLE users ADD COLUMN ai_chat_history_days INTEGER DEFAULT 30"),
            ('ai_suggestions_enabled', "ALTER TABLE users ADD COLUMN ai_suggestions_enabled INTEGER DEFAULT 1"),
            ('default_page', "ALTER TABLE users ADD COLUMN default_page TEXT DEFAULT 'dashboard'"),
            ('chart_type', "ALTER TABLE users ADD COLUMN chart_type TEXT DEFAULT 'bar'"),
            ('items_per_page', "ALTER TABLE users ADD COLUMN items_per_page INTEGER DEFAULT 10"),
            ('compact_view', "ALTER TABLE users ADD COLUMN compact_view INTEGER DEFAULT 0"),
            ('default_payment_method', "ALTER TABLE users ADD COLUMN default_payment_method TEXT DEFAULT 'cash'"),
            ('require_notes', "ALTER TABLE users ADD COLUMN require_notes INTEGER DEFAULT 0"),
            ('default_category', "ALTER TABLE users ADD COLUMN default_category TEXT DEFAULT 'Other'"),
            ('font_size', "ALTER TABLE users ADD COLUMN font_size TEXT DEFAULT 'medium'"),
            ('high_contrast', "ALTER TABLE users ADD COLUMN high_contrast INTEGER DEFAULT 0"),
            ('reduce_animations', "ALTER TABLE users ADD COLUMN reduce_animations INTEGER DEFAULT 0"),
            ('private_mode', "ALTER TABLE users ADD COLUMN private_mode INTEGER DEFAULT 0"),
            ('base_currency', "ALTER TABLE users ADD COLUMN base_currency TEXT DEFAULT 'INR'"),
            ('email_verified', "ALTER TABLE users ADD COLUMN email_verified BOOLEAN DEFAULT FALSE"),
            ('verification_token', "ALTER TABLE users ADD COLUMN verification_token TEXT"),
            ('verification_token_expires', "ALTER TABLE users ADD COLUMN verification_token_expires TIMESTAMP"),
            ('reset_token', "ALTER TABLE users ADD COLUMN reset_token TEXT"),
            ('reset_token_expires', "ALTER TABLE users ADD COLUMN reset_token_expires TIMESTAMP"),
            ('profile_pic', "ALTER TABLE users ADD COLUMN profile_pic TEXT"),
            ('totp_secret', "ALTER TABLE users ADD COLUMN totp_secret TEXT"),
            ('is_2fa_enabled', "ALTER TABLE users ADD COLUMN is_2fa_enabled INTEGER DEFAULT 0"),
            ('smart_alerts', "ALTER TABLE users ADD COLUMN smart_alerts INTEGER DEFAULT 1"),
            ('bill_reminder_days', "ALTER TABLE users ADD COLUMN bill_reminder_days INTEGER DEFAULT 7")
        ]
        
        for column_name, migration_sql in migrations:
            if column_name not in columns:
                try:
                    c.execute(migration_sql)
                    conn.commit()
                except Exception as e:
                    conn.rollback()
                    if "already exists" in str(e).lower():
                        pass # Ignore if column already exists
                    else:
                        print(f"Migration error for {column_name}: {e}")
    except Exception as e:
        print(f"PostgreSQL migration check error: {e}")

    # workspace_members migrations
    try:
        c.execute("SELECT column_name FROM information_schema.columns WHERE table_name='workspace_members'")
        wm_columns = [row[0] for row in c.fetchall()]
        
        if 'status' not in wm_columns:
            try:
                c.execute("ALTER TABLE workspace_members ADD COLUMN status TEXT DEFAULT 'accepted'")
                conn.commit()
                print("Added 'status' column to workspace_members")
            except Exception as e:
                conn.rollback()
                if "already exists" not in str(e).lower():
                    print(f"Migration error for workspace_members.status: {e}")
        
        if 'invited_by' not in wm_columns:
            try:
                c.execute("ALTER TABLE workspace_members ADD COLUMN invited_by INTEGER")
                conn.commit()
                print("Added 'invited_by' column to workspace_members")
            except Exception as e:
                conn.rollback()
                if "already exists" not in str(e).lower():
                    print(f"Migration error for workspace_members.invited_by: {e}")
    except Exception as e:
        print(f"workspace_members migration check error: {e}")

    # Comprehensive table migrations for production PostgreSQL
    tables_to_migrate = {
        'expenses': [
            ('workspace_id', "INTEGER"),
            ('day_of_week', "TEXT"),
            ('is_essential', "BOOLEAN DEFAULT FALSE"),
            ('payment_method', "TEXT DEFAULT 'Cash'"),
            ('is_tax_deductible', "BOOLEAN DEFAULT FALSE"),
            ('account_id', "INTEGER")
        ],
        'insurances': [
            ('workspace_id', "INTEGER"),
            ('status', "TEXT DEFAULT 'active'")
        ],
        'savings': [
            ('workspace_id', "INTEGER"),
            ('account_id', "INTEGER")
        ],
        'loans': [
            ('workspace_id', "INTEGER"),
            ('repaid_amount', "DOUBLE PRECISION DEFAULT 0")
        ],
        'budgets': [
            ('workspace_id', "INTEGER")
        ],
        'budget_goals': [
            ('workspace_id', "INTEGER"),
            ('emoji', "TEXT DEFAULT '💰'"),
            ('color', "TEXT DEFAULT '#4f46e5'"),
            ('category', "TEXT"),
            ('deadline', "DATE"),
            ('description', "TEXT"),
            ('priority', "TEXT DEFAULT 'medium'"),
            ('status', "TEXT DEFAULT 'active'"),
            ('completed_at', "TIMESTAMP")
        ],
        'category_budgets': [
            ('workspace_id', "INTEGER")
        ],
        'recurring_expenses': [
            ('workspace_id', "INTEGER"),
            ('is_active', "BOOLEAN DEFAULT TRUE"),
            ('account_id', "INTEGER")
        ],
        'emis': [
            ('workspace_id', "INTEGER"),
            ('account_id', "INTEGER"),
            ('due_day', "INTEGER")
        ],
        'users': [
            ('notifications_enabled', "BOOLEAN DEFAULT TRUE"),
            ('budget_alerts', "BOOLEAN DEFAULT TRUE"),
            ('email_notifications', "BOOLEAN DEFAULT TRUE"),
            ('ai_suggestions_enabled', "BOOLEAN DEFAULT TRUE"),
            ('compact_view', "BOOLEAN DEFAULT FALSE"),
            ('require_notes', "BOOLEAN DEFAULT FALSE"),
            ('high_contrast', "BOOLEAN DEFAULT FALSE"),
            ('reduce_animations', "BOOLEAN DEFAULT FALSE"),
            ('is_2fa_enabled', "BOOLEAN DEFAULT FALSE"),
            ('smart_alerts', "BOOLEAN DEFAULT TRUE"),
            ('bill_reminder_days', "INTEGER DEFAULT 7"),
            ('google_id', "TEXT"),
            ('token_version', "INTEGER DEFAULT 0"),
            ('owner_confirmed', "BOOLEAN DEFAULT FALSE"),
            ('backup_codes', "TEXT")
        ],
        'expense_splits': [
            ('paid_at', "TIMESTAMP"),
            ('money_back', "TEXT")
        ],
        'notifications': [
            ('is_read', "BOOLEAN DEFAULT FALSE")
        ]
    }

    for table_name, cols in tables_to_migrate.items():
        try:
            # Check if table exists first (though they should)
            c.execute(f"SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = '{table_name}')")
            if not c.fetchone()[0]:
                continue
                
            c.execute(f"SELECT column_name FROM information_schema.columns WHERE table_name='{table_name}'")
            existing_cols = [row[0] for row in c.fetchall()]
            
            for col_name, col_type in cols:
                if col_name not in existing_cols:
                    try:
                        c.execute(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}")
                        conn.commit()
                        print(f"Added '{col_name}' column to {table_name}")
                    except Exception as e:
                        conn.rollback()
                        if "already exists" not in str(e).lower():
                            print(f"Migration error for {table_name}.{col_name}: {e}")
        except Exception as e:
            print(f"Migration check error for {table_name}: {e}")

    # Type conversions for existing columns (INTEGER -> BOOLEAN)
    # Includes all boolean columns that might have been created as INTEGER previously
    type_conversions = [
        ('recurring_expenses', 'is_active', 'TRUE'),
        ('expense_splits', 'is_settled', 'FALSE'),
        ('notifications', 'is_read', 'FALSE'),
        ('expenses', 'is_recurring', 'FALSE'),
        ('users', 'notifications_enabled', 'TRUE'),
        ('users', 'budget_alerts', 'TRUE'),
        ('users', 'email_notifications', 'TRUE'),
        ('users', 'ai_suggestions_enabled', 'TRUE'),
        ('users', 'require_notes', 'FALSE'),
        ('users', 'compact_view', 'FALSE'),
        ('users', 'is_2fa_enabled', 'FALSE'),
        ('users', 'high_contrast', 'FALSE'),
        ('users', 'reduce_animations', 'FALSE'),
        ('workspace_members', 'is_owner', 'FALSE'),
        ('expenses', 'is_essential', 'FALSE'),
        ('expenses', 'is_tax_deductible', 'FALSE')
    ]
    
    for table_name, col_name, default_val in type_conversions:
        try:
            # Check current data type
            c.execute(f"""
                SELECT data_type FROM information_schema.columns 
                WHERE table_name = '{table_name}' AND column_name = '{col_name}'
            """)
            res = c.fetchone()
            if res and res[0].lower() in ('integer', 'int'):
                print(f"Converting {table_name}.{col_name} from INTEGER to BOOLEAN...")
                try:
                    # 1. Try to drop default (might fail if none exists, which is fine)
                    c.execute(f"ALTER TABLE {table_name} ALTER COLUMN {col_name} DROP DEFAULT")
                except:
                    pass
                
                # 2. Convert type using explicit cast
                c.execute(f"ALTER TABLE {table_name} ALTER COLUMN {col_name} TYPE BOOLEAN USING ({col_name}::BOOLEAN)")
                
                # 3. Restore the correct boolean default constraint
                c.execute(f"ALTER TABLE {table_name} ALTER COLUMN {col_name} SET DEFAULT {default_val}")
                conn.commit()
                print(f"Successfully converted {table_name}.{col_name} to BOOLEAN")
        except Exception as e:
            conn.rollback()
            print(f"Error converting {table_name}.{col_name}: {e}")

    widen_amounts(c, conn)
    try:
        c.execute("ALTER TABLE users ALTER COLUMN number_format SET DEFAULT 'auto'")
        follow_currency_format(c, conn)
    except Exception as e:
        conn.rollback()
        print(f"Number format migration error: {e}")

def widen_amounts(c, conn):
    """
    Amounts used to be REAL, which PostgreSQL keeps with about 7 digits: 1234567.89 was saved as 1234567.88.
    Prices per share, quantities and rates can have more than two decimals, so they keep every digit they have.
    """
    exact = ('quantity', 'purchase_price', 'current_price', 'interest_rate', 'rate', 'confidence')
    c.execute("""
        SELECT c.table_name, array_agg(c.column_name::text) FROM information_schema.columns c
        JOIN information_schema.tables t ON t.table_name = c.table_name AND t.table_schema = c.table_schema
        WHERE c.table_schema = current_schema() AND t.table_type = 'BASE TABLE' AND c.data_type = 'real'
        GROUP BY c.table_name ORDER BY c.table_name
    """)
    for table, columns in c.fetchall():
        changes = ', '.join(
            f'ALTER COLUMN "{column}" TYPE DOUBLE PRECISION USING ' +
            (f'"{column}"::text::double precision' if column in exact
             else f'round("{column}"::double precision::numeric, 2)::double precision')
            for column in columns)
        try:
            c.execute(f'ALTER TABLE "{table}" {changes}')
            conn.commit()
            print(f"Amounts in {table} now keep every digit")
        except Exception as e:
            conn.rollback()
            print(f"Could not widen the amounts in {table}: {e}")

def follow_currency_format(c, conn):
    """Once: 1,000.00 was everyone's number format, chosen or not. Now numbers follow the currency until another one is chosen."""
    c.execute("SELECT 1 FROM site_values WHERE name = 'automatic_number_format'")
    if c.fetchone():
        return
    c.execute("UPDATE users SET number_format = 'auto' WHERE number_format = '1,000.00' OR number_format IS NULL")
    c.execute("INSERT INTO site_values (name, value) VALUES ('automatic_number_format', 'done')")
    conn.commit()

def execute_migrations_sqlite(c, conn):
    """SQLite specific migrations and index creation"""
    
    # SQLite Column Migrations
    sqlite_migrations = [
        ("ALTER TABLE users ADD COLUMN smart_alerts INTEGER DEFAULT 1", "smart_alerts"),
        ("ALTER TABLE users ADD COLUMN bill_reminder_days INTEGER DEFAULT 7", "bill_reminder_days"),
        ("ALTER TABLE budget_goals ADD COLUMN category TEXT", "category"),
        ("ALTER TABLE budget_goals ADD COLUMN description TEXT", "description"),
        ("ALTER TABLE budget_goals ADD COLUMN priority TEXT DEFAULT 'medium'", "priority"),
        ("ALTER TABLE budget_goals ADD COLUMN status TEXT DEFAULT 'active'", "status"),
        ("ALTER TABLE budget_goals ADD COLUMN completed_at TEXT", "completed_at"),
        ("ALTER TABLE users ADD COLUMN google_id TEXT", "google_id"),
        ("ALTER TABLE users ADD COLUMN token_version INTEGER DEFAULT 0", "token_version"),
        ("ALTER TABLE users ADD COLUMN owner_confirmed INTEGER DEFAULT 0", "owner_confirmed"),
        ("ALTER TABLE users ADD COLUMN backup_codes TEXT", "backup_codes"),
        ("ALTER TABLE expense_splits ADD COLUMN paid_at TIMESTAMP", "paid_at"),
        ("ALTER TABLE expense_splits ADD COLUMN money_back TEXT", "money_back"),
        ("ALTER TABLE loans ADD COLUMN repaid_amount DOUBLE PRECISION DEFAULT 0", "repaid_amount"),
        ("ALTER TABLE emis ADD COLUMN due_day INTEGER", "due_day"),
        ("ALTER TABLE expenses ADD COLUMN account_id INTEGER", "account_id"),
        ("ALTER TABLE recurring_expenses ADD COLUMN account_id INTEGER", "account_id"),
        ("ALTER TABLE emis ADD COLUMN account_id INTEGER", "account_id"),
        ("ALTER TABLE savings ADD COLUMN account_id INTEGER", "account_id")
    ]
    
    for sql_stmt, col_name in sqlite_migrations:
        try:
            c.execute(sql_stmt)
            conn.commit()
            print(f"Added '{col_name}' column to users in SQLite")
        except Exception as e:
            conn.rollback()
            if "duplicate column" not in str(e).lower() and "already exists" not in str(e).lower():
                print(f"SQLite migration error for {col_name}: {e}")

    print("Creating database indexes for SQLite...")
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_expenses_user_id ON expenses(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_expenses_category ON expenses(category)",
        "CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses(date DESC)",
        "CREATE INDEX IF NOT EXISTS idx_budget_user_id ON budgets(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_insurance_user_id ON insurances(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_insurance_status ON insurances(status)",
        "CREATE INDEX IF NOT EXISTS idx_savings_user_id ON savings(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_savings_date ON savings(date DESC)",
        "CREATE INDEX IF NOT EXISTS idx_savings_goal_user_id ON savings_goals(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_todos_user_id ON todos(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_todos_status ON todos(status)",
        "CREATE INDEX IF NOT EXISTS idx_todos_due_date ON todos(due_date)",
        "CREATE INDEX IF NOT EXISTS idx_loans_user_id ON loans(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_loans_status ON loans(status)",
        "CREATE INDEX IF NOT EXISTS idx_emis_user_id ON emis(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_category_budgets_user_id ON category_budgets(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_category_budgets_category ON category_budgets(category)",
        "CREATE INDEX IF NOT EXISTS idx_notifications_user_id ON notifications(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_notifications_is_read ON notifications(is_read)",
        "CREATE INDEX IF NOT EXISTS idx_notifications_created_at ON notifications(created_at DESC)",
        "CREATE INDEX IF NOT EXISTS idx_expense_predictions_user_id ON expense_predictions(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_expense_predictions_category ON expense_predictions(category)",
        "CREATE INDEX IF NOT EXISTS idx_recurring_expenses_user_id ON recurring_expenses(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_recurring_expenses_next_due ON recurring_expenses(next_due_date)",
        "CREATE INDEX IF NOT EXISTS idx_recurring_expenses_active ON recurring_expenses(is_active)",
        "CREATE INDEX IF NOT EXISTS idx_budget_goals_user_id ON budget_goals(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_budget_goals_deadline ON budget_goals(deadline)",
        "CREATE INDEX IF NOT EXISTS idx_budget_goals_completed ON budget_goals(status)",
        "CREATE INDEX IF NOT EXISTS idx_user_badges_user_id ON user_badges(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_investments_user_id ON investments(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_accounts_user_id ON accounts(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_incomes_user_id ON incomes(user_id)",
    ]
    
    for index_sql in indexes:
        try:
            c.execute(index_sql)
        except Exception as e:
            print(f"Index creation note: {e}")
    
    follow_currency_format(c, conn)
    print("SQLite indexes created successfully")

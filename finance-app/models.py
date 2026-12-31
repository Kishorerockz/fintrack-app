"""
Database models using SQLAlchemy ORM
This provides a cleaner, more secure way to interact with the database
"""

from app_extensions import db, bcrypt
from datetime import datetime

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(20), unique=True, nullable=False, index=True)
    email = db.Column(db.String(100), unique=True, nullable=False, index=True)
    password = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(100))
    age = db.Column(db.Integer)
    occupation = db.Column(db.String(100))
    monthly_income = db.Column(db.Float, default=0)

    def set_password(self, password):
        self.password = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password):
        return bcrypt.check_password_hash(self.password, password)

    gemini_api_key = db.Column(db.String(255))
    profile_created = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    
    # Preferences
    currency = db.Column(db.String(10), default='INR')
    date_format = db.Column(db.String(20), default='MM/DD/YYYY')
    number_format = db.Column(db.String(20), default='1,000.00')
    timezone = db.Column(db.String(50), default='UTC')
    notifications_enabled = db.Column(db.Integer, default=1)
    budget_alerts = db.Column(db.Integer, default=1)
    budget_threshold = db.Column(db.Integer, default=80)
    email_notifications = db.Column(db.Integer, default=1)
    fiscal_year_start = db.Column(db.Integer, default=1)
    week_start_day = db.Column(db.String(20), default='Sunday')
    default_budget_period = db.Column(db.String(20), default='monthly')
    auto_logout_minutes = db.Column(db.Integer, default=30)
    
    # AI Settings
    ai_response_language = db.Column(db.String(20), default='english')
    ai_chat_history_days = db.Column(db.Integer, default=30)
    ai_suggestions_enabled = db.Column(db.Integer, default=1)
    
    # Display preferences
    default_page = db.Column(db.String(50), default='dashboard')
    chart_type = db.Column(db.String(20), default='bar')
    items_per_page = db.Column(db.Integer, default=10)
    compact_view = db.Column(db.Integer, default=0)
    
    # Expense tracking preferences
    default_payment_method = db.Column(db.String(20), default='cash')
    require_notes = db.Column(db.Integer, default=0)
    default_category = db.Column(db.String(50), default='Other')
    
    # Accessibility
    font_size = db.Column(db.String(20), default='medium')
    high_contrast = db.Column(db.Integer, default=0)
    reduce_animations = db.Column(db.Integer, default=0)
    
    # Relationships
    accounts = db.relationship('Account', backref='user', lazy=True, cascade='all, delete-orphan')
    incomes = db.relationship('Income', backref='user', lazy=True, cascade='all, delete-orphan')
    expenses = db.relationship('Expense', backref='user', lazy=True, cascade='all, delete-orphan')
    budgets = db.relationship('Budget', backref='user', lazy=True, cascade='all, delete-orphan')
    category_budgets = db.relationship('CategoryBudget', backref='user', lazy=True, cascade='all, delete-orphan')
    notifications = db.relationship('Notification', backref='user', lazy=True, cascade='all, delete-orphan')
    expense_predictions = db.relationship('ExpensePrediction', backref='user', lazy=True, cascade='all, delete-orphan')
    insurance_policies = db.relationship('Insurance', backref='user', lazy=True, cascade='all, delete-orphan')
    savings = db.relationship('Saving', backref='user', lazy=True, cascade='all, delete-orphan')
    todos = db.relationship('Todo', backref='user', lazy=True, cascade='all, delete-orphan')
    loans = db.relationship('Loan', backref='user', lazy=True, cascade='all, delete-orphan')
    emis = db.relationship('EMI', backref='user', lazy=True, cascade='all, delete-orphan')
    
    def to_dict(self):
        """Convert user to dictionary (excluding password)"""
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'full_name': self.full_name,
            'age': self.age,
            'occupation': self.occupation,
            'monthly_income': self.monthly_income
        }


class Account(db.Model):
    __tablename__ = 'accounts'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(50), default='Bank Account') # Bank Account, Credit Card, Wallet, Cash, etc.
    balance = db.Column(db.Float, default=0.0)
    currency = db.Column(db.String(10), default='INR')
    is_default = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    
    # Relationships to track transactions linked to this account
    incomes = db.relationship('Income', backref='account', lazy=True)
    expenses = db.relationship('Expense', backref='account', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'name': self.name,
            'type': self.type,
            'balance': self.balance,
            'currency': self.currency,
            'is_default': self.is_default,
            'created_at': self.created_at
        }


class Income(db.Model):
    __tablename__ = 'incomes'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    amount = db.Column(db.Float, nullable=False)
    source = db.Column(db.String(100), nullable=False) # Salary, Freelance, Gift, Investment, etc.
    date = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    note = db.Column(db.String(500))
    account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'amount': self.amount,
            'source': self.source,
            'date': self.date,
            'note': self.note,
            'account_id': self.account_id
        }


class Expense(db.Model):
    __tablename__ = 'expenses'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    amount = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(50), nullable=False, index=True)
    note = db.Column(db.String(500))
    date = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    day_of_week = db.Column(db.String(20))
    is_essential = db.Column(db.Integer, default=0)
    payment_method = db.Column(db.String(50), default='Cash')
    is_tax_deductible = db.Column(db.Integer, default=0)
    workspace_id = db.Column(db.Integer, db.ForeignKey('workspaces.id'), nullable=True)
    account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=True) # Link to Account
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'amount': self.amount,
            'category': self.category,
            'note': self.note,
            'date': self.date,
            'day_of_week': self.day_of_week,
            'is_essential': self.is_essential,
            'payment_method': self.payment_method,
            'is_tax_deductible': self.is_tax_deductible,
            'workspace_id': self.workspace_id,
            'account_id': self.account_id
        }


class Budget(db.Model):
    __tablename__ = 'budgets'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    amount = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'amount': self.amount,
            'created_at': self.created_at
        }


class CategoryBudget(db.Model):
    __tablename__ = 'category_budgets'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    category = db.Column(db.String(50), nullable=False, index=True)
    amount = db.Column(db.Float, nullable=False)
    period = db.Column(db.String(20), default='monthly')  # monthly, weekly, yearly
    created_at = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    updated_at = db.Column(db.String(50), default=lambda: datetime.now().isoformat(), onupdate=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'category': self.category,
            'amount': self.amount,
            'period': self.period,
            'created_at': self.created_at,
            'updated_at': self.updated_at
        }


class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(50))  # budget_alert, spending_alert, savings_reminder, etc.
    priority = db.Column(db.String(20), default='medium')  # low, medium, high
    is_read = db.Column(db.Boolean, default=False)
    action_url = db.Column(db.String(200))  # Optional URL for action button
    action_label = db.Column(db.String(100))  # Optional label for action button
    created_at = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'title': self.title,
            'message': self.message,
            'type': self.type,
            'priority': self.priority,
            'is_read': self.is_read,
            'action_url': self.action_url,
            'action_label': self.action_label,
            'created_at': self.created_at
        }


class ExpensePrediction(db.Model):
    __tablename__ = 'expense_predictions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    category = db.Column(db.String(50), nullable=False)
    predicted_amount = db.Column(db.Float, nullable=False)
    confidence = db.Column(db.Float, default=0.0)  # 0-100
    period = db.Column(db.String(20), default='next_month')
    created_at = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'category': self.category,
            'predicted_amount': self.predicted_amount,
            'confidence': self.confidence,
            'period': self.period,
            'created_at': self.created_at
        }


class BlacklistedToken(db.Model):
    __tablename__ = 'blacklisted_tokens'

    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(36), nullable=False, unique=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Insurance(db.Model):
    __tablename__ = 'insurances'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    type = db.Column(db.String(50), nullable=False)
    company = db.Column(db.String(100))
    premium_amount = db.Column(db.Float)
    frequency = db.Column(db.String(20))
    due_date = db.Column(db.String(50))
    status = db.Column(db.String(20), default='active')
    provider = db.Column(db.String(100))
    is_essential = db.Column(db.Boolean, default=False)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'type': self.type,
            'company': self.company,
            'premium_amount': self.premium_amount,
            'frequency': self.frequency,
            'due_date': self.due_date,
            'status': self.status,
            'provider': self.provider,
            'is_essential': self.is_essential
        }


class Saving(db.Model):
    __tablename__ = 'savings'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    amount = db.Column(db.Float, nullable=False)
    date = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    note = db.Column(db.String(500))
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'amount': self.amount,
            'date': self.date,
            'note': self.note
        }


class SavingsGoal(db.Model):
    __tablename__ = 'savings_goals'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    target_amount = db.Column(db.Float, nullable=False)
    current_amount = db.Column(db.Float, default=0)
    deadline = db.Column(db.String(50))
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'target_amount': self.target_amount,
            'current_amount': self.current_amount,
            'deadline': self.deadline
        }


class Todo(db.Model):
    __tablename__ = 'todos'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(50))
    priority = db.Column(db.String(20), default='medium')
    due_date = db.Column(db.String(50))
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'title': self.title,
            'description': self.description,
            'category': self.category,
            'priority': self.priority,
            'due_date': self.due_date,
            'status': self.status,
            'created_at': self.created_at
        }


class Loan(db.Model):
    __tablename__ = 'loans'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    type = db.Column(db.String(50), nullable=False)
    entity_name = db.Column(db.String(100))
    principal_amount = db.Column(db.Float, nullable=False)
    interest_rate = db.Column(db.Float)
    duration = db.Column(db.Integer)
    start_date = db.Column(db.String(50))
    status = db.Column(db.String(20), default='Active')
    created_at = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    emi_amount = db.Column(db.Float, default=0)
    next_emi_date = db.Column(db.String(50))
    loan_type = db.Column(db.String(50))
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'type': self.type,
            'entity_name': self.entity_name,
            'principal_amount': self.principal_amount,
            'interest_rate': self.interest_rate,
            'duration': self.duration,
            'start_date': self.start_date,
            'status': self.status,
            'created_at': self.created_at,
            'emi_amount': self.emi_amount,
            'next_emi_date': self.next_emi_date,
            'loan_type': self.loan_type
        }


class EMI(db.Model):
    __tablename__ = 'emis'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    product_name = db.Column(db.String(100), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    monthly_installment = db.Column(db.Float, nullable=False)
    remaining_tenure = db.Column(db.Integer)
    next_due_date = db.Column(db.String(50))
    created_at = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'product_name': self.product_name,
            'total_amount': self.total_amount,
            'monthly_installment': self.monthly_installment,
            'remaining_tenure': self.remaining_tenure,
            'next_due_date': self.next_due_date,
            'created_at': self.created_at
        }


class Workspace(db.Model):
    __tablename__ = 'workspaces'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    
    members = db.relationship('WorkspaceMember', backref='workspace', lazy=True, cascade='all, delete-orphan')
    expenses = db.relationship('Expense', backref='workspace', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'owner_id': self.owner_id,
            'created_at': self.created_at
        }


class WorkspaceMember(db.Model):
    __tablename__ = 'workspace_members'
    
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey('workspaces.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    role = db.Column(db.String(20), default='member') # owner, member, viewer
    joined_at = db.Column(db.String(50), default=lambda: datetime.now().isoformat())
    
    __table_args__ = (db.UniqueConstraint('workspace_id', 'user_id', name='_workspace_user_uc'),)

    def to_dict(self):
        return {
            'id': self.id,
            'workspace_id': self.workspace_id,
            'user_id': self.user_id,
            'role': self.role,
            'joined_at': self.joined_at
        }

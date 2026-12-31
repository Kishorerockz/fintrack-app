from models import User, Expense
from app_extensions import db
import uuid

def test_user_creation(app):
    with app.app_context():
        uid = uuid.uuid4().hex
        user = User(username=f"testuser_{uid}", email=f"test_{uid}@example.com")
        user.set_password("password123")
        db.session.add(user)
        db.session.commit()

        assert user.id is not None
        assert user.check_password("password123")
        assert not user.check_password("wrongpassword")

def test_expense_creation(app):
    with app.app_context():
        # Create a user first
        uid = uuid.uuid4().hex
        user = User(username=f"expenseuser_{uid}", email=f"expense_{uid}@example.com")
        user.set_password("password123")
        db.session.add(user)
        db.session.commit()

        # Create an expense
        expense = Expense(
            user_id=user.id,
            amount=50.0,
            category="Food",
            note="Lunch",
            date="2023-10-27"
        )
        db.session.add(expense)
        db.session.commit()

        assert expense.id is not None
        assert expense.user_id == user.id
        assert expense.amount == 50.0

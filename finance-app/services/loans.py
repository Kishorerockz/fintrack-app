"""What is still to be paid on a loan: the amount, plus simple yearly interest for its months, minus what was repaid"""

# The same sum as loan_left(), for queries that add up many loans
LOAN_LEFT = """(CASE WHEN principal_amount * (1 + COALESCE(interest_rate, 0) * COALESCE(duration, 0) / 1200.0) > COALESCE(repaid_amount, 0)
    THEN principal_amount * (1 + COALESCE(interest_rate, 0) * COALESCE(duration, 0) / 1200.0) - COALESCE(repaid_amount, 0) ELSE 0 END)"""


def loan_total(loan):
    """The amount with its interest"""
    return round((loan['principal_amount'] or 0) * (1 + (loan['interest_rate'] or 0) * (loan['duration'] or 0) / 1200), 2)


def loan_left(loan):
    return max(0, round(loan_total(loan) - (loan['repaid_amount'] or 0), 2))

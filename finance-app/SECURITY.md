# Security in FinTrack

## Logging in
- The website uses JSON Web Tokens: a short-lived access token and a longer-lived refresh token.
- The website keeps them in `localStorage` or `sessionStorage`.
- Logging out ends that login. Changing or resetting a password ends every other login.
- Passwords are stored as bcrypt hashes. Login attempts are limited per visitor. Two-factor login is available.

## Stored secrets
- Users' Gemini keys are encrypted in the database (`services/secrets.py`). The key comes from
  `DATA_ENCRYPTION_KEY`, or from `SECRET_KEY` when that is not set. If the one in use changes, saved keys can no longer be
  read and users have to enter them again.
- Other data, such as expenses and balances, is not encrypted by the app. The server can read it.

## Banks
- FinTrack doesn't connect to banks and never asks for a bank login.
- Phone payments come from messages that users forward to a private link. Anyone with that link can add payments.

## AI
- When a user asks a question, it is sent to Google Gemini together with their profile (such as name, age and
  occupation) and a summary of their finances: totals, categories, budgets, debts and recent transactions.
- Chats are saved in the user's account and can be cleared there.

## Requests
- Every query passes values as parameters.
- `services/request_check.py` refuses values of the wrong kind before they reach a page.

## Reporting a problem
Use the contact form on the website. Please do not open a public issue.

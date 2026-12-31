# FinTrack

A personal finance app for everyday money in India. It runs in the browser, installs on phones and computers, and works in English, Tamil and Hindi.

**Live at [getfintrack.tech](https://getfintrack.tech)**

![The FinTrack dashboard](finance-app/src/assets/dashboard.png)

## What it does

- **Expenses and income:** add them by hand, from a photo of a receipt, or from a bank's CSV file.
- **Phone payments:** save UPI and bank payments from the messages you choose to forward from your phone. FinTrack doesn't read your messages itself.
- **Budgets and goals:** a monthly budget, limits for each category, savings and goals.
- **Bills, EMIs and loans:** see what is due next, mark it paid, and record part payments.
- **Accounts and net worth:** balances follow your expenses. Investments are entered by hand.
- **Sharing:** workspaces for a family, flat or trip, with split expenses.
- **AI assistant:** ask Google Gemini about your own numbers. It needs a Gemini key.
- **Notifications:** budget warnings and due bills, on devices where you turn them on.
- **Exports:** CSV and PDF, with ₹12,34,567.00 number style and many other currencies.

FinTrack is an early-stage project. It doesn't connect to banks directly.

## Built with

| Part | Tools |
|---|---|
| Website | React 18, Vite, React Router, React Query, Chart.js, plain CSS |
| Server | Python, Flask, Gunicorn |
| Database | PostgreSQL in production, SQLite on your own computer |
| AI | Google Gemini |
| Tests | Vitest and pytest, run by GitHub Actions on every pull request |

## Run it on your computer

You need Python 3.11 and Node.js 22.

```bash
git clone https://github.com/Kishorerockz/fintrack-app.git
cd fintrack-app/finance-app
```

**1. Start the server**

```bash
python -m venv venv
source venv/bin/activate   # On Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env       # On Windows: copy .env.example .env
```

Replace the example values of `SECRET_KEY` and `JWT_SECRET_KEY` in `.env` with your own. This prints one, so run it twice:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Then start it:

```bash
python app_api.py
```

It runs on `http://localhost:5000` and creates its own SQLite database the first time.

**2. Start the website**, in a second terminal in the same folder

```bash
npm install
npm run dev
```

Open `http://localhost:5173` and sign up.

## Settings

Set these in `finance-app/.env`, or on your host in production.

| Name | What it is for |
|---|---|
| `SECRET_KEY`, `JWT_SECRET_KEY` | Protect logins. Use long random values in production |
| `DATABASE_URL` | A PostgreSQL address. Without it, SQLite is used |
| `DATA_ENCRYPTION_KEY` | Optional. Encrypts users' saved Gemini keys. Without it, `SECRET_KEY` does. If the one in use changes, users have to enter their keys again |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional. The AI assistant and receipt scanner |
| `VITE_GOOGLE_CLIENT_ID` | Optional. Google login. For production, set the same ID in `.env.production`, which the website is built with, and on the server |
| `RESEND_API_KEY` or `BREVO_API_KEY` | Optional. Sends emails, such as password resets |
| `SUPPORT_EMAIL` | Optional. Where contact messages go |
| `ALLOWED_ORIGINS`, `FRONTEND_URL` | The address of your website, in production |

Never commit your `.env` file.

## Tests

In `finance-app`:

```bash
pip install pytest
python -m pytest -q tests
npx vitest run
```

## Where things are

```text
finance-app/
├── app_api.py     The server starts here
├── routes/        The API, one file for each area
├── services/      Database, emails, AI, notifications and calculations
├── tests/         Server tests
└── src/           The website
    ├── pages/
    ├── components/
    ├── hooks/
    ├── i18n/      Tamil and Hindi
    └── test/      Website tests
render.yaml        Settings for hosting on Render
```

## Contributing

Bug reports and pull requests are welcome. Corrections to the Tamil and Hindi texts are especially useful. Please run the tests before you open a pull request.

For security problems, please follow [SECURITY.md](finance-app/SECURITY.md) instead of opening a public issue.

## License

[MIT](LICENSE). Created and maintained by [Kishore S](https://github.com/Kishorerockz).

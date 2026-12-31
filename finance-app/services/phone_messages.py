"""Reads payments out of bank messages (SMS or email) and payment app alerts sent by a user's phone.

Banks word these differently and change them, so this looks for the parts they share (an amount,
a word for the direction, a name after "to", "at" or "from") instead of one pattern per bank.
"""
import re
from datetime import date, datetime, timedelta

MAX_LENGTH = 3000
OLDEST_DAYS = 366

NOT_A_PAYMENT = 'There is no payment in this message'
OWN_TRANSFER = 'This moved money between your own accounts, so it is not spending or income'
SKIPS = [
    (r'\b(?:otp|one[- ]time (?:password|pin))\b(?:\s+(?:is|for|to)\b|\s*:)|\bis\s+(?:your\s+|the\s+)?(?:otp|one[- ]time)',
     'This message is a one-time code'),
    (r'\b(?:declined|failed|unsuccessful|could not be (?:processed|completed)|not (?:been )?(?:processed|completed))\b',
     'This payment did not go through'),
    (r'\brequest(?:ed|ing|s)?\s+(?:for\s+)?(?:money|payment|rs|inr|₹)|\bcollect request|\bhas requested|\bapprove\b.{0,30}\brequest',
     'This is a request for money, not a payment'),
    (r'\bwill be (?:auto[- ]?)?(?:debited|deducted|credited|charged)|\b(?:is|are) due\b|\bdue (?:on|date|by)\b|\bpayment due\b|\bminimum due\b|\bscheduled\b|\bupcoming\b',
     'This payment has not happened yet'),
    (r'\bpayment\b.{0,60}\b(?:received|credited)\b.{0,60}\bcredit card\b|\bcredit card\b.{0,40}\bpayment\b.{0,40}\b(?:received|credited)\b'
     r'|\bcredit card bill\b|^(?!.*\b(?:spent|purchase|txn|swiped)\b).*\b(?:to|towards|for|payment of)\s+'
     r'(?:(?!(?:on|using|via|with|from|at|through|by)\b)[\w.&-]+\s+){0,4}credit card\b',
     'This is a credit card bill payment. The purchases on the card are what count as spending.'),
    (r'\b(?:pre-?approved|apply now|loan offer|lucky|you (?:can|could) win|win up to|get up to|cashback up to|flat \d+% off|coupon)\b'
     r'|\bloan\b.{0,60}\b(?:can|could|may|instant\w*|eligible|offer|approved|in \d+ (?:min|sec|hour)\w*)\b|\b(?:instant|eligible for)\b.{0,60}\bloan\b'
     r'|\b(?:can|could|may) be (?:credited|deposited)\b|\b(?:rs\.?|inr|₹)\s*[\d,]+ off\b|\d% off\b|\bget (?:flat |upto )?(?:rs|inr|₹)',
     'This is an advert'),
    (r'\b(?:mandate|autopay|auto-?pay|standing instruction)\b.{0,60}\b(?:created|set ?up|registered|activated)\b'
     r'|\b(?:created|set ?up|registered|activated)\b.{0,40}\b(?:mandate|autopay|auto-?pay|standing instruction)\b',
     'This payment has not happened yet'),
    (r'\bconverted (?:in)?to (?:an? |\d+ )?(?:easy )?emis?\b', 'This is about a purchase that is already counted'),
    (r'\bcheque\b.*\b(?:returned|bounced|dishono\w*)\b', 'This payment did not go through'),
    (r'\bcredited to (?:the )?(?:beneficiary|payee)\b', "This confirms a transfer that your bank's other message already reported"),
    (r'\bdebited\b(?!.*\b(?:revers|refund)).*\bcredited to (?:your|own)\b|\bself[- ]?transfer\b|\b(?:to|between) (?:your )?own (?:account|a/?c)'
     r'|\b(?:added|loaded) to (?:your )?(?:[\w.]+ ){0,3}wallet\b|\badd(?:ed)? money\b|\bwallet\b.{0,30}\b(?:loaded|topped up|recharged)\b',
     OWN_TRANSFER),
    (r"\b(?:i|we|i've|i have|we've|we have) (?:just |already )?(?:paid|sent|received|transferred)\b|\b(?:send|pay) me\b", NOT_A_PAYMENT),
]

MONEY = re.compile(r'(?:\brs\.?|\binr|₹|\brupees)\s*[:.]?\s*(\d[\d,]*(?:\.\d{1,2})?)', re.I)
BARE_MONEY = re.compile(r'\b(?:debited|credited|deducted)\s+(?:by|for|with)\s+(\d[\d,]*(?:\.\d{1,2})?)', re.I)
BEFORE_BALANCE = re.compile(r'(?:\bbal(?:ance)?\b|\blimit\b|\blmt\b|\bavl\b|\bavail\w*)[^\d₹]{0,25}$', re.I)

OUT = re.compile(r'\b(?:debited|spent|withdrawn|deducted|paid|sent|purchase|transferred|trf to|payment (?:of|to)|txn of|charged)\b', re.I)
IN = re.compile(r'\b(?:credited|received|deposited|refund(?:ed)?|reversed|paid you|sent you|added to your)\b', re.I)

NAME = r'([A-Za-z0-9][^\n;,|()]*?)'
NAME_END = (r'(?=\s*(?:[\n;,|()]|$|\.(?:\s|$|[A-Z])|\b(?:on|via|using|from|through|thru|ref(?:no)?|upi|rrn|utr|txn|successful(?:ly)?|'
            r'credited|debited|avl|avail|bal|at \d|dated?|not you|if not|is success\w*|has been|by upi|with|in your|to your)\b))')
OWN_ACCOUNT = r'(?!(?:your|a/?c|acct|account|bank|the|vpa|you|block|report|know|rs|inr)\b|\d)'
OUT_NAMES = [
    r'\bUPI/(?:P2[AMP]\w?|DR|MERCHANT)?/?\d{9,}/' + r'([^/\n]+?)(?=/|\n|$|\s+not you|\.)',
    r';\s*' + NAME + r'\s+credited\b',
    r'\b(?:to|at|towards|for)\s+vpa\s+([\w.\-]+@[\w.\-]+)',
    r'\b(?:trf|sent|paid|transfer(?:red)?|payment)\s+to\s+' + OWN_ACCOUNT + NAME + NAME_END,
    r'\bto\s+' + OWN_ACCOUNT + NAME + NAME_END,
    r'\bat\s+(?!\d)' + NAME + NAME_END,
    r'\btowards\s+' + NAME + NAME_END,
]
IN_NAMES = [
    r'\bUPI/(?:P2[AMP]\w?|CR)?/?\d{9,}/' + r'([^/\n]+?)(?=/|\n|$|\.)',
    r'^\s*' + r'([A-Za-z][A-Za-z .]*?)\s+(?:has\s+)?(?:paid|sent)\s+you\b',
    r'\b(?:from|by)\s+vpa\s+([\w.\-]+@[\w.\-]+)',
    r'\bfrom\s+' + OWN_ACCOUNT + NAME + NAME_END,
    r'\b(?:trf|transfer)\s+from\s+' + NAME + NAME_END,
    r'\bby\s+' + OWN_ACCOUNT + NAME + NAME_END,
]

DAY = r'(\d{1,2})[-/ .]?([A-Za-z]{3,9}|\d{1,2})[-/ .,]{0,2}(\d{4}|\d{2})'
DATES = re.compile(r'(?<![\w.])' + DAY + r'(?!\d)')
MONTHS = {name: number for number, name in enumerate(
    ('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'), 1)}

# First match wins. A category the user picked for the same shop before comes ahead of these.
CATEGORIES = [
    ('Food', r'swiggy|zomato|restaurant|cafe|coffee|bakery|hotel|dhaba|kitchen|pizza|domino|kfc|mcdonald|starbucks|chai|'
             r'biryani|juice|sweets|instamart|blinkit|zepto|bigbasket|grocer|supermarket|dmart|kirana|milk'),
    ('Transport', r'uber|ola\b|rapido|irctc|railway|metro|redbus|petrol|fuel|indian ?oil|iocl|hpcl|bpcl|fastag|parking|toll|namma yatri'),
    ('Entertainment', r'netflix|hotstar|spotify|prime video|bookmyshow|pvr|inox|cinema|youtube|steam|playstation'),
    ('Bills', r'airtel|jio\b|vodafone|\bvi\b|bsnl|electricity|bescom|tneb|tangedco|water board|gas\b|broadband|recharge|insurance|\blic\b|dth'),
    ('Shopping', r'amazon|flipkart|myntra|ajio|meesho|nykaa|reliance|trends|decathlon|croma|store|mart\b|textiles|fashion'),
    ('Health', r'pharma|medical|hospital|clinic|apollo|medplus|netmeds|1mg|diagnostic|doctor|dental|gym'),
    ('Education', r'school|college|university|academy|udemy|coursera|byju|books?\b|tuition|exam'),
]


class NoPayment(Exception):
    """There is nothing to save. The message says why, for the person."""


def _amount(text):
    for match in MONEY.finditer(text):
        if not BEFORE_BALANCE.search(text[:match.start()]):
            return float(match.group(1).replace(',', ''))
    match = BARE_MONEY.search(text)
    return float(match.group(1).replace(',', '')) if match else None


def _kind(text):
    """'expense' or 'income'. Messages often name both sides, and the first one is the user's."""
    if re.search(r'\b(?:paid|sent)\s+you\b|\b(?:reversed|refunded)\b', text, re.I):
        return 'income'
    money_out, money_in = OUT.search(text), IN.search(text)
    if not money_out and not money_in:
        return None
    if not money_out or (money_in and money_in.start() < money_out.start()):
        return 'income'
    return 'expense'


def _day(text, today):
    """The date in the message. Without a believable one, the payment is from today."""
    text = re.sub(r'\b(\d{4})-(\d{2})-(\d{2})(?!\d)', r'\3-\2-\1', text)
    for day, month, year in DATES.findall(text):
        month = int(month) if month.isdigit() else MONTHS.get(month[:3].lower())
        if not month:
            continue
        try:
            found = date(int(year) + (2000 if len(year) == 2 else 0), month, int(day))
        except ValueError:
            continue
        if today - timedelta(days=OLDEST_DAYS) <= found <= today:
            return found
    return today


def _name(text, kind):
    for pattern in OUT_NAMES if kind == 'expense' else IN_NAMES:
        match = re.search(pattern, text, re.I | re.M)
        name = match and re.sub(r'\s+', ' ', match.group(1)).strip(' .-*:_')
        if name and re.search(r'[A-Za-z]{2}', name):
            return name.title()[:80] if name.isupper() else name[:80]
    if kind == 'expense' and re.search(r'\b(?:atm|withdrawn|cash wdl)\b', text, re.I):
        return 'Cash withdrawal'
    return ''


def _reference(text):
    """The 12-digit UPI/IMPS number, the same in the bank's message and in the payment app"""
    match = re.search(r'(?<!\d)(\d{12})(?!\d)', text)
    return match.group(1) if match else None


def _method(text):
    if re.search(r'\bupi\b|\bvpa\b|@\w+', text, re.I):
        return 'UPI'
    if re.search(r'\bcredit card\b', text, re.I):
        return 'Credit Card'
    if re.search(r'\bdebit card\b|\batm\b|\bcard\b', text, re.I):
        return 'Debit Card'
    if re.search(r'\b(?:neft|imps|rtgs|net ?banking)\b', text, re.I):
        return 'Net Banking'
    return 'UPI'


def _channel(text, reference):
    """Kind of message: the bank or a payment app, with or without a reference. One payment sends at most one of each."""
    is_bank = re.search(r'\b(?:a/?c|acct|account|bank|card|debited|credited)\b', text, re.I)
    return ('bank' if is_bank else 'app') + ('-ref' if reference else '')


def guess_category(name):
    return next((category for category, words in CATEGORIES if re.search(words, name, re.I)), 'Other')


def read_payment(text, today=None):
    """What the message says was paid or received. Raises NoPayment with the reason if there is nothing to save."""
    text = str(text or '').replace('\u20b9', '₹').replace('\r', '\n').strip()[:MAX_LENGTH]
    today = today or datetime.now().date()
    # "Next payment is due on ..." after a payment that did happen
    text = re.sub(r'\bnext (?:payment|debit|installment|emi|billing|due)\b[^\n.]*', '', text, flags=re.I)
    flat = re.sub(r'\s+', ' ', text)
    amount, kind = _amount(flat), _kind(flat)
    for pattern, reason in SKIPS:
        if re.search(pattern, flat, re.I):
            raise NoPayment(reason)
    if not amount or not kind:
        raise NoPayment(NOT_A_PAYMENT)
    reference = _reference(flat)
    return {
        'kind': kind, 'amount': amount, 'name': _name(text, kind), 'date': _day(flat, today).isoformat(),
        'reference': reference, 'channel': _channel(flat, reference), 'method': _method(flat),
    }

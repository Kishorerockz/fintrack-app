from utils import CURRENCY_SYMBOLS, execute_query, fetch_exchange_rates


SEPARATORS = {'1,000.00': (',', '.'), '1.000,00': ('.', ','), '1 000.00': (' ', '.'), '1000.00': ('', '.')}


def group_digits(amount, number_format, decimals=2):
    """1234567.5 as 12,34,567.50 for '12,34,567.00', and like the example itself for the others"""
    text = f'{abs(amount):,.{decimals}f}'
    if number_format == '12,34,567.00':
        whole, dot, rest = text.replace(',', '').partition('.')
        head, tail = whole[:-3], whole[-3:]
        pairs = [head[max(0, end - 2):end] for end in range(len(head), 0, -2)][::-1]
        return ','.join([*pairs, tail]) + dot + rest
    thousands, point = SEPARATORS.get(number_format, SEPARATORS['1,000.00'])
    return text.replace(',', ' ').replace('.', point).replace(' ', thousands)


class UserMoney:
    """
    Amounts are stored in rupees. This turns them into the currency the user chose.
    Without an exchange rate they stay in rupees, like on the website.
    """
    def __init__(self, user_id):
        row = execute_query("SELECT currency, number_format FROM users WHERE id = ?", (user_id,), fetch_one=True)
        self.currency, self.rate = (row and row['currency']) or 'INR', 1
        if self.currency != 'INR':
            self.rate = (fetch_exchange_rates('INR') or {}).get(self.currency)
            if not self.rate:
                self.currency, self.rate = 'INR', 1
        self.number_format = (row and row['number_format']) or 'auto'
        if self.number_format == 'auto':
            self.number_format = '12,34,567.00' if self.currency == 'INR' else '1,000.00'
        self.symbol = CURRENCY_SYMBOLS.get(self.currency, f'{self.currency} ')

    def convert(self, amount):
        return round(float(amount or 0) * float(self.rate), 2)

    def format(self, amount, decimals=2):
        """Text such as $12.50"""
        amount = float(amount or 0) * float(self.rate)
        return f"{'-' if amount < 0 else ''}{self.symbol}{group_digits(amount, self.number_format, decimals)}"


def money_formatter(user_id):
    """A function that turns a stored amount into text in the user's currency"""
    return UserMoney(user_id).format

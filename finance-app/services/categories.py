"""The categories a user can choose from"""
import re

from utils import execute_query

STANDARD_CATEGORIES = ['Food', 'Transport', 'Entertainment', 'Bills', 'Shopping', 'Health', 'Education', 'Other']

# (name of a category the user may have made, the standard one to use otherwise, words in a description)
KEYWORDS = [
    ('Food', 'Food', ['restaurant', 'cafe', 'coffee', 'pizza', 'burger', 'food', 'lunch', 'dinner', 'breakfast', 'grocery', 'groceries',
                      'supermarket', 'swiggy', 'zomato', 'uber eats', 'doordash', 'grubhub', 'meal', 'snack', 'bakery', 'ice cream',
                      'tea', 'juice', 'mcdonalds', 'kfc', 'dominos', 'subway']),
    ('Transport', 'Transport', ['uber', 'lyft', 'ola', 'taxi', 'cab', 'bus', 'metro', 'train', 'fuel', 'petrol', 'gas', 'parking', 'toll',
                                'flight', 'airline', 'car', 'bike', 'auto', 'rapido']),
    ('Entertainment', 'Entertainment', ['movie', 'netflix', 'spotify', 'amazon prime', 'disney', 'hulu', 'game', 'concert', 'theatre',
                                        'theater', 'show', 'ticket', 'music', 'youtube', 'twitch']),
    ('Shopping', 'Shopping', ['amazon', 'flipkart', 'walmart', 'target', 'mall', 'store', 'shop', 'shopping', 'clothes', 'shoes',
                              'electronics', 'furniture', 'ikea', 'online', 'myntra', 'ajio']),
    ('Bills', 'Bills', ['electricity', 'water', 'internet', 'wifi', 'phone', 'mobile', 'bill', 'recharge', 'dth', 'cable', 'broadband',
                        'airtel', 'jio', 'vodafone', 'bsnl']),
    ('Health', 'Health', ['hospital', 'doctor', 'medicine', 'pharmacy', 'medical', 'health', 'clinic', 'dental', 'dentist', 'eye', 'lab',
                          'test', 'insurance claim', 'apollo', 'medplus']),
    ('Education', 'Education', ['course', 'book', 'udemy', 'coursera', 'school', 'college', 'tuition', 'class', 'training',
                                'certification', 'exam', 'fee', 'stationery']),
    ('Subscriptions', 'Bills', ['subscription', 'premium', 'membership', 'renewal']),
    ('Rent', 'Bills', ['rent', 'housing', 'apartment', 'flat', 'pg', 'hostel', 'accommodation']),
    ('Utilities', 'Bills', ['utility', 'maintenance', 'society', 'association', 'cleaning', 'laundry']),
]


def user_categories(user_id):
    """Every category in the user's list, the standard ones first"""
    custom = execute_query("SELECT name FROM custom_categories WHERE user_id = ? ORDER BY name", (user_id,), fetch_all=True) or []
    return STANDARD_CATEGORIES + [row['name'] for row in custom if row['name'] not in STANDARD_CATEGORIES]


def category_from_words(description, available):
    """The category whose words fill most of the description, as (name, share of the text in percent) or None"""
    own = {name.lower(): name for name in available}
    text = description.lower()
    best = None
    for name, standard, words in KEYWORDS:
        for word in words:
            # Whole words only: a "parent" is no rent and a "card" is no car
            if re.search(rf'\b{re.escape(word)}(?:s|es)?\b', text):
                share = len(word) / len(text) * 100
                if best is None or share > best[1]:
                    best = (own.get(name.lower(), standard), share)
    return best

"""
Profile photos are kept in the database, because files on the server's disk are lost at every deploy.
"""
import io
import os
import secrets

from PIL import Image, ImageOps

from utils import execute_query, execute_transaction

MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 25_000_000  # Reading a photo takes 3-4 bytes of memory per pixel
SIZE = 320
OLD_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'profile_pics')


def shrink_photo(data):
    """A small square JPEG. Raises an exception if the data isn't a photo. Location and other details are dropped."""
    with Image.open(io.BytesIO(data), formats=['JPEG', 'PNG', 'GIF', 'WEBP']) as photo:
        photo.draft('RGB', (SIZE * 2, SIZE * 2))  # Lets large JPEGs be read at a smaller size
        if photo.width * photo.height > MAX_PIXELS:
            raise ValueError('Photo is too large')
        photo = ImageOps.exif_transpose(photo).convert('RGBA')
    photo = ImageOps.fit(photo, (SIZE, SIZE))
    background = Image.new('RGB', photo.size, 'white')
    background.paste(photo, mask=photo.getchannel('A'))
    out = io.BytesIO()
    background.save(out, 'JPEG', quality=85)
    return out.getvalue()


def save_photo(user_id, image):
    """Store the photo and return its address. The random token can't be guessed, and changes with the photo."""
    token = secrets.token_urlsafe(24)
    url = f"/api/profile-photos/{token}"
    execute_transaction([
        ("DELETE FROM profile_photos WHERE user_id = ?", (user_id,)),
        ("INSERT INTO profile_photos (token, user_id, image) VALUES (?, ?, ?)", (token, user_id, image)),
        ("UPDATE users SET profile_pic = ? WHERE id = ?", (url, user_id)),
    ])
    return url


def move_old_photos():
    """Move photos saved on disk by earlier versions into the database, and forget those already lost"""
    users = execute_query("SELECT id, profile_pic FROM users WHERE profile_pic LIKE ?", ('/profile_pics/%',), fetch_all=True)
    for user in users or []:
        path = os.path.join(OLD_FOLDER, os.path.basename(user['profile_pic']))
        try:
            with open(path, 'rb') as file:
                save_photo(user['id'], shrink_photo(file.read()))
        except Exception:
            execute_query("UPDATE users SET profile_pic = NULL WHERE id = ? AND profile_pic = ?",
                          (user['id'], user['profile_pic']), commit=True)

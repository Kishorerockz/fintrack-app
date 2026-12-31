import app_api


def test_browsers_keep_built_files_but_always_check_the_page(client, tmp_path, monkeypatch):
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'assets' / 'index-abc123.js').write_text('1')
    (tmp_path / 'index.html').write_text('<html></html>')
    monkeypatch.setattr(app_api.app, 'static_folder', str(tmp_path))

    built = client.get('/assets/index-abc123.js')
    assert built.status_code == 200
    assert built.headers['Cache-Control'] == 'public, max-age=31536000, immutable'
    again = client.get('/assets/index-abc123.js', headers={'If-None-Match': built.headers['ETag']})
    assert again.status_code == 304
    assert 'immutable' in again.headers['Cache-Control']

    # A file from an older version must not be remembered as missing, nor the page as unchanged
    missing = client.get('/assets/index-old.js')
    assert missing.status_code == 404
    assert 'immutable' not in missing.headers.get('Cache-Control', '')
    assert 'immutable' not in client.get('/').headers.get('Cache-Control', '')

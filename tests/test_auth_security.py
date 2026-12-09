from app.database.db import DB
from app.auth.service import AuthService
from app.security.crypto import hash_password, verify_password, hash_master_key, verify_master_key


def test_bootstrap_creates_developer(tmp_path):
    db = DB(tmp_path / 't.db')
    auth = AuthService(db)
    users = auth.list_users()
    assert len(users) == 1
    assert users[0]['username'] == 'nato'
    assert users[0]['role'] == 'developer'
    assert users[0]['is_system'] == 1
    # password is hashed, not plain
    row = db.one('SELECT password_hash FROM users WHERE username=?', ('nato',))
    assert row['password_hash'] != '1208'
    assert verify_password('1208', row['password_hash'])


def test_authenticate_and_roles(tmp_path):
    db = DB(tmp_path / 't.db')
    auth = AuthService(db)
    user = auth.authenticate('nato', '1208')
    assert user.role == 'developer'
    auth.create_user(username='caja1', password='1234', role='cashier', display_name='Caja 1', actor=user)
    auth.logout()
    u2 = auth.authenticate('caja1', '1234')
    assert u2.role == 'cashier'


def test_master_key_hash(tmp_path):
    h = hash_master_key('secreta')
    assert h.startswith('pbkdf2_sha256$')
    assert verify_master_key('secreta', h)
    assert not verify_master_key('otra', h)

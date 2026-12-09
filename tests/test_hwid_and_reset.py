from app.database.db import DB
from app.auth.service import AuthService
from app.services.store import StoreService
from app.hardware.hwid import compute_hwid


def test_hwid_computable():
    h = compute_hwid()
    assert isinstance(h, str)
    assert len(h) == 64


def test_invalidate_client_credentials_keeps_data(tmp_path):
    db = DB(tmp_path / 't.db')
    auth = AuthService(db)
    store = StoreService(db)
    # create a client user and some business data
    dev = auth.authenticate('nato', '1208')
    auth.create_user(username='admin1', password='pass', role='admin', display_name='Admin', actor=dev)
    # add a product
    with db.connect() as c:
        c.execute("INSERT INTO products(sku,name,cost,price,stock,created_at,active) VALUES('P1','Prod',1,2,5,'now',1)")
    assert db.scalar("SELECT COUNT(*) FROM products") >= 1
    assert db.scalar("SELECT COUNT(*) FROM users WHERE is_system=0") == 1

    auth.invalidate_client_credentials('test')

    # business data remains
    assert db.scalar("SELECT COUNT(*) FROM products") >= 1
    # only developer remains
    users = db.rows("SELECT username, is_system FROM users")
    assert len(users) == 1
    assert users[0]['username'] == 'nato'
    assert users[0]['is_system'] == 1


def test_reset_business_data_keeps_developer(tmp_path):
    db = DB(tmp_path / 't.db')
    auth = AuthService(db)
    store = StoreService(db)
    dev = auth.authenticate('nato', '1208')
    auth.create_user(username='caja', password='1234', role='cashier', display_name='Caja', actor=dev)
    with db.connect() as c:
        c.execute("INSERT INTO products(sku,name,cost,price,stock,created_at,active) VALUES('P1','Prod',1,2,5,'now',1)")
    store.reset_business_data(keep_users=True, keep_developer=True, user=dev)
    assert db.scalar("SELECT COUNT(*) FROM products") == 0
    users = db.rows("SELECT username, role FROM users")
    assert any(u['username'] == 'nato' for u in users)
    assert not any(u['username'] == 'caja' for u in users)

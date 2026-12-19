from datetime import datetime
import json
from pathlib import Path
import tempfile
import unittest

from sqlalchemy import create_engine, func, select

from adb_data import digest, import_core, json_default, load_payload, read_core
from app.database import Base
import app.models


def fixture():
    now = datetime(2026, 6, 1, 10)
    tables = {
        'fuel_types': [dict(id=7, code='diesel', label='Diesel', is_active=True)],
        'stations': [dict(id=9, name='Demo', brand='Demo', address='Demo street', city='Riga', latitude=56.95,
                          longitude=24.1, is_active=True, created_at=now, updated_at=now)],
        'station_fuel_types': [dict(id=13, station_id=9, fuel_type_id=7, is_available=True)],
        'price_records': [dict(id=21, station_id=9, fuel_type_id=7, price=1.691, currency='EUR',
                              source='fixture', recorded_at=now, is_current=True)],
    }
    return {'format': 1, 'source': 'local-oracle', 'tables': tables, 'digest': digest(tables)}


class AdbTransferTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://')
        Base.metadata.create_all(self.engine)

    def tearDown(self):
        self.engine.dispose()

    def test_exact_core_import_is_resumable_and_does_not_copy_accounts(self):
        payload = fixture()
        with self.engine.begin() as c:
            self.assertTrue(import_core(c, Base.metadata, payload))
        with self.engine.begin() as c:
            self.assertEqual(digest(read_core(c, Base.metadata)), payload['digest'])
            self.assertFalse(import_core(c, Base.metadata, payload))
            for name in ('app_users', 'user_sessions', 'user_preferences'):
                self.assertEqual(c.execute(select(func.count()).select_from(Base.metadata.tables[name])).scalar(), 0)

    def test_different_nonempty_target_is_not_overwritten(self):
        with self.engine.begin() as c:
            c.execute(Base.metadata.tables['fuel_types'].insert(), dict(id=1, code='other', label='Other', is_active=True))
        with self.assertRaises(ValueError):
            with self.engine.begin() as c:
                import_core(c, Base.metadata, fixture())
        with self.engine.connect() as c:
            self.assertEqual(c.execute(select(Base.metadata.tables['fuel_types'].c.code)).scalar(), 'other')
            self.assertEqual(c.execute(select(func.count()).select_from(Base.metadata.tables['stations'])).scalar(), 0)

    def test_export_tampering_is_rejected_before_import(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'demo.json'
            payload = fixture()
            path.write_text(json.dumps(payload, default=json_default), encoding='utf-8')
            self.assertEqual(load_payload(path, Base.metadata)['digest'], payload['digest'])
            payload['tables']['price_records'][0]['price'] = 999
            path.write_text(json.dumps(payload, default=json_default), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_payload(path, Base.metadata)


if __name__ == '__main__':
    unittest.main()

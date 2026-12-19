"""Explicit, guarded ADB schema/demo transfer. Never copies account data.

Export reads only local Oracle in one read-only transaction. Import requires
an empty target or a fully matching prior import; it never deletes data.
"""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sys

from dotenv import dotenv_values
from sqlalchemy import UniqueConstraint, create_engine, func, inspect, select, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
if (ROOT / 'backend').is_dir():
    sys.path.insert(0, str(ROOT / 'backend'))
CORE = ('fuel_types', 'stations', 'station_fuel_types', 'price_records')
AUTH = ('app_users', 'user_sessions', 'user_preferences')


def canonical(value):
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, float):
        return format(value, '.12g')  # Oracle floating-point representation tolerance.
    if isinstance(value, dict):
        return {key: canonical(item) for key, item in value.items()}
    if isinstance(value, list):
        return [canonical(item) for item in value]
    return value


def digest(tables):
    data = json.dumps(canonical(tables), sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def read_core(connection, metadata):
    result = {}
    for name in CORE:
        table = metadata.tables[name]
        result[name] = [dict(row) for row in connection.execute(select(table).order_by(table.c.id)).mappings()]
    return result


def json_default(value):
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError('Unsupported export field type.')


def load_payload(path, metadata):
    payload = json.loads(Path(path).read_text(encoding='utf-8'))
    tables = payload.get('tables', {})
    if payload.get('format') != 1 or set(tables) != set(CORE):
        raise ValueError('Unexpected demo export format.')
    for name in CORE:
        table = metadata.tables[name]
        expected = set(table.columns.keys())
        for row in tables[name]:
            if set(row) != expected:
                raise ValueError('Unexpected demo columns.')
            for column in table.columns:
                if column.type.python_type is datetime and row[column.name] is not None:
                    row[column.name] = datetime.fromisoformat(row[column.name])
        ids = [row['id'] for row in tables[name]]
        if any(not isinstance(value, int) or value <= 0 for value in ids) or len(set(ids)) != len(ids):
            raise ValueError('Invalid or duplicate demo identifiers.')
    if digest(tables) != payload.get('digest'):
        raise ValueError('Demo export integrity check failed.')
    station_ids = {row['id'] for row in tables['stations']}
    fuel_ids = {row['id'] for row in tables['fuel_types']}
    for name in ('station_fuel_types', 'price_records'):
        if any(row['station_id'] not in station_ids or row['fuel_type_id'] not in fuel_ids for row in tables[name]):
            raise ValueError('Demo export contains an invalid foreign key.')
    return payload


def import_core(connection, metadata, payload):
    counts = {name: connection.execute(select(func.count()).select_from(metadata.tables[name])).scalar_one() for name in CORE}
    if any(counts.values()):
        if digest(read_core(connection, metadata)) != payload['digest']:
            raise ValueError('Target contains different data; refusing to overwrite or merge.')
        return False
    for name in CORE:
        rows = payload['tables'][name]
        for start in range(0, len(rows), 1000):
            connection.execute(metadata.tables[name].insert(), rows[start:start + 1000])
        print(f'Copied {name}: {len(rows)} rows.', flush=True)
    return True


def validate_schema(engine, metadata):
    inspector = inspect(engine)
    expected_tables = set(CORE + AUTH)
    if set(inspector.get_table_names()) != expected_tables:
        raise ValueError('Expected exactly seven application tables.')
    for name in expected_tables:
        table = metadata.tables[name]
        columns = inspector.get_columns(name)
        if {c['name'] for c in columns} != set(table.columns.keys()):
            raise ValueError('Schema column mismatch.')
        if set(inspector.get_pk_constraint(name)['constrained_columns']) != {c.name for c in table.primary_key}:
            raise ValueError('Schema primary-key mismatch.')
        unique_columns = {tuple(c['column_names']) for c in inspector.get_unique_constraints(name)}
        if any(tuple(c.name for c in constraint.columns) not in unique_columns
               for constraint in table.constraints if isinstance(constraint, UniqueConstraint)):
            raise ValueError('Schema unique-constraint mismatch.')
        actual_fk = {(tuple(f['constrained_columns']), f['referred_table'], tuple(f['referred_columns'])) for f in inspector.get_foreign_keys(name)}
        for fk in table.foreign_key_constraints:
            first = next(iter(fk.elements))
            expected_fk = (tuple(c.name for c in fk.columns), first.column.table.name, tuple(f.column.name for f in fk.elements))
            if expected_fk not in actual_fk:
                raise ValueError('Schema foreign-key mismatch.')
        indexes = {tuple(i['column_names']) for i in inspector.get_indexes(name)}
        if any(tuple(c.name for c in index.columns) not in indexes for index in table.indexes):
            raise ValueError('Schema index mismatch.')
        if 'id' in table.columns and table.c.id.identity is not None:
            if not next(c for c in columns if c['name'] == 'id').get('identity'):
                raise ValueError('Expected Oracle Identity column.')


def export_local(output):
    target = Path(output)
    if target.exists():
        raise ValueError('Export already exists; refusing to overwrite.')
    url = make_url(dotenv_values(ROOT / 'backend/.env.oracle.local')['DATABASE_URL'])
    if url.get_backend_name() != 'oracle' or url.host not in ('localhost', '127.0.0.1'):
        raise ValueError('Export source must be local Oracle.')
    os.environ.update(DATABASE_URL=url.render_as_string(hide_password=False), ENVIRONMENT='local-analysis', ORACLE_WALLET_LOCATION='')
    from app.database import Base
    import app.models
    engine = create_engine(url, arraysize=1000, hide_parameters=True, connect_args={'tcp_connect_timeout': 5, 'retry_count': 0})
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql('SET TRANSACTION READ ONLY')
            tables = read_core(connection, Base.metadata)
        payload = {'format': 1, 'source': 'local-oracle', 'tables': tables, 'digest': digest(tables)}
        target.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(payload, stream, default=json_default, ensure_ascii=False)
        print('Read-only local export complete: ' + json.dumps({name: len(rows) for name, rows in tables.items()}), flush=True)
    finally:
        engine.dispose()


def cloud_task(command, input_path):
    from app.config import settings
    from app.database import Base, get_connect_args
    import app.models
    url = make_url(settings.database_url)
    if settings.environment != 'local-adb-test' or url.username != 'FUELFINDER_APP' or not settings.oracle_wallet_location:
        raise ValueError('Expected explicit FUELFINDER_APP ADB test profile.')
    if url.get_backend_name() != 'oracle' or url.host in ('localhost', '127.0.0.1', 'oraxe'):
        raise ValueError('Refusing to use a local database as cloud target.')
    connect_args = dict(get_connect_args(), retry_count=0, ssl_server_dn_match=True)
    engine = create_engine(url, arraysize=1000, hide_parameters=True, connect_args=connect_args)
    try:
        with engine.connect() as connection:
            if connection.execute(text('SELECT USER FROM DUAL')).scalar_one() != 'FUELFINDER_APP' or engine.dialect.server_version_info[0] != 19:
                raise ValueError('Unexpected target schema or database version.')
        if command == 'init-schema':
            if set(inspect(engine).get_table_names()) - set(CORE + AUTH):
                raise ValueError('Unexpected existing tables; initialization stopped.')
            Base.metadata.create_all(engine, checkfirst=True)
            validate_schema(engine, Base.metadata)
            print('Cloud schema ready: seven tables, primary/foreign keys, indexes and Identity verified.', flush=True)
            return
        validate_schema(engine, Base.metadata)
        payload = load_payload(input_path, Base.metadata)
        if command == 'import-demo':
            with engine.begin() as connection:
                import_core(connection, Base.metadata, payload)
            # Data are now committed. Identity repair is deliberately resumable.
            # Oracle DDL commits implicitly; no drop/delete is used.
            with engine.connect() as connection:
                for name in CORE:
                    connection.exec_driver_sql(f'ALTER TABLE {name.upper()} MODIFY ID GENERATED BY DEFAULT AS IDENTITY (START WITH LIMIT VALUE)')
            print('Identity generators advanced past imported IDs.', flush=True)
        with engine.connect() as connection:
            if digest(read_core(connection, Base.metadata)) != payload['digest']:
                raise ValueError('Cloud data verification failed.')
            counts = {name: connection.execute(select(func.count()).select_from(Base.metadata.tables[name])).scalar_one() for name in CORE + AUTH}
            print('Cloud demo content verified: ' + json.dumps(counts), flush=True)
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('export-local', 'init-schema', 'import-demo', 'verify-demo'))
    parser.add_argument('--input', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / '.local-data/adb-demo.json')
    args = parser.parse_args()
    try:
        if args.command == 'export-local':
            export_local(args.output)
        else:
            if args.command != 'init-schema' and not args.input:
                raise ValueError('An explicit demo input file is required.')
            cloud_task(args.command, args.input)
    except Exception as exc:
        original = getattr(exc, 'orig', exc)
        detail = original.args[0] if original.args else None
        code = getattr(detail, 'full_code', '')
        safe = str(code) if re.fullmatch(r'(?:ORA|DPY|DPI)-[0-9]+', str(code)) else 'validation or runtime error'
        print('ADB task stopped: ' + safe + '. Credentials and exception details withheld.', flush=True)
        ddl = re.match(r'^\s*CREATE\s+(?:UNIQUE\s+)?(TABLE|INDEX|SEQUENCE)\s+([A-Za-z0-9_]+)', str(getattr(exc, 'statement', '')), re.I)
        if ddl:
            print('Failed schema operation: CREATE ' + ddl[1].upper() + ' ' + ddl[2] + '.', flush=True)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

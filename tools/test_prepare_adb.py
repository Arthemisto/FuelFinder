from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import unittest

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

from prepare_adb_local import build_profile, update_database_password, write_profile


class AdbProfileTests(unittest.TestCase):
    def test_password_roundtrip_and_existing_profiles_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            root, wallet = parent / 'project', parent / 'new-wallet'
            (root / 'backend').mkdir(parents=True)
            wallet.mkdir()
            (wallet / 'tnsnames.ora').write_text('fixture_low = (DESCRIPTION=())', encoding='utf-8')
            (wallet / 'ewallet.pem').write_text('not a real certificate', encoding='utf-8')
            profile = root / 'backend/.env'
            profile.write_text('DATABASE_URL=sqlite:///data/local.db\n', encoding='utf-8')
            original = profile.read_bytes()
            db_password = "fixture@:/%$'\\password"
            wallet_password = "fixture$'\\wallet"
            values = build_profile(root, wallet, 'FUELFINDER_APP', db_password, wallet_password)
            target = root / '.env.adb.local'
            write_profile(target, values)
            parsed = dotenv_values(target, interpolate=False)
            self.assertEqual(make_url(parsed['DATABASE_URL']).password, db_password)
            if shutil.which('docker'):
                compose = root / 'compose.yml'
                compose.write_text('services:\n  probe:\n    image: busybox\n    env_file: .env.adb.local\n', encoding='utf-8')
                result = subprocess.run(['docker', 'compose', '--env-file', str(target), '-f', str(compose),
                                         'config', '--format', 'json'], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, 'Compose could not parse synthetic profile.')
                environment = json.loads(result.stdout)['services']['probe']['environment']
                # config serializes literal dollars as $$ for reusable output.
                self.assertEqual(environment['ORACLE_WALLET_PASSWORD'].replace('$$', '$'), wallet_password)
                self.assertEqual(make_url(environment['DATABASE_URL']).password, db_password)
            self.assertEqual(profile.read_bytes(), original)
            self.assertEqual(parsed['ENVIRONMENT'], 'local-adb-test')
            with self.assertRaises(FileExistsError):
                write_profile(target, values)

    def test_wallet_inside_repository_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                build_profile(root, root / 'Wallet', 'FUELFINDER_APP', 'fixture', 'fixture')

    def test_password_update_preserves_every_other_line_and_url_parts(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / '.env.adb.local'
            from sqlalchemy.engine import URL
            old_url = URL.create('oracle+oracledb', username='FUELFINDER_APP', password='old-fixture', host='fixture_low')
            write_profile(target, {'DATABASE_URL': old_url.render_as_string(hide_password=False),
                                   'ORACLE_WALLET_PASSWORD': "fixture$'\\wallet", 'SESSION_SECRET': 'fixture-only'})
            original = target.read_bytes().splitlines(keepends=True)
            password = "new-fixture@:$'\\value"
            update_database_password(target, password)
            actual = target.read_bytes().splitlines(keepends=True)
            self.assertEqual([x for x in original if not x.startswith(b'DATABASE_URL=')],
                             [x for x in actual if not x.startswith(b'DATABASE_URL=')])
            url = make_url(dotenv_values(target, interpolate=False)['DATABASE_URL'])
            self.assertEqual(url.password, password)
            self.assertEqual(url.set(password='same-fixture'), old_url.set(password='same-fixture'))

    def test_invalid_update_leaves_profile_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / '.env.adb.local'
            write_profile(target, {'DATABASE_URL': 'sqlite:///data/local.db'})
            original = target.read_bytes()
            with self.assertRaises(ValueError):
                update_database_password(target, 'fixture-only')
            self.assertEqual(target.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()

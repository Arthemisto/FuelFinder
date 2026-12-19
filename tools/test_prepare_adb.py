from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import unittest

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

from prepare_adb_local import build_profile, write_profile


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


if __name__ == '__main__':
    unittest.main()

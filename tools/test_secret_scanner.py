import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('scan_secrets.py')
spec = importlib.util.spec_from_file_location('secret_guard', SCRIPT)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class SecretGuardTests(unittest.TestCase):
    def test_flags_private_files_and_url_passwords(self):
        for path in ['.env.production', 'Wallet_DEMO.zip', 'certs/ewallet.pem', 'private.key']:
            self.assertTrue(list(guard.findings(path, b'not a real credential')))
        synthetic_url = b'oracle+oracledb://user:' + b'bad-example-value' + b'@localhost'
        self.assertTrue(list(guard.findings('config.py', synthetic_url)))
        self.assertFalse(list(guard.findings('.env.compose.example', b'DATABASE_URL=oracle+oracledb://user:your_db_password@host')))

    def test_staged_scan_uses_index_and_never_prints_secret(self):
        secret = 'GOCSPX-' + 'a' * 24  # Synthetic provider-shaped fixture, generated at runtime.
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run(['git', 'init', '-q', directory], check=True)
            file = Path(directory) / 'config.txt'
            file.write_text('safe placeholder', encoding='utf-8')
            subprocess.run(['git', '-C', directory, 'add', 'config.txt'], check=True)
            file.write_text(secret, encoding='utf-8')
            command = [sys.executable, str(SCRIPT), '--repo', directory, '--staged']
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
            subprocess.run(['git', '-C', directory, 'add', 'config.txt'], check=True)
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn('value redacted', result.stdout)
            self.assertNotIn(secret, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()

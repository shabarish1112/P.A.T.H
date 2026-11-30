from __future__ import annotations

import os
import runpy
import secrets
import sys
from pathlib import Path


def main() -> None:
    uri = input('Paste your Atlas connection string (visible): ').strip()
    if not uri.startswith(('mongodb+srv://', 'mongodb://')) or '@' not in uri:
        raise SystemExit('Enter the complete authenticated MongoDB connection string.')
    email = input('Your PATH login email: ').strip()
    if not email or '@' not in email:
        raise SystemExit('Enter a valid email address.')
    os.environ['MONGO_URI'] = uri
    os.environ['MONGO_DB'] = 'path'
    # This process only creates a user; it does not issue authentication tokens.
    os.environ['JWT_SECRET'] = secrets.token_urlsafe(48)
    sys.argv = ['create_user.py', '--email', email, '--role', 'admin']
    runpy.run_path(str(Path(__file__).with_name('create_user.py')), run_name='__main__')


if __name__ == '__main__':
    main()

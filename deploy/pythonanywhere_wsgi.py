# PythonAnywhere WSGI file for Gig263.
#
# Copy the contents of this file into the WSGI configuration file that
# PythonAnywhere creates for your web app (Web tab -> "WSGI configuration
# file" link), replacing everything in it. Change USERNAME below.
#
# Settings are read from /home/USERNAME/gig263/.env by config/settings.py,
# so nothing secret goes in this file.

import os
import sys

USERNAME = "USERNAME"  # <- your PythonAnywhere username
PROJECT_DIR = f"/home/{USERNAME}/gig263"

if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()

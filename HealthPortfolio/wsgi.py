"""Entry point for a real web server (not the Flask development server).

    On your computer:   waitress-serve --listen=127.0.0.1:8000 wsgi:app
    On a host:          waitress-serve --listen=0.0.0.0:$PORT wsgi:app     (see Procfile)

Set FLASK_DEBUG=0, SECURE_COOKIES=1, a real SECRET_KEY and the DB_ settings as environment
variables on the host. BEHIND_PROXY=1 when the host puts HTTPS in front of the app.
"""
import sys

from werkzeug.middleware.proxy_fix import ProxyFix

try:
    import config  # noqa: F401  your own settings, on your computer
except ImportError:  # on a host there is no config.py: settings come from environment variables
    import config_env
    sys.modules["config"] = config_env

import config  # noqa: E402
from app import app  # noqa: E402

if getattr(config, "BEHIND_PROXY", False):
    # trust one proxy for the visitor's address, https and host name
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

if config.DEBUG:
    print("WARNING: FLASK_DEBUG is on. Set FLASK_DEBUG=0 on a real server.", file=sys.stderr)

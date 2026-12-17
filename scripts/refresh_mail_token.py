"""Daily refresh of every sender-mailbox sign-in (deploy/mockinterview-mailrefresh.*).

Microsoft keeps a sign-in alive as long as it is used; this uses it once a day so
none lapses between assessment sessions. Exit 1 when a mailbox must be reconnected.

    python scripts/refresh_mail_token.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import models  # noqa: E402,F401
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.services import mailer  # noqa: E402

Base.metadata.create_all(bind=engine)
db = SessionLocal()
try:
    print("mailbox:", mailer.keep_alive(db))
except mailer.NeedsReconnect as e:
    print("mailbox: must be reconnected on the 发件邮箱 page:", e)
    sys.exit(1)
except mailer.MailError as e:
    print("mailbox: refresh failed, will retry tomorrow:", e)
    sys.exit(1)
finally:
    db.close()

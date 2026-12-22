"""Fixed values (spec section 3.11). Change them here only."""
from datetime import timedelta

QR_DEFAULT_MINUTES = 10
QR_MIN_MINUTES = 1
QR_MAX_MINUTES = 1440
LONG_CODE_WARNING_MINUTES = 60  # shown by the frontend (QR-6)

SCAN_WINDOW = timedelta(minutes=10)
LOCATION_RADIUS_M = 200.0
LOCATION_MAX_ACCURACY_M = 100.0

SIGNED_IN_SESSION = timedelta(days=7)
ANONYMOUS_SESSION = timedelta(minutes=30)

# Guest sign-in (GUEST_SIGN_IN=true): a typed name and email, not verified by anyone.
GUEST_TENANT_ID = "guest"
GUEST_ORGANISATION = "Guest"
GUEST_NAME_MAX = 100
TENANT_CACHE = timedelta(hours=24)

EXPECTED_LIST_MAX = 2000
TITLE_MAX = 120
NAME_MAX = 200

# Tenant ID used by personal Microsoft accounts (AUTH-1)
PERSONAL_ACCOUNT_TENANT_ID = "9188040d-6c67-4c5b-b112-36a304b66dad"

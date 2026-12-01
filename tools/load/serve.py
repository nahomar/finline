# Load-test server only: the per-person and per-lender hourly caps are raised to stand in for many different people.
import finline.service as s
for k in ("MAX_REQUESTS_PER_PERSON_PER_HOUR", "MAX_SIGN_INS_PER_PERSON_PER_HOUR", "MAX_CHECKS_PER_LENDER_PER_HOUR", "MAX_VIEWS_PER_PERSON_PER_HOUR"):
    setattr(s.FinlineService, k, 10**9)
from finline.api import app  # noqa

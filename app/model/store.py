import collections
from app.config import settings

# Thread-safe alert store using collections.deque with maxlen from configuration
alert_store = collections.deque(maxlen=settings.ALERT_STORE_MAXLEN)


import os
import sys
import django
from redis import Redis
from rq import Queue
from rq.worker import SimpleWorker   # <-- IMPORTANT

# Add project root to PYTHONPATH
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mysalon.settings")
django.setup()

redis_url = os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0")
redis_conn = Redis.from_url(redis_url)
queue = Queue("default", connection=redis_conn)

if __name__ == "__main__":
    worker = SimpleWorker([queue], connection=redis_conn)  # <-- USE SimpleWorker
    worker.work(with_scheduler=False)

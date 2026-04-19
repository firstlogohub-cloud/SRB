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

redis_conn = Redis()
queue = Queue("default", connection=redis_conn)

if __name__ == "__main__":
    worker = SimpleWorker([queue], connection=redis_conn)  # <-- USE SimpleWorker
    worker.work(with_scheduler=False)

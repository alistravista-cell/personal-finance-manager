"""Vercel Python serverless entrypoint for the RupeePlan API."""
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from database import init_db
from server import FinanceHandler

try:
    init_db()
except Exception as exc:
    print(f"[Vercel] init_db error on cold start: {exc}")


class handler(FinanceHandler):
    pass

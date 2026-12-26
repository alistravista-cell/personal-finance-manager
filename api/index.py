"""Vercel Python serverless entrypoint for the RupeePlan API."""
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from database import init_db
from server import FinanceHandler

init_db()


class handler(FinanceHandler):
    pass

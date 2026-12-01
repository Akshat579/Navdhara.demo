import sqlite3
from pathlib import Path

# Define the database location
BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "navdhara.db"

# Create a database connection
def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection

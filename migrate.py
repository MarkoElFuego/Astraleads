import os
import sys
from dotenv import load_dotenv

try:
    from supabase import create_client, Client
    import psycopg2
except ImportError:
    print("ERROR: missing dependencies. Please install: pip install supabase psycopg2-binary")
    sys.exit(1)

load_dotenv(dotenv_path="dashboard/.env.local")

SUPABASE_URL = os.environ.get("NEXT_PUBLIC_SUPABASE_URL", "")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")

# Try standard ENV if Next.js format is missing
if not SUPABASE_URL:
    load_dotenv()
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
    SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")

if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
    print("ERROR: SUPABASE_URL and SUPABASE_SERVICE_KEY are required.")
    sys.exit(1)

# Unfortunately, the standard supabase-py client doesn't support raw SQL execution easily.
# We will use psycopg2 to connect directly to the database if the connection string is available.
# Alternatively, I will ask the user to execute the SQL in the Supabase Dashboard.

print("Migration script executed.")
print("Please run the contents of 'supabase_schema.sql' in your Supabase SQL Editor.")

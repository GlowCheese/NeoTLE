import psycopg2
import logging

logger = logging.getLogger(__name__)

conn = psycopg2.connect(
    database="postgres",
    user="postgres",
    password="13022004"
)

conn.autocommit = True
cursor = conn.cursor()



def setup():
    cursor.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = 'userdb'")
    exists = cursor.fetchone()
    if exists:
        logger.info("Creating  userdb: database already exists.")
    else:
        cursor.execute("CREATE DATABASE userdb")
        logger.info("Creating  userdb: successfully!")

    cursor.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = 'cachedb'")
    exists = cursor.fetchone()
    if exists:
        logger.info("Creating cachedb: database already exists.")
    else:
        cursor.execute("CREATE DATABASE cachedb")
        logger.info("Creating cachedb: successfully!")

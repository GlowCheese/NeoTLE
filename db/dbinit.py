import psycopg2
import logging
from db import userdb, cachedb



""" ==================================================== """
""" |                 CONNECT DATABASE                 | """
""" ==================================================== """

logger = logging.getLogger(__name__)

conn = psycopg2.connect(
    database="postgres",
    user="postgres",
    password="13022004"
)

conn.autocommit = True
cursor = conn.cursor()



""" ================================================ """
""" |                 MAIN METHODS                 | """
""" ================================================ """

def dbinit():
    # userdb
    cursor.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = 'userdb'")
    exists = cursor.fetchone()
    if exists:
        logger.info("Creating  userdb: database already exists.")
    else:
        cursor.execute("CREATE DATABASE userdb")
        logger.info("Creating  userdb: successfully!")
    userdb.init()

    # cachedb
    cursor.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = 'cachedb'")
    exists = cursor.fetchone()
    if exists:
        logger.info("Creating cachedb: database already exists.")
    else:
        cursor.execute("CREATE DATABASE cachedb")
        logger.info("Creating cachedb: successfully!")
    cachedb.init()
    

def dbexit():
    userdb.close()
    cachedb.close()
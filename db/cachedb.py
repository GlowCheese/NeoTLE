import psycopg2
import asyncio
import logging
import util.cf_api as cf_api
from disnake.ext import commands
from util.components import Problem

logger = logging.getLogger(__name__)

conn = psycopg2.connect(
    database="cachedb",
    user="postgres",
    password = "13022004"
)
conn.autocommit = True
cursor = conn.cursor()

cursor.execute('''
    CREATE TABLE IF NOT EXISTS problems (
        contest_id      INTEGER,
        index           TEXT,
        name            TEXT,
        type            TEXT,
        points          REAL,
        rating          INTEGER,
        tags            TEXT
    )
''')


def get_all_problems(rating=None) -> list[Problem]:
    if rating is None:
        query = 'SELECT * FROM problems'
    else:
        query = 'SELECT * FROM problems WHERE rating = %s'

    cursor.execute(query, (rating,))
    tmp = cursor.fetchall()

    problems = []
    for x in tmp:
        tags = list(map(str, x[6].split(', ')))
        problems.append(Problem(x[0], x[1], x[2], x[3], x[4], x[5], tags))

    return problems


async def renew_database():
    while True:
        await asyncio.sleep(5 * 60 * 60)

        # Fetch the latest problemset from Codeforces API
        problems, _ = await cf_api.problemset.problems()

        try:
            truncate_table()
            for problem in problems:
                insert_problem(problem)
            logger.info('Database renewed.')
        except Exception as e:
            logger.error(f'Unable to renew database: {e!r}')
            raise


def truncate_table():
    cursor.execute('TRUNCATE TABLE problems')
    

def insert_problem(problem: Problem):
    query = '''
        INSERT INTO problems
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    '''

    values = (
        problem.contestId,
        problem.index,
        problem.name,
        problem.type,
        problem.points,
        problem.rating,
        ', '.join(problem.tags)
    )

    cursor.execute(query, values)
    

def close():
    logger.info("Closing connection to cachedb...")
    conn.close()
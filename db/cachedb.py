import psycopg2
import asyncio
import logging
import util.cf_api as cf_api
from disnake.ext import commands
from util.components import Problem, Contest



""" ==================================================== """
""" |                 CONNECT DATABASE                 | """
""" ==================================================== """

logger = logging.getLogger(__name__)

conn = psycopg2.connect(
    database="cachedb",
    user="postgres",
    password = "13022004"
)
conn.autocommit = True
cursor = conn.cursor()



""" ================================================= """
""" |                 CREATE TABLES                 | """
""" ================================================= """

def init():
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS problem (
            contest_id      INTEGER,
            index           TEXT,
            name            TEXT,
            type            TEXT,
            points          REAL,
            rating          INTEGER,
            tags            TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS contest (
            id             INTEGER,
            name           TEXT,
            start_time     INTEGER,
            duration       INTEGER,
            type           TEXT,
            phase          TEXT,
            prepared_by    TEXT
        )
    ''')

def close():
    logger.info("Closing connection to cachedb...")
    conn.close()



""" =================================================== """
""" |                 PROBLEMS METHOD                 | """
""" =================================================== """

class problem:

    @staticmethod
    def get(rating = None) -> list[Problem]:
        if rating is None:
            query = 'SELECT * FROM problem'
        else:
            query = 'SELECT * FROM problem WHERE rating = %s'

        cursor.execute(query, (rating,))
        tmp = cursor.fetchall()

        problems = []
        for x in tmp:
            tags = list(map(str, x[6].split(', ')))
            problems.append(Problem(x[0], x[1], x[2], x[3], x[4], x[5], tags))

        return problems
    
    staticmethod
    def insert(problem: Problem):
        query = '''
            INSERT INTO problem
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

    @staticmethod
    def truncate_table():
        cursor.execute('TRUNCATE TABLE problem')
    


""" ================================================== """
""" |                 CONTEST METHOD                 | """
""" ================================================== """

class contest:

    @staticmethod
    def insert(contest: Contest):
        query = '''
            INSERT INTO contest
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        '''

        values = (
            contest.id,
            contest.name,
            contest.startTimeSeconds,
            contest.durationSeconds,
            contest.type,
            contest.phase,
            contest.preparedBy
        )

        cursor.execute(query, values)

    @staticmethod
    def truncate_table():
        cursor.execute('TRUNCATE TABLE contest')

    @staticmethod
    def get(contest_id: int = None, phase: str = None) -> list[Contest]:
        if contest_id:
            query = 'SELECT * FROM contest WHERE id = %s'
            cursor.execute(query, (contest_id,))
        elif phase:
            query = 'SELECT * FROM contest WHERE phase = %s'
            cursor.execute(query, (phase,))
        else:
            query = 'SELECT * FROM contest'
            cursor.execute(query)

        tmp = cursor.fetchall()
        contests = []
        for x in tmp:
            contests.append(Contest(x[0], x[1], x[2], x[3], x[4], x[5], x[6]))

        return contests
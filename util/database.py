import time
import random
import logging
import psycopg2

from typing import Optional
from ast import literal_eval
from util.components import Problem

logger = logging.getLogger(__name__)



class Database():
    def __init__(self) -> None:
        self.conn = psycopg2.connect(
            database="userdb",
            user="postgres",
            password = "13022004"
        )
        self.conn.autocommit = True
        self.cursor = self.conn.cursor()

        #------------------#
        # initialize table #
        #------------------#
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id             TEXT,
                handle              TEXT
            )
        ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS gitgud (
                user_id             TEXT,
                prev_tag            TEXT,
                curr_tag            TEXT,
                statistics          TEXT
            )
        ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS gitlog (
                user_id             TEXT,
                handle              TEXT,
                prob_name           TEXT,
                prob_url            TEXT,
                prob_tag            TEXT,
                prob_rating         INTEGER,
                issue_time          TEXT,
                finish_time         TEXT,
                status              TEXT
            )
        ''')

        # create another users_cache database
        # in case of old database loss
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS
            users_cache AS SELECT * FROM users
        ''')
        self.cursor.execute('''
            TRUNCATE TABLE users_cache
        ''')
        self.cursor.execute('''
            INSERT INTO users_cache
            SELECT * FROM users
        ''')

    def __del__(self):
        self.conn.close()



db: Database
def init():
    conn = psycopg2.connect(
        database="postgres",
        user="postgres",
        password="13022004"
    )
    conn.autocommit = True
    cursor = conn.cursor()

    #------------------------#
    # create database userdb #
    #------------------------#
    cursor.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = 'userdb'")
    exists = cursor.fetchone()
    if exists:
        logger.info("Creating userdb: skipped.")
    else:
        cursor.execute("CREATE DATABASE userdb")
        logger.info("Creating userdb: success!")

    global db
    db = Database()

    

#--------------------#
# profile db methods #
#--------------------#
    
class users:
    @staticmethod
    def remove_handle(handle: str):
        db.cursor.execute('''
            DELETE FROM users
            WHERE handle = %s
        ''', (handle,))

    @staticmethod
    def fetch_handle(user_id: int) -> str:
        db.cursor.execute('''
            SELECT handle FROM users
            WHERE user_id = %s
        ''', (str(user_id),))

        handle = db.cursor.fetchone()
        return handle[0] if handle else ""

    @staticmethod
    def set_handle(user_id: int, handle: str):
        users.remove_handle(handle)

        db.cursor.execute('''
            INSERT INTO users
            VALUES (%s, %s)
        ''', (str(user_id), handle))

    @staticmethod
    def fetchall() -> list[tuple[int, str]]:
        db.cursor.execute('SELECT * from users')

        res = db.cursor.fetchall()
        return [(int(x[0]), x[1]) for x in res]



#-------------------#
# gitgud db methods #
#-------------------#

INITIAL_TRIES, AVG_DELTA, MAX_RR, GITGUD_TAGS = 10, 20, 80, \
    ["probabilities", "brute force", "interactive",
    "combinatorics", "graphs", "geometry", "math",
    "matrices", "data structures", "strings", "dp"]

class gitguddb:
    @staticmethod
    def new_user(user_id: int, initial_rating: int):
        tag_stats = [initial_rating, 0, 0, 0, 0, 0]
        all_stats = {tag: tag_stats for tag in GITGUD_TAGS}

        db.cursor.execute('''
            INSERT INTO gitgud
            VALUES (%s, NULL, NULL, %s)
        ''', (str(user_id), str(all_stats)))

    @staticmethod
    def get_active_problem(user_id: int) -> Optional[tuple[str, str]]:
        db.cursor.execute('''
            SELECT prob_name, prob_url FROM gitlog
            WHERE user_id = %s AND status = 'Ongoing'
        ''', (str(user_id),))

        res = db.cursor.fetchone()
        if not res: return None
        return {'name': res[0], 'url': res[1]}
    
    @staticmethod
    def next_tag(user_id: int) -> str:
        info = gitguddb.get_info(user_id)
        
        prev_tag = info['prev_tag']
        curr_tag = info['curr_tag']
        if curr_tag != prev_tag: return curr_tag

        while True:
            res = random.choice(GITGUD_TAGS)
            if res != curr_tag: return res
            
    @staticmethod
    def set_active_prob(user_id: int, prob: Problem, tag: str):
        prev_tag = gitguddb.get_info(user_id)['curr_tag']
        issue_time = str(int(time.time()))

        db.cursor.execute('''
            UPDATE gitgud
            SET
                prev_tag = %s,
                curr_tag = %s
            WHERE user_id = %s
        ''', (prev_tag, tag, str(user_id)))

        db.cursor.execute('''
            INSERT INTO gitlog
            VALUES (%s, %s, %s, %s, %s, %s, NULL, %s)
        ''', (str(user_id), prob.long_name, prob.url,
              tag, prob.rating, issue_time, 'Ongoing'))
        
    @staticmethod
    def change_log_status(user_id: int, status: str):
        db.cursor.execute('''
            UPDATE gitlog
            SET status = %s, finish_time = %s
            WHERE user_id = %s AND status = 'Ongoing'
        ''', (status, str(int(time.time())), str(user_id)))
        
    @staticmethod
    def end(user_id: int, w: bool) -> int:
        info = gitguddb.get_info(user_id)
        tag, stats = info['curr_tag'], info['statistics']
        elo, rr, tries, flawless, streak, rankup = stats[tag]

        delta = -max(4, AVG_DELTA - 3*streak) + random.randint(-3, 3)
        if delta + rr < 0 and (rr > 0 or elo == 800): delta = -rr
        if w: delta = max(4, AVG_DELTA + 3*streak) + random.randint(-3, 3)

        rr += delta
        if w: flawless += 1
        else: rankup = flawless = 0
        if rr >= MAX_RR:
            rr -= MAX_RR; elo += 100
            if rankup == 2 and random.random() < 0.8:
                elo += 100
                delta += 80
            else:
                rankup += 1
        elif rr < 0: elo -= 100; rr += MAX_RR

        tries += 1
        if tries < INITIAL_TRIES:
            if w: streak += 2
            else: streak -= 4
            streak = max(-12, min(10, streak))
        else:
            if w: streak += 1
            else: streak -= 2
            streak = max(-5, min(5, streak))

        stats[tag] = [elo, rr, tries, flawless, streak, rankup]
        db.cursor.execute('''
            UPDATE gitgud
            SET statistics = %s
            WHERE user_id = %s
        ''', (str(stats), str(user_id)))

        return delta
    
    @staticmethod
    def get_info(user_id: int) -> Optional[dict]:
        db.cursor.execute('''
            SELECT * FROM gitgud
            WHERE user_id = %s
        ''', (str(user_id),))

        res = db.cursor.fetchone()
        if not res: return None
        return {
            'prev_tag': res[1],
            'curr_tag': res[2],
            'statistics': literal_eval(res[3])
        }
        

    @staticmethod
    def get_log(user_id: int) -> list[dict[str]]:
        db.cursor.execute("""
            SELECT * FROM gitlog
            WHERE user_id = %s
            ORDER BY issue_time DESC
        """, (str(user_id),))

        return [
            {
                'name': res[1],
                'tag': res[3],
                'rating': res[4],
                'time_spent': int(res[6]) - int(res[5]) if res[7] == "Ok" else None,
                'status': res[7]
            }
            for res in db.cursor.fetchall()
        ]
    

    @staticmethod
    def get_last_log(user_id: int) -> dict[str]:
        db.cursor.execute("""
            SELECT * FROM gitlog
            WHERE user_id = %s
            ORDER BY issue_time DESC
        """, (str(user_id),))

        res = db.cursor.fetchone()

        return {
            'name': res[1],
            'tag': res[3],
            'rating': res[4],
            'time_spent': int(res[6]) - int(res[5]) if res[7] == "Ok" else None,
            'status': res[7]
        }
import time
import random
import logging
import psycopg2

from typing import Optional
from ast import literal_eval
from util.cache import userdat
from util.components import User, Problem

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
            CREATE TABLE IF NOT EXISTS cf_profile (
                user_id             TEXT,
                handle              TEXT,
                first_name          TEXT,
                last_name           TEXT,
                country             TEXT,
                city                TEXT,
                organization        TEXT,
                contribution        INTEGER,
                rating              INTEGER,
                maxRating           INTEGER,
                last_online_time    INTEGER,
                registration_time   INTEGER,
                friend_of_count     INTEGER,
                title_photo         TEXT
            )
        ''')
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS gitgud (
                user_id             TEXT,
                prev_tag            TEXT,
                curr_tag            TEXT,
                stats               TEXT,
                active_prob         TEXT,
                active_prob_url     TEXT,
                issue_time          TEXT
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
    
def remove_handle(handle: str):
    query = '''
        DELETE FROM cf_profile
        WHERE handle = %s
    '''
    db.cursor.execute(query, (handle,))

    cfuser = userdat.get(handle=handle)
    if cfuser: userdat.users.remove(cfuser[0])
    

def fetch_handle(user_id: int) -> Optional[str]:
    query = '''
        SELECT handle FROM cf_profile
        WHERE user_id = %s
    '''
    db.cursor.execute(query, (str(user_id),))

    handle = db.cursor.fetchone()
    return handle[0] if handle else None


def set_handle(user_id: int, user: User):
    handle = fetch_handle(user_id=user_id)
    if handle: remove_handle(handle=handle)

    query = '''
        INSERT INTO cf_profile
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    '''
    db.cursor.execute(query, (str(user_id), user.handle, user.firstName, user.lastName,
                              user.country, user.city, user.organization, user.contribution,
                              user.rating, user.maxRating, user.lastOnlineTimeSeconds,
                              user.registrationTimeSeconds, user.friendOfCount, user.titlePhoto))

    userdat.users.append(user)


def fetchall() -> list[User]:
    db.cursor.execute('SELECT * from cf_profile')

    tmp = db.cursor.fetchall()
    return [User(x[1], x[2], x[3], x[4], x[5], x[6], x[7], x[8],
                 x[9], x[10], x[11], x[12], x[13]) for x in tmp]


def fetchall_pairs() -> list[tuple[int, str]]:
    db.cursor.execute('SELECT user_id, handle from cf_profile')

    tmp = db.cursor.fetchall()
    return [(int(x[0]), x[1]) for x in tmp]



#-------------------#
# gitgud db methods #
#-------------------#

MAX_RR = 80
AVG_DELTA = 20
INITIAL_TRIES = 10
GITGUD_TAGS = ["probabilities", "brute force", "geometry", "combinatorics", "graphs",
               "interactive", "matrices", "data structures", "strings", "dp", "math"]

class gitgud:
    @staticmethod
    def new_user(user_id: int, initial_rating: int):
        query = '''
            INSERT INTO gitgud (user_id, stats)
            VALUES (%s, %s)
        '''

        tag_stats = [initial_rating, 0, 0, 0, 0, 0]
        all_stats = {tag: tag_stats for tag in GITGUD_TAGS}

        db.cursor.execute(query, (str(user_id), str(all_stats)))


    @staticmethod
    def registered(user_id: int) -> bool:
        query = '''
            SELECT user_id FROM gitgud
            WHERE user_id = %s
        '''
        db.cursor.execute(query, (str(user_id),))

        res = db.cursor.fetchone()
        return True if res else False
    

    @staticmethod
    def set_active_prob(user_id: int, prob: Problem, tag: str):
        query = '''
            SELECT curr_tag FROM gitgud
            WHERE user_id = %s
        '''
        db.cursor.execute(query, (str(user_id),))

        prev_tag = db.cursor.fetchone()

        query = '''
            UPDATE gitgud
            SET
                prev_tag = %s,
                curr_tag = %s,
                active_prob = %s,
                active_prob_url = %s,
                issue_time = %s
            WHERE user_id = %s
        '''

        issue_time = str(int(time.time()))
        db.cursor.execute(query, (prev_tag, tag, prob.long_name, prob.url, issue_time, str(user_id)))

    @staticmethod
    def get_active_prob(user_id: int) -> (Optional[str], Optional[str]):
        query = '''
            SELECT active_prob, active_prob_url FROM gitgud
            WHERE user_id = %s
        '''
        db.cursor.execute(query, (str(user_id),))

        return db.cursor.fetchone()
    
    @staticmethod
    def get_tag(user_id: int) -> str:
        query = '''
            SELECT curr_tag FROM gitgud
            WHERE user_id = %s
        '''
        db.cursor.execute(query, (str(user_id),))

        tag, = db.cursor.fetchone()
        return tag
    
    @staticmethod
    def next_tag(user_id: int) -> str:
        query = '''
            SELECT prev_tag, curr_tag FROM gitgud
            WHERE user_id = %s
        '''
        db.cursor.execute(query, (str(user_id),))

        prev_tag, curr_tag = db.cursor.fetchone()
        if curr_tag != prev_tag: return curr_tag

        while True:
            next_tag = random.choice(GITGUD_TAGS)
            if next_tag != curr_tag:
                return next_tag
            
            
    @staticmethod
    def get_stats(user_id: int) -> dict:
        query = '''
            SELECT stats FROM gitgud
            WHERE user_id = %s
        '''
        db.cursor.execute(query, (str(user_id),))

        stats, = db.cursor.fetchone()
        return literal_eval(stats)
    
    @staticmethod
    def get_issue_time(user_id: int) -> int:
        query = '''
            SELECT issue_time FROM gitgud
            WHERE user_id = %s
        '''
        db.cursor.execute(query, (str(user_id),))

        res, = db.cursor.fetchone()
        return int(res)
    
    @staticmethod
    def write_log(user_id: int, handle: str, status: str):
        tag = gitgud.get_tag(user_id)
        finish_time = int(time.time())
        rating = gitgud.get_stats(user_id)[tag][0]
        issue_time = gitgud.get_issue_time(user_id)
        prob_name, prob_url = gitgud.get_active_prob(user_id)
        
        query = '''
            INSERT INTO gitlog
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        '''
        db.cursor.execute(query, (str(user_id), prob_name, prob_url, tag,
                                  rating, issue_time, finish_time, status))
        
    @staticmethod
    def change_log_status(user_id: int, status: str):
        query = '''
            UPDATE gitlog
            SET status = %s
            WHERE user_id = %s
        '''
        db.cursor.execute(query, (status, user_id))
        
    @staticmethod
    def reset_challenge(user_id: int):
        query = '''
            UPDATE gitgud
            SET
                active_prob = NULL,
                active_prob_url = NULL
            WHERE user_id = %s
        '''
        db.cursor.execute(query, (str(user_id),))
    
    @staticmethod
    def ok(user_id: int) -> tuple[int, bool]:
        tag = gitgud.get_tag(user_id)
        stats = gitgud.get_stats(user_id)
        elo, rr, tries, flawless, streak, rankup = stats[tag]

        double_rankup = False
        delta = max(4, AVG_DELTA + 3*streak) + random.randint(-3, 3)

        rr += delta
        if rr >= MAX_RR:
            rr -= MAX_RR; elo += 100
            if rankup == 2:
                double_rankup = random.random() < 0.8
                if double_rankup: elo += 100
            else:
                rankup += 1
        flawless += 1

        tries += 1
        if tries < INITIAL_TRIES:
            streak = min(10, streak + 2)
        else:
            streak += 1
            streak = max(-5, min(5, streak))

        query = '''
            UPDATE gitgud
            SET stats = %s
            WHERE user_id = %s
        '''

        stats[tag] = [elo, rr, tries, flawless, streak, rankup]
        db.cursor.execute(query, (str(stats), str(user_id)))

        return (delta, double_rankup)
    
    @staticmethod
    def fail(user_id: int) -> int:
        tag = gitgud.get_tag(user_id)
        stats = gitgud.get_stats(user_id)
        elo, rr, tries, _, streak, _ = stats[tag]

        delta = -max(4, AVG_DELTA - 3*streak) + random.randint(-3, 3)

        if rr != 0:
            rr = max(0, rr + delta)
        else:
            rr = MAX_RR + delta
            elo -= 100

        tries += 1
        if tries < INITIAL_TRIES:
            streak = max(-12, streak - 4)
        else:
            streak -= 2
            streak = max(-5, min(5, streak))

        query = '''
            UPDATE gitgud
            SET stats = %s
            WHERE user_id = %s
        '''

        stats[tag] = [elo, rr, tries, 0, streak, 0]
        db.cursor.execute(query, (str(stats), str(user_id)))

        return delta

    @staticmethod
    def get_log(user_id: int) -> list[dict[str]]:
        query = """
            SELECT * FROM gitlog
            WHERE user_id = %s
            ORDER BY issue_time DESC
        """
        
        db.cursor.execute(query, (str(user_id),))
        res = db.cursor.fetchall()

        return [
            {
                'prob_name': rcd[1],
                'tag': rcd[3],
                'rating': rcd[4],
                'time_spent': int(rcd[6]) - int(rcd[5]),
                'status': rcd[7]
            }
            for rcd in res
        ]

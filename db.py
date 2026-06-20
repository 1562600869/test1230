import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wildlife.db')

VALID_CATEGORIES = ('鸟类', '兽类', '爬行类', '两栖类')
VALID_INJURY_CAUSES = ('车祸', '猎捕', '疾病', '不明')
VALID_STATUSES = ('救治中', '待放归', '已放归', '已死亡')

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_conn()
    c = conn.cursor()
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS animals (
            id TEXT PRIMARY KEY,
            species TEXT NOT NULL,
            category TEXT NOT NULL CHECK(category IN ('鸟类', '兽类', '爬行类', '两栖类')),
            injury_cause TEXT NOT NULL CHECK(injury_cause IN ('车祸', '猎捕', '疾病', '不明')),
            arrival_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT '救治中' CHECK(status IN ('救治中', '待放归', '已放归', '已死亡'))
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS treatment_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL,
            treatment_date TEXT NOT NULL,
            measures TEXT NOT NULL,
            veterinarian TEXT NOT NULL,
            cost INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (animal_id) REFERENCES animals(id)
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS release_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL,
            release_date TEXT NOT NULL,
            FOREIGN KEY (animal_id) REFERENCES animals(id)
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS death_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL,
            death_date TEXT NOT NULL,
            death_cause TEXT NOT NULL,
            FOREIGN KEY (animal_id) REFERENCES animals(id)
        )
    ''')
    
    conn.commit()
    conn.close()

def add_animal(animal_id, species, category, injury_cause, arrival_date):
    if category not in VALID_CATEGORIES:
        return False, f'无效的类别，可选值：{"/".join(VALID_CATEGORIES)}'
    if injury_cause not in VALID_INJURY_CAUSES:
        return False, f'无效的受伤原因，可选值：{"/".join(VALID_INJURY_CAUSES)}'

    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute(
            'INSERT INTO animals (id, species, category, injury_cause, arrival_date, status) VALUES (?, ?, ?, ?, ?, ?)',
            (animal_id, species, category, injury_cause, arrival_date, '救治中')
        )
        conn.commit()
    except sqlite3.IntegrityError as e:
        conn.close()
        return False, str(e)
    conn.close()
    return True, '添加成功'

def get_animals(status=None):
    conn = get_conn()
    c = conn.cursor()
    if status:
        c.execute('SELECT * FROM animals WHERE status = ? ORDER BY arrival_date DESC', (status,))
    else:
        c.execute('SELECT * FROM animals ORDER BY arrival_date DESC')
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_animal_by_id(animal_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT * FROM animals WHERE id = ?', (animal_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None

def update_animal_status(animal_id, status):
    conn = get_conn()
    c = conn.cursor()
    c.execute('UPDATE animals SET status = ? WHERE id = ?', (status, animal_id))
    conn.commit()
    affected = c.rowcount
    conn.close()
    return affected > 0

def add_treatment_record(animal_id, treatment_date, measures, veterinarian, cost):
    animal = get_animal_by_id(animal_id)
    if not animal:
        return False, '动物不存在'
    if animal['status'] != '救治中':
        return False, '只有救治中状态的动物才能添加救治记录'
    
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        'INSERT INTO treatment_records (animal_id, treatment_date, measures, veterinarian, cost) VALUES (?, ?, ?, ?, ?)',
        (animal_id, treatment_date, measures, veterinarian, cost)
    )
    conn.commit()
    conn.close()
    return True, '添加成功'

def get_treatment_records(animal_id=None):
    conn = get_conn()
    c = conn.cursor()
    if animal_id:
        c.execute('SELECT * FROM treatment_records WHERE animal_id = ? ORDER BY treatment_date DESC', (animal_id,))
    else:
        c.execute('SELECT * FROM treatment_records ORDER BY treatment_date DESC')
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def register_release(animal_id, release_date):
    animal = get_animal_by_id(animal_id)
    if not animal:
        return False, '动物不存在'
    if animal['status'] != '待放归':
        return False, '只有待放归状态的动物才能登记放归'
    
    conn = get_conn()
    try:
        with conn:
            c = conn.cursor()
            c.execute('INSERT INTO release_records (animal_id, release_date) VALUES (?, ?)', (animal_id, release_date))
            c.execute("UPDATE animals SET status = '已放归' WHERE id = ?", (animal_id,))
    except Exception as e:
        conn.close()
        return False, str(e)
    conn.close()
    return True, '放归登记成功'

def register_death(animal_id, death_date, death_cause):
    animal = get_animal_by_id(animal_id)
    if not animal:
        return False, '动物不存在'
    if animal['status'] not in ('救治中', '待放归'):
        return False, '只有救治中和待放归状态的动物才能记录死亡'
    
    conn = get_conn()
    try:
        with conn:
            c = conn.cursor()
            c.execute(
                'INSERT INTO death_records (animal_id, death_date, death_cause) VALUES (?, ?, ?)',
                (animal_id, death_date, death_cause)
            )
            c.execute("UPDATE animals SET status = '已死亡' WHERE id = ?", (animal_id,))
    except Exception as e:
        conn.close()
        return False, str(e)
    conn.close()
    return True, '死亡记录成功'

def get_monthly_category_stats():
    now = datetime.now()
    month_start = now.strftime('%Y-%m') + '-01'
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "SELECT category, COUNT(*) as count FROM animals WHERE arrival_date >= ? GROUP BY category",
        (month_start,)
    )
    rows = c.fetchall()
    conn.close()
    result = {}
    for row in rows:
        result[row['category']] = row['count']
    return result

def get_active_animals():
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "SELECT * FROM animals WHERE status IN ('救治中', '待放归') ORDER BY status, arrival_date DESC"
    )
    rows = c.fetchall()
    conn.close()
    return [dict(row) for row in rows]

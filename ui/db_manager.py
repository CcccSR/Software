"""数据库访问与认证模块。

这个文件负责：
1. 建立 SQLite 连接
2. 初始化数据表
3. 用户认证与密码管理
4. 审计日志记录

使用途径：
- 程序启动时由 main.py 调用 init_db()
- 登录窗口调用 authenticate_user()
- 用户管理窗口调用 create_user() / update_user_role() / set_user_active() / delete_user()
- 业务按钮在写库后调用 log_action() 记录操作
"""

import base64
import hashlib
import os
import secrets
import sqlite3

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "lung_nodule.db",
)


def get_conn():
    """???????????

    ?????
    - ???????????????
    - ??????????????????????????
    """
    conn = sqlite3.connect(DB_PATH)
    # The current Windows environment is sensitive to SQLite's default journal files.
    # These pragmas keep writes in memory while still preserving normal commit behavior.
    conn.execute("PRAGMA journal_mode=MEMORY")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def hash_password(password, salt=None):
    """???????????

    ?????
    - ???????????
    - ??????????????????
    """
    if salt is None:
        salt = secrets.token_bytes(16)
    elif isinstance(salt, str):
        salt = base64.b64decode(salt.encode("utf-8"))

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        100000,
    )
    return base64.b64encode(salt).decode("utf-8"), base64.b64encode(digest).decode("utf-8")


def verify_password(password, salt_b64, hash_b64):
    """???????????????????

    ?????
    - ????
    - ??????????????
    """
    _, candidate = hash_password(password, salt_b64)
    return candidate == hash_b64


def _column_exists(cur, table_name, column_name):
    """????????????????

    ?????
    - `init_db()` ??????????????
    """
    cur.execute(f"PRAGMA table_info({table_name})")
    return any(row[1] == column_name for row in cur.fetchall())


def log_action(username, action, detail="", target_type="", target_id=None):
    """?????????

    ?????
    - ???????????
    - ???????????????? Excel ???????
    """
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO audit_log (username, action, detail, target_type, target_id)
        VALUES (?, ?, ?, ?, ?)
        """,
        (username, action, detail, target_type, target_id),
    )
    conn.commit()
    conn.close()


def authenticate_user(username, password):
    """????????????????

    ?????
    - ????? `LoginDialog.handle_login()` ??
    - ??????????????????
    """
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, username, password_hash, salt, role, is_active, must_change_password
        FROM users WHERE username=?
        """,
        (username,),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return None

    if row[5] == 0:
        conn.close()
        return None

    if not verify_password(password, row[3], row[2]):
        conn.close()
        return None

    cur.execute(
        "UPDATE users SET last_login=CURRENT_TIMESTAMP WHERE username=?",
        (username,),
    )
    conn.commit()
    conn.close()
    try:
        log_action(row[1], "login_success", "登录成功", "user", row[0])
    except Exception:
        pass

    return {
        "id": row[0],
        "username": row[1],
        "role": row[4],
        "must_change_password": bool(row[6]),
    }


def _set_password(username, password, must_change_password):
    """?????????

    ?????
    - `reset_user_password()`
    - `set_user_password()`
    - `change_password()`
    """
    salt, pwd = hash_password(password)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE users
        SET password_hash=?, salt=?, must_change_password=?
        WHERE username=?
        """,
        (pwd, salt, 1 if must_change_password else 0, username),
    )
    if cur.rowcount == 0:
        conn.close()
        raise ValueError("用户不存在")
    conn.commit()
    conn.close()


def create_user(username, password, role="doctor", email=None, phone=None, actor_username="system"):
    """????????

    ?????
    - ???????????????????
    """
    username = (username or "").strip()
    if not username:
        raise ValueError("用户名不能为空")
    if role not in ("nurse", "doctor", "admin"):
        raise ValueError("非法角色")

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM users WHERE username=?", (username,))
    if cur.fetchone():
        conn.close()
        raise ValueError("用户名已存在")

    salt, pwd = hash_password(password)
    cur.execute(
        """
        INSERT INTO users
        (username, password_hash, salt, role, email, phone, is_active, must_change_password)
        VALUES (?, ?, ?, ?, ?, ?, 1, 1)
        """,
        (username, pwd, salt, role, email, phone),
    )
    conn.commit()
    conn.close()
    try:
        log_action(actor_username or "system", "create_user", f"创建用户 {username}，角色为 {role}", "user", username)
    except Exception:
        pass
    return True


def list_users():
    """???????

    ?????
    - ?????????????
    """
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, username, role, email, phone, is_active, created_at, last_login, must_change_password
        FROM users
        ORDER BY id ASC
        """
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "id": r[0],
            "username": r[1],
            "role": r[2],
            "email": r[3],
            "phone": r[4],
            "is_active": bool(r[5]),
            "created_at": r[6],
            "last_login": r[7],
            "must_change_password": bool(r[8]),
        }
        for r in rows
    ]


def list_audit_logs(limit=500, username=None, action=None):
    """??????????

    ?????
    - ?????????????
    """
    conn = get_conn()
    cur = conn.cursor()
    sql = """
        SELECT id, username, action, detail, target_type, target_id, created_at
        FROM audit_log
        WHERE 1=1
    """
    params = []
    if username:
        sql += " AND username LIKE ?"
        params.append(f"%{username.strip()}%")
    if action:
        sql += " AND action LIKE ?"
        params.append(f"%{action.strip()}%")
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(int(limit))
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "id": r[0],
            "username": r[1],
            "action": r[2],
            "detail": r[3],
            "target_type": r[4],
            "target_id": r[5],
            "created_at": r[6],
        }
        for r in rows
    ]


def update_user_role(user_id, role, actor_username="system"):
    """??????????

    ?????
    - ??????????????????
    """
    if role not in ("nurse", "doctor", "admin"):
        raise ValueError("非法角色")

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT username FROM users WHERE id=?", (user_id,))
    target_row = cur.fetchone()
    cur.execute("UPDATE users SET role=? WHERE id=?", (role, user_id))
    if cur.rowcount == 0:
        conn.close()
        raise ValueError("用户不存在")
    conn.commit()
    conn.close()
    try:
        target_name = target_row[0] if target_row else str(user_id)
        log_action(actor_username or "system", "update_role", f"将用户 {target_name} 的角色调整为 {role}", "user", user_id)
    except Exception:
        pass


def set_user_active(user_id, is_active, actor_username="system"):
    """??????????

    ?????
    - ???????????/???????
    """
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT username FROM users WHERE id=?", (user_id,))
    target_row = cur.fetchone()
    cur.execute("UPDATE users SET is_active=? WHERE id=?", (1 if is_active else 0, user_id))
    if cur.rowcount == 0:
        conn.close()
        raise ValueError("用户不存在")
    conn.commit()
    conn.close()
    try:
        target_name = target_row[0] if target_row else str(user_id)
        action_text = "启用" if is_active else "停用"
        log_action(actor_username or "system", "set_user_active", f"{action_text}用户 {target_name}", "user", user_id)
    except Exception:
        pass


def delete_user(user_id, actor_username="system"):
    """????????????????????

    ?????
    - ??????????????????
    """
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        "SELECT id, username, role, is_active FROM users WHERE id=?",
        (user_id,),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        raise ValueError("用户不存在")

    username = row[1]
    role = row[2]
    is_active = bool(row[3])

    if role == "admin" and is_active:
        cur.execute(
            "SELECT COUNT(*) FROM users WHERE role='admin' AND is_active=1 AND id<>?",
            (user_id,),
        )
        if cur.fetchone()[0] == 0:
            conn.close()
            raise ValueError("不能删除或禁用最后一个管理员账号")

    # Accounts with historical traces should be preserved for auditability.
    cur.execute(
        """
        SELECT EXISTS(SELECT 1 FROM patient_visit WHERE operator_username=?)
            OR EXISTS(
                SELECT 1
                FROM audit_log
                WHERE username=?
                  AND action NOT IN ('create_user', 'delete_user')
            )
            OR EXISTS(
                SELECT 1
                FROM audit_log
                WHERE target_type='user'
                  AND (target_id=? OR target_id=?)
                  AND action NOT IN ('create_user', 'delete_user')
            )
        """,
        (username, username, username, str(user_id)),
    )
    has_history = bool(cur.fetchone()[0])

    if has_history:
        cur.execute("UPDATE users SET is_active=0 WHERE id=?", (user_id,))
        conn.commit()
        conn.close()
        try:
            log_action(actor_username or "system", "delete_user", f"尝试删除用户 {username}，因存在历史记录改为停用", "user", user_id)
        except Exception:
            pass
        return "disabled"

    cur.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()
    try:
        log_action(actor_username or "system", "delete_user", f"删除用户 {username}", "user", user_id)
    except Exception:
        pass
    return "deleted"


def reset_user_password(username, new_password, actor_username="system"):
    """?????????????

    ?????
    - ??????????????????
    """
    username = (username or "").strip()
    if not username:
        raise ValueError("用户名不能为空")
    if len(new_password) < 6:
        raise ValueError("密码至少 6 位")

    _set_password(username, new_password, must_change_password=True)
    try:
        log_action(actor_username or "system", "reset_password", f"重置用户 {username} 的密码", "user", username)
    except Exception:
        pass


def set_user_password(username, new_password, must_change_password=False):
    """?????????????

    ?????
    - ?????????????????
    """
    username = (username or "").strip()
    if not username:
        raise ValueError("用户名不能为空")
    if len(new_password) < 6:
        raise ValueError("密码至少 6 位")

    _set_password(username, new_password, must_change_password=must_change_password)
    try:
        log_action(username, "set_password", f"must_change={must_change_password}", "user", username)
    except Exception:
        pass


def clear_must_change_password(username):
    """?????????????

    ?????
    - ???????????????????
    """
    username = (username or "").strip()
    if not username:
        raise ValueError("用户名不能为空")

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "UPDATE users SET must_change_password=0 WHERE username=?",
        (username,),
    )
    if cur.rowcount == 0:
        conn.close()
        raise ValueError("用户不存在")
    conn.commit()
    conn.close()


def change_password(username, old_password, new_password):
    """????????????

    ?????
    - ????????????????????
    - ????????????????
    """
    username = (username or "").strip()
    if not username:
        raise ValueError("用户名不能为空")
    if len(new_password) < 6:
        raise ValueError("密码至少 6 位")

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT password_hash, salt, is_active FROM users WHERE username=?",
        (username,),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        raise ValueError("用户不存在")
    if row[2] == 0:
        conn.close()
        raise ValueError("账号已被禁用")
    if not verify_password(old_password, row[1], row[0]):
        conn.close()
        raise ValueError("旧密码错误")

    conn.close()
    _set_password(username, new_password, must_change_password=False)
    try:
        log_action(username, "change_password", "用户自行修改密码", "user", username)
    except Exception:
        pass


def init_db():
    """????????????????

    ?????
    - ?????? `main.py` ????
    """
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS patient_master (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            gender INTEGER,
            birth_date TEXT,
            medical_record_no TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS patient_visit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            operator_username TEXT,
            age REAL,
            smoking INTEGER,
            personal_tumor INTEGER,
            family_tumor INTEGER,
            diabetes INTEGER,
            nodule_long REAL,
            nodule_short REAL,
            location INTEGER,
            upper_lobe INTEGER,
            calcification INTEGER,
            lobulation INTEGER,
            burr INTEGER,
            margin INTEGER,
            vacuole INTEGER,
            pleural INTEGER,
            bronchial INTEGER,
            vascular INTEGER,
            density INTEGER,
            malignancy_prob REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (patient_id) REFERENCES patient_master(id)
        )
        """
    )

    if not _column_exists(cur, "patient_visit", "operator_username"):
        cur.execute("ALTER TABLE patient_visit ADD COLUMN operator_username TEXT")

    if not _column_exists(cur, "patient_master", "birth_date"):
        cur.execute("ALTER TABLE patient_master ADD COLUMN birth_date TEXT")
    if not _column_exists(cur, "patient_master", "medical_record_no"):
        cur.execute("ALTER TABLE patient_master ADD COLUMN medical_record_no TEXT")

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'doctor',
            email TEXT,
            phone TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            must_change_password INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP
        )
        """
    )

    if not _column_exists(cur, "users", "email"):
        cur.execute("ALTER TABLE users ADD COLUMN email TEXT")
    if not _column_exists(cur, "users", "phone"):
        cur.execute("ALTER TABLE users ADD COLUMN phone TEXT")
    if not _column_exists(cur, "users", "must_change_password"):
        cur.execute("ALTER TABLE users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 1")

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            action TEXT NOT NULL,
            detail TEXT,
            target_type TEXT,
            target_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_patient_master_medical_record_no ON patient_master(medical_record_no)")

    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        salt, pwd = hash_password("admin123")
        cur.execute(
            """
            INSERT INTO users (username, password_hash, salt, role, is_active, must_change_password)
            VALUES (?, ?, ?, ?, 1, 1)
            """,
            ("admin", pwd, salt, "admin"),
        )

    conn.commit()
    conn.close()

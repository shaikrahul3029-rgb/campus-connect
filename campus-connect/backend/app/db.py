"""Small PostgreSQL layer on libpq (the official C client). All values are sent as bound
parameters ($1, $2 ...), never spliced into SQL. Table/column names only come from code."""
import ctypes as C
import ctypes.util
import glob
import json
import os
import queue
from contextlib import contextmanager
from contextvars import ContextVar

from . import config

def _load_libpq():
    if path := os.getenv("LIBPQ_PATH"):
        return C.CDLL(path)
    if os.name == "nt":  # Windows: libpq.dll lives in PostgreSQL's bin folder
        for folder in sorted(glob.glob(r"C:\Program Files\PostgreSQL\*\bin"), reverse=True):
            os.add_dll_directory(folder)
            return C.CDLL(os.path.join(folder, "libpq.dll"))
    return C.CDLL(ctypes.util.find_library("pq") or "libpq.so.5")


_lib = _load_libpq()
for name, res, args in [
    ("PQconnectdb", C.c_void_p, [C.c_char_p]), ("PQstatus", C.c_int, [C.c_void_p]),
    ("PQerrorMessage", C.c_char_p, [C.c_void_p]), ("PQfinish", None, [C.c_void_p]),
    ("PQexec", C.c_void_p, [C.c_void_p, C.c_char_p]),
    ("PQexecParams", C.c_void_p, [C.c_void_p, C.c_char_p, C.c_int, C.c_void_p, C.POINTER(C.c_char_p), C.c_void_p, C.c_void_p, C.c_int]),
    ("PQresultStatus", C.c_int, [C.c_void_p]), ("PQresultErrorField", C.c_char_p, [C.c_void_p, C.c_int]),
    ("PQntuples", C.c_int, [C.c_void_p]), ("PQnfields", C.c_int, [C.c_void_p]),
    ("PQfname", C.c_char_p, [C.c_void_p, C.c_int]), ("PQftype", C.c_uint, [C.c_void_p, C.c_int]),
    ("PQgetvalue", C.c_char_p, [C.c_void_p, C.c_int, C.c_int]), ("PQgetisnull", C.c_int, [C.c_void_p, C.c_int, C.c_int]),
    ("PQclear", None, [C.c_void_p]),
]:
    fn = getattr(_lib, name)
    fn.restype, fn.argtypes = res, args


class DBError(Exception):
    def __init__(self, message, code=""):
        super().__init__(message)
        self.code = code


def _timestamp(v):
    v = v.replace(" ", "T")
    return v + ":00" if len(v) > 3 and v[-3] in "+-" else v


_CONVERT = {16: lambda v: v == "t", 20: int, 21: int, 23: int, 700: float, 701: float, 1700: float,
            114: json.loads, 3802: json.loads, 1083: lambda v: v[:5], 1184: _timestamp}
_pool: "queue.LifoQueue[int]" = queue.LifoQueue()
_current: ContextVar = ContextVar("conn", default=None)


def _connect():
    conn = _lib.PQconnectdb(config.DATABASE_URL.encode())
    if _lib.PQstatus(conn) != 0:
        msg = _lib.PQerrorMessage(conn).decode()
        _lib.PQfinish(conn)
        raise DBError("Database connection failed: " + msg)
    _lib.PQclear(_lib.PQexec(conn, b"SET client_encoding TO 'UTF8'; SET timezone TO 'UTC'; SET client_min_messages TO warning"))
    return conn


@contextmanager
def connection():
    if _current.get() is not None:
        yield _current.get()
        return
    try:
        conn = _pool.get_nowait()
    except queue.Empty:
        conn = _connect()
    token = _current.set(conn)
    try:
        yield conn
    finally:
        _current.reset(token)
        if _lib.PQstatus(conn) == 0 and _pool.qsize() < 10:
            _pool.put(conn)
        else:
            _lib.PQfinish(conn)


@contextmanager
def transaction():
    with connection():
        q("BEGIN")
        try:
            yield
        except BaseException:
            q("ROLLBACK")
            raise
        q("COMMIT")


def _encode(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return b"t" if v else b"f"
    if isinstance(v, (dict, list)):
        return json.dumps(v).encode()
    text = str(v)
    if "\x00" in text:
        raise DBError("Invalid character in input", "22021")
    return text.encode()


def _read(conn, res):
    try:
        if _lib.PQresultStatus(res) not in (1, 2):
            code = (_lib.PQresultErrorField(res, ord("C")) or b"").decode()
            msg = (_lib.PQresultErrorField(res, ord("M")) or _lib.PQerrorMessage(conn)).decode()
            raise DBError(msg, code)
        cols = [(_lib.PQfname(res, i).decode(), _CONVERT.get(_lib.PQftype(res, i))) for i in range(_lib.PQnfields(res))]
        rows = []
        for r in range(_lib.PQntuples(res)):
            row = {}
            for i, (name, conv) in enumerate(cols):
                if _lib.PQgetisnull(res, r, i):
                    row[name] = None
                else:
                    value = _lib.PQgetvalue(res, r, i).decode()
                    row[name] = conv(value) if conv else value
            rows.append(row)
        return rows
    finally:
        _lib.PQclear(res)


def q(sql, *params):
    with connection() as conn:
        values = (C.c_char_p * len(params))(*[_encode(p) for p in params])
        return _read(conn, _lib.PQexecParams(conn, sql.encode(), len(params), None, values, None, None, 0))


def one(sql, *params):
    rows = q(sql, *params)
    return rows[0] if rows else None


def script(sql):
    with connection() as conn:
        _read(conn, _lib.PQexec(conn, sql.encode()))


def insert(table, data):
    cols = ",".join(data)
    marks = ",".join(f"${i + 1}" for i in range(len(data)))
    return one(f"INSERT INTO {table} ({cols}) VALUES ({marks}) RETURNING *", *data.values())


def update(table, data, row_id, institution_id):
    sets = ",".join(f"{c}=${i + 1}" for i, c in enumerate(data))
    n = len(data)
    return one(f"UPDATE {table} SET {sets} WHERE id=${n + 1} AND institution_id=${n + 2} RETURNING *",
               *data.values(), row_id, institution_id)


def migrate():
    script((config.BASE / "app" / "schema.sql").read_text())

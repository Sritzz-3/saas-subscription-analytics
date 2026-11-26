import sqlite3
def test_sqlite_window_support():
 assert sqlite3.sqlite_version_info >= (3,25,0)

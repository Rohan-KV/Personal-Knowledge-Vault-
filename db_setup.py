import sqlite3
import os

def setup_userT():
    connection = sqlite3.connect("db/vault.db")
    c = connection.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TEXT)")
    connection.commit() 
    connection.close()

def setup_notesT():
    connection = sqlite3.connect("db/vault.db")
    c = connection.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS notes(
        id INTEGER PRIMARY KEY, 
        user_id INTEGER NOT NULL, 
        title TEXT NOT NULL, 
        content TEXT NOT NULL, 
        important INTEGER DEFAULT 0, 
        archived INTEGER DEFAULT 0, 
        created_at TEXT, 
        updated_at TEXT, 
        FOREIGN KEY(user_id) REFERENCES users(id)
    )""")
    connection.commit()
    connection.close()

def setup_tagsT():
    connection = sqlite3.connect("db/vault.db")
    c = connection.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS tags(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL)")
    connection.commit()
    connection.close()

def setup_note_tagsT():
    connection = sqlite3.connect("db/vault.db")
    c = connection.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS note_tags(
        note_id INTEGER, 
        tag_id INTEGER, 
        PRIMARY KEY(note_id, tag_id), 
        FOREIGN KEY(note_id) REFERENCES notes(id), 
        FOREIGN KEY(tag_id) REFERENCES tags(id)
    )""")
    connection.commit()
    connection.close()

def setup_db():
    os.makedirs("db", exist_ok=True)
    setup_userT()
    setup_notesT()
    setup_tagsT()
    setup_note_tagsT()

import mysql.connector

def get_db_connection():
    db = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",  # agar password hai to yahan daalo
        database="ai_cybershield"
    )
    return db

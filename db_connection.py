import mysql.connector
from mysql.connector import Error

def get_connection():
    try:
        return mysql.connector.connect(
            host="localhost",
            user="root",
            password="YOUR_MYSQL_PASSWORD",  # Change this
            database="banking_db"
        )
    except Error as exc:
        print("Database connection failed:", exc)
        return None

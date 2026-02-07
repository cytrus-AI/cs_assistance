import pymysql
import os
import time

def check_db():
    print("Checking DB connection...")
    try:
        conn = pymysql.connect(
            user="cs_user",
            password="cs_password",
            host="127.0.0.1",
            port=3306,
            database="cs_db"
        )
        print("SUCCESS: Connected to MariaDB!")
        conn.close()
        return True
    except Exception as e:
        print(f"FAILURE: {e}")
        return False

if __name__ == "__main__":
    check_db()

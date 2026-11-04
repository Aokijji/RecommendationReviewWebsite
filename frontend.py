# Database connection
from backend.database.connection import create_connection

db = create_connection()
cursor = db.cursor()

# run a SQL command = cursor.execute("sql statement")

cursor.execute("SELECT * FROM Movies")
result = cursor.fetchall()

for movie in result:
    print(movie)
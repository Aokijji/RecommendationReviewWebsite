import mysql.connector 

def create_connection(): 

    mydb = mysql.connector.connect(
        host="localhost",
        user="root",
        password="DanPhan2280!",
        database="rr_website"
    )

    return mydb
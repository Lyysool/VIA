import os
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv

load_dotenv()

def obtener_conexion():
    try:
        conexion = mysql.connector.connect(
            host=os.getenv("VIA_DB_HOST", "localhost"),
            database=os.getenv("VIA_DB_NAME", "via"),
            user=os.getenv("VIA_DB_USER", "root"),
            password=os.getenv("VIA_DB_PASSWORD", ""),
            port=int(os.getenv("VIA_DB_PORT", "3306"))
        )

        if conexion.is_connected():
            print("Conexión exitosa a la base de datos via")
            return conexion

    except Error as error:
        print(f"Error al conectar a la base de datos: {error}")
        return None
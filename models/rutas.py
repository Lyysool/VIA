from models.conexion import obtener_conexion
def obtener_rutas(destino=None):
    conexion = obtener_conexion()

    if conexion is None:
        return []

    cursor = None

    try:
        cursor = conexion.cursor(dictionary=True)
        consulta = "SELECT * FROM rutas"

        if destino:
            consulta += " WHERE LOWER(rutas.destinos) LIKE LOWER(%s)"
            cursor.execute(consulta, (f"%{destino}%",))
        else:
            cursor.execute(consulta)

        rutas = cursor.fetchall()
        return rutas

    except Exception as error:
        print(f"Error al obtener las rutas: {error}")
        return []

    finally:
        if cursor:
            cursor.close()

        conexion.close()
        
def obtener_paradas(ruta_id):
    conexion = obtener_conexion()
    if conexion is None:
        return []
    cursor = None
    try:
        cursor=conexion.cursor(dictionary=True)
        consulta = """SELECT paradas.*FROM recorridos INNER JOIN paradas ON recorridos.parada_id = paradas.id WHERE recorridos.ruta_id = %s ORDER BY recorridos.orden ASC"""
        cursor.execute(consulta, (ruta_id,))
        paradas = cursor.fetchall()
        return paradas
    except Exception as error:
        print(f"Error al obtener las paradas: {error}")
        return []
    finally:
        if cursor:
            cursor.close()
        conexion.close()

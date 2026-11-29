from models.conexion import obtener_conexion
from werkzeug.security import generate_password_hash, check_password_hash
def registrar_conductor(nombre, usuario, contrasena, unidad):
    conexion = obtener_conexion()

    if conexion is None:
        return False

    cursor = None

    try:
        cursor = conexion.cursor()

        contrasena_hash = generate_password_hash(contrasena)

        consulta = """
            INSERT INTO conductores
            (nombre, usuario, contrasena_hash, unidad)
            VALUES (%s, %s, %s, %s)
        """

        cursor.execute(
            consulta,
            (nombre, usuario, contrasena_hash, unidad)
        )

        conexion.commit()
        return True

    except Exception as error:
        print(f"Error al registrar conductor: {error}")
        return False

    finally:
        if cursor:
            cursor.close()

        conexion.close()
        

def iniciar_sesion(usuario, contrasena):
    conexion = obtener_conexion()

    if conexion is None:
        return None

    cursor = None

    try:
        cursor = conexion.cursor(dictionary=True)

        consulta = """
            SELECT *
            FROM conductores
            WHERE usuario = %s AND activo = TRUE
        """

        cursor.execute(consulta, (usuario,))
        conductor = cursor.fetchone()

        if conductor and check_password_hash(
            conductor["contrasena_hash"], contrasena
        ):
            return conductor

        return None

    except Exception as error:
        print(f"Error al iniciar sesión: {error}")
        return None

    finally:
        if cursor:
            cursor.close()

        conexion.close()
def iniciar_viaje(conductor_id, ruta_id):
    conexion = obtener_conexion()

    if conexion is None:
        return False

    cursor = None

    try:
        cursor = conexion.cursor()

        consulta = """
            SELECT id
            FROM viajes
            WHERE conductor_id = %s
            AND estado = 'activo'
        """

        cursor.execute(consulta, (conductor_id,))
        viaje_activo = cursor.fetchone()

        if viaje_activo:
            return False

        consulta = """
            INSERT INTO viajes (conductor_id, ruta_id)
            VALUES (%s, %s)
        """

        cursor.execute(consulta, (conductor_id, ruta_id))
        conexion.commit()

        return True

    except Exception as error:
        print(f"Error al iniciar viaje: {error}")
        return False

    finally:
        if cursor:
            cursor.close()

        conexion.close()


def finalizar_viaje(conductor_id):
    conexion = obtener_conexion()

    if conexion is None:
        return False

    cursor = None

    try:
        cursor = conexion.cursor()

        consulta = """
            UPDATE viajes
            SET fecha_fin = CURRENT_TIMESTAMP,
                estado = 'finalizado'
            WHERE conductor_id = %s
            AND estado = 'activo'
        """

        cursor.execute(consulta, (conductor_id,))
        conexion.commit()

        return cursor.rowcount > 0

    except Exception as error:
        print(f"Error al finalizar viaje: {error}")
        return False

    finally:
        if cursor:
            cursor.close()

        conexion.close()
        
def obtener_viaje_activo(conductor_id):
    conexion = obtener_conexion()

    if conexion is None:
        return None

    cursor = None

    try:
        cursor = conexion.cursor(dictionary=True)

        consulta = """
            SELECT *
            FROM viajes
            WHERE conductor_id = %s
            AND estado = 'activo'
            LIMIT 1
        """

        cursor.execute(consulta, (conductor_id,))
        return cursor.fetchone()

    except Exception as error:
        print(f"Error al consultar viaje activo: {error}")
        return None

    finally:
        if cursor:
            cursor.close()

        conexion.close()

def actualizar_ubicacion(viaje_id, latitud, longitud, precision):
    conexion = obtener_conexion()

    if conexion is None:
        return False

    cursor = None

    try:
        cursor = conexion.cursor()

        consulta = """
            INSERT INTO ubicaciones_viajes
                (viaje_id, latitud, longitud, precision_m, fecha_actualizacion)
            VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON DUPLICATE KEY UPDATE
                latitud = %s,
                longitud = %s,
                precision_m = %s,
                fecha_actualizacion = CURRENT_TIMESTAMP
        """

        cursor.execute(
            consulta,
            (
                viaje_id,
                latitud,
                longitud,
                precision,
                latitud,
                longitud,
                precision
            )
        )
        conexion.commit()

        return True

    except Exception as error:
        print(f"Error al actualizar ubicación: {error}")
        conexion.rollback()
        return False

    finally:
        if cursor:
            cursor.close()

        conexion.close()
        
def obtener_unidades_activas(ruta_id=None):
    conexion = obtener_conexion()
    
    if conexion is None:
        return []
    cursor =  None
    
    try:
        cursor = conexion.cursor (dictionary= True)
        consulta = """
            SELECT
                viajes.id AS viaje_id,
                conductores.nombre AS conductor,
                conductores.unidad AS unidad,
                rutas.id AS ruta_id,
                rutas.nombre AS ruta,
                ubicaciones_viajes.latitud AS latitud,
                ubicaciones_viajes.longitud AS longitud,
                ubicaciones_viajes.precision_m AS precision_gps,
                ubicaciones_viajes.fecha_actualizacion,
                ocupacion_actual.nivel AS ocupacion
            FROM viajes
            INNER JOIN conductores
                ON viajes.conductor_id = conductores.id
            INNER JOIN rutas
                ON viajes.ruta_id = rutas.id
            LEFT JOIN ubicaciones_viajes
                ON viajes.id = ubicaciones_viajes.viaje_id
            LEFT JOIN (
                SELECT viaje_id, MAX(id) AS ultimo_id
                FROM ocupacion
                GROUP BY viaje_id
            ) AS ultima_ocupacion
                ON ultima_ocupacion.viaje_id = viajes.id
            LEFT JOIN ocupacion AS ocupacion_actual
                ON ocupacion_actual.id = ultima_ocupacion.ultimo_id
            WHERE viajes.estado = 'activo'
        """
        if ruta_id is None:
            cursor.execute(consulta)
        else:
            consulta += " AND viajes.ruta_id = %s"
            cursor.execute(consulta, (ruta_id,))
        unidades= cursor.fetchall()
        return unidades
    except Exception as error:
        print(f"Error al consultar unidades activas: {error}")
        return[]
    finally:
        if cursor:
            cursor.close()
        conexion.close()
        
def actualizar_ocupacion (viaje_id,nivel):
    conexion = obtener_conexion()
    
    if conexion is None:
        return False
    cursor = None
    
    try:
        cursor= conexion.cursor()
        
        consulta = """INSERT INTO ocupacion (viaje_id, nivel) VALUES (%s, %s)"""
        
        cursor.execute (consulta, (viaje_id, nivel))
        conexion.commit()
        
        return True
    except Exception as error:
        print(f"Error al actualizar ocupacion: {error}")
        conexion.rollback()
        return False
    
    finally:
        if cursor:
            cursor.close()
            
        conexion.close()

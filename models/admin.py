from models.conexion import obtener_conexion
from werkzeug.security import generate_password_hash


def existe_usuario_conductor(usuario, excluir_id=None):
    conexion = obtener_conexion()

    if conexion is None:
        return None

    cursor = None

    try:
        cursor = conexion.cursor()
        consulta = "SELECT id FROM conductores WHERE usuario = %s"
        parametros = [usuario]

        if excluir_id is not None:
            consulta += " AND id <> %s"
            parametros.append(excluir_id)

        consulta += " LIMIT 1"
        cursor.execute(consulta, tuple(parametros))
        return cursor.fetchone() is not None
    except Exception:
        return None
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def listar_conductores(busqueda=""):
    conexion = obtener_conexion()

    if conexion is None:
        return []

    cursor = None

    try:
        cursor = conexion.cursor(dictionary=True)
        consulta = """
            SELECT id, nombre, usuario, unidad, activo, fecha_registro
            FROM conductores
        """
        termino = busqueda.strip()

        if termino:
            patron = f"%{termino}%"
            consulta += " WHERE nombre LIKE %s OR usuario LIKE %s OR unidad LIKE %s"
            cursor.execute(consulta, (patron, patron, patron))
        else:
            cursor.execute(consulta)

        return cursor.fetchall()
    except Exception:
        return []
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def obtener_conductor_admin(conductor_id):
    conexion = obtener_conexion()

    if conexion is None:
        return None

    cursor = None

    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT id, nombre, usuario, unidad, activo, fecha_registro
            FROM conductores
            WHERE id = %s
            """,
            (conductor_id,),
        )
        return cursor.fetchone()
    except Exception:
        return None
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def actualizar_conductor_admin(conductor_id, nombre, usuario, unidad, contrasena=None):
    conexion = obtener_conexion()

    if conexion is None:
        return False

    cursor = None

    try:
        cursor = conexion.cursor()

        if contrasena:
            cursor.execute(
                """
                UPDATE conductores
                SET nombre = %s, usuario = %s, unidad = %s, contrasena_hash = %s
                WHERE id = %s
                """,
                (
                    nombre,
                    usuario,
                    unidad,
                    generate_password_hash(contrasena),
                    conductor_id,
                ),
            )
        else:
            cursor.execute(
                """
                UPDATE conductores
                SET nombre = %s, usuario = %s, unidad = %s
                WHERE id = %s
                """,
                (nombre, usuario, unidad, conductor_id),
            )

        actualizado = cursor.rowcount > 0

        if not actualizado:
            cursor.execute("SELECT id FROM conductores WHERE id = %s", (conductor_id,))
            actualizado = cursor.fetchone() is not None

        conexion.commit()
        return actualizado
    except Exception:
        conexion.rollback()
        return False
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def actualizar_estado_conductor(conductor_id, activo):
    conexion = obtener_conexion()

    if conexion is None:
        return False

    cursor = None

    try:
        cursor = conexion.cursor()
        cursor.execute(
            "UPDATE conductores SET activo = %s WHERE id = %s",
            (activo, conductor_id),
        )
        actualizado = cursor.rowcount > 0

        if not actualizado:
            cursor.execute("SELECT id FROM conductores WHERE id = %s", (conductor_id,))
            actualizado = cursor.fetchone() is not None

        conexion.commit()
        return actualizado
    except Exception:
        conexion.rollback()
        return False
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def listar_rutas_admin():
    conexion = obtener_conexion()

    if conexion is None:
        return []

    cursor = None

    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT id, nombre, descripcion, estado, destinos, fecha_reg
            FROM rutas
            ORDER BY nombre
            """
        )
        return cursor.fetchall()
    except Exception:
        return []
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def obtener_ruta_admin(ruta_id):
    conexion = obtener_conexion()

    if conexion is None:
        return None

    cursor = None

    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT id, nombre, descripcion, estado, destinos, fecha_reg
            FROM rutas
            WHERE id = %s
            """,
            (ruta_id,),
        )
        return cursor.fetchone()
    except Exception:
        return None
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def crear_ruta_admin(nombre, destinos, descripcion, estado):
    conexion = obtener_conexion()

    if conexion is None:
        return False

    cursor = None

    try:
        cursor = conexion.cursor()
        cursor.execute(
            """
            INSERT INTO rutas (nombre, destinos, descripcion, estado)
            VALUES (%s, %s, %s, %s)
            """,
            (nombre, destinos, descripcion, estado),
        )
        conexion.commit()
        return True
    except Exception:
        conexion.rollback()
        return False
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def actualizar_ruta_admin(ruta_id, nombre, destinos, descripcion, estado):
    conexion = obtener_conexion()

    if conexion is None:
        return False

    cursor = None

    try:
        cursor = conexion.cursor()
        cursor.execute(
            """
            UPDATE rutas
            SET nombre = %s, destinos = %s, descripcion = %s, estado = %s
            WHERE id = %s
            """,
            (nombre, destinos, descripcion, estado, ruta_id),
        )
        actualizado = cursor.rowcount > 0

        if not actualizado:
            cursor.execute("SELECT id FROM rutas WHERE id = %s", (ruta_id,))
            actualizado = cursor.fetchone() is not None

        conexion.commit()
        return actualizado
    except Exception:
        conexion.rollback()
        return False
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def listar_paradas_admin(ruta_id=None):
    conexion = obtener_conexion()

    if conexion is None:
        return []

    cursor = None

    try:
        cursor = conexion.cursor(dictionary=True)
        consulta = """
            SELECT
                recorridos.id AS recorrido_id,
                paradas.id AS parada_id,
                paradas.nombre,
                paradas.ubicacion,
                paradas.latitud,
                paradas.longitud,
                rutas.id AS ruta_id,
                rutas.nombre AS ruta,
                recorridos.orden
            FROM recorridos
            INNER JOIN paradas ON recorridos.parada_id = paradas.id
            INNER JOIN rutas ON recorridos.ruta_id = rutas.id
        """

        if ruta_id is not None:
            consulta += " WHERE rutas.id = %s"
            cursor.execute(consulta + " ORDER BY recorridos.orden, paradas.nombre", (ruta_id,))
        else:
            cursor.execute(consulta + " ORDER BY rutas.nombre, recorridos.orden, paradas.nombre")

        return cursor.fetchall()
    except Exception:
        return []
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def obtener_parada_recorrido_admin(recorrido_id):
    conexion = obtener_conexion()

    if conexion is None:
        return None

    cursor = None

    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                recorridos.id AS recorrido_id,
                paradas.id AS parada_id,
                paradas.nombre,
                paradas.ubicacion,
                paradas.latitud,
                paradas.longitud,
                rutas.id AS ruta_id,
                rutas.nombre AS ruta,
                recorridos.orden
            FROM recorridos
            INNER JOIN paradas ON recorridos.parada_id = paradas.id
            INNER JOIN rutas ON recorridos.ruta_id = rutas.id
            WHERE recorridos.id = %s
            """,
            (recorrido_id,),
        )
        return cursor.fetchone()
    except Exception:
        return None
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def crear_parada_admin(nombre, ubicacion, latitud, longitud, ruta_id, orden):
    conexion = obtener_conexion()

    if conexion is None:
        return False

    cursor = None

    try:
        cursor = conexion.cursor()
        cursor.execute(
            """
            INSERT INTO paradas (nombre, ubicacion, latitud, longitud)
            VALUES (%s, %s, %s, %s)
            """,
            (nombre, ubicacion, latitud, longitud),
        )
        parada_id = cursor.lastrowid
        cursor.execute(
            """
            INSERT INTO recorridos (ruta_id, parada_id, orden)
            VALUES (%s, %s, %s)
            """,
            (ruta_id, parada_id, orden),
        )
        conexion.commit()
        return True
    except Exception:
        conexion.rollback()
        return False
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def actualizar_parada_admin(recorrido_id, nombre, ubicacion, latitud, longitud, orden):
    conexion = obtener_conexion()

    if conexion is None:
        return False

    cursor = None

    try:
        cursor = conexion.cursor()
        cursor.execute(
            "SELECT parada_id FROM recorridos WHERE id = %s",
            (recorrido_id,),
        )
        relacion = cursor.fetchone()

        if relacion is None:
            return False

        parada_id = relacion[0]
        cursor.execute(
            """
            UPDATE paradas
            SET nombre = %s, ubicacion = %s, latitud = %s, longitud = %s
            WHERE id = %s
            """,
            (nombre, ubicacion, latitud, longitud, parada_id),
        )
        cursor.execute(
            "UPDATE recorridos SET orden = %s WHERE id = %s",
            (orden, recorrido_id),
        )
        conexion.commit()
        return True
    except Exception:
        conexion.rollback()
        return False
    finally:
        if cursor:
            cursor.close()
        conexion.close()

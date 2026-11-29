import hmac
import json
import os
import secrets
import threading
import time
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request as HTTPRequest, urlopen

from flask import (
    Blueprint,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from models.admin import (
    actualizar_conductor_admin,
    actualizar_estado_conductor,
    actualizar_parada_admin,
    actualizar_ruta_admin,
    crear_parada_admin,
    crear_ruta_admin,
    existe_usuario_conductor,
    listar_conductores,
    listar_paradas_admin,
    listar_rutas_admin,
    obtener_conductor_admin,
    obtener_parada_recorrido_admin,
    obtener_ruta_admin,
)
from models.conductores import registrar_conductor as guardar_conductor


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
_NOMINATIM_LOCK = threading.Lock()
_NOMINATIM_ESTADO = {"ultimo_inicio": 0.0, "cache": {}}


def _obtener_token_csrf():
    token = session.get("admin_csrf_token")

    if not isinstance(token, str) or not token:
        token = secrets.token_urlsafe(32)
        session["admin_csrf_token"] = token

    return token


def _token_csrf_valido():
    token_guardado = session.get("admin_csrf_token", "")
    token_recibido = request.form.get("csrf_token", "")

    return bool(
        isinstance(token_guardado, str)
        and token_guardado
        and token_recibido
        and hmac.compare_digest(token_guardado, token_recibido)
    )


def _tomar_mensaje_admin():
    mensaje = session.pop("admin_message", None)
    return mensaje if isinstance(mensaje, dict) else None


def _guardar_mensaje_admin(tipo, texto):
    session["admin_message"] = {"tipo": tipo, "texto": texto}


def _validar_datos_parada(formulario, incluir_ruta=False):
    valores = {
        "nombre": formulario.get("nombre", "").strip(),
        "ubicacion": formulario.get("ubicacion", "").strip() or None,
        "latitud": formulario.get("latitud", "").strip(),
        "longitud": formulario.get("longitud", "").strip(),
        "orden": formulario.get("orden", type=int),
    }

    if incluir_ruta:
        valores["ruta_id"] = formulario.get("ruta_id", type=int)

    if not valores["nombre"]:
        return valores, "Escribe el nombre de la parada."

    if valores["orden"] is None or valores["orden"] < 1:
        return valores, "El orden debe ser un número entero mayor que cero."

    if not valores["latitud"] or not valores["longitud"]:
        return valores, "Busca y selecciona la ubicación de la parada en el mapa."

    try:
        latitud = Decimal(valores["latitud"])
        longitud = Decimal(valores["longitud"])
    except (InvalidOperation, TypeError):
        return valores, "Las coordenadas deben ser números válidos."

    if (
        not latitud.is_finite()
        or not longitud.is_finite()
        or not Decimal("-90") <= latitud <= Decimal("90")
        or not Decimal("-180") <= longitud <= Decimal("180")
    ):
        return valores, "Las coordenadas están fuera de rango."

    valores["latitud"] = latitud
    valores["longitud"] = longitud

    if incluir_ruta and valores["ruta_id"] is None:
        return valores, "Selecciona una ruta válida."

    return valores, None


def _render_panel(
    seccion_activa="conductores",
    error=None,
    estado_http=200,
    busqueda=None,
    ruta_seleccionada=None,
    conductor_edicion=None,
    ruta_edicion=None,
    parada_edicion=None,
    valores_conductor=None,
    valores_ruta=None,
    valores_parada=None,
):
    secciones_validas = {"conductores", "rutas", "paradas"}
    if seccion_activa not in secciones_validas:
        seccion_activa = "conductores"

    if busqueda is None:
        busqueda = request.args.get("q", "").strip()

    if valores_conductor is None:
        valores_conductor = {
            "nombre": "",
            "usuario": "",
            "unidad": "",
        }

    if valores_ruta is None:
        if ruta_edicion:
            valores_ruta = {
                "nombre": ruta_edicion["nombre"],
                "destinos": ruta_edicion["destinos"] or "",
                "descripcion": ruta_edicion["descripcion"] or "",
                "estado": ruta_edicion["estado"] or "Por_verificar",
            }
        else:
            valores_ruta = {
                "nombre": "",
                "destinos": "",
                "descripcion": "",
                "estado": "Por_verificar",
            }

    if ruta_seleccionada is None:
        if parada_edicion:
            ruta_seleccionada = parada_edicion["ruta_id"]
        else:
            ruta_seleccionada = request.args.get("ruta_id", type=int)

    if valores_parada is None:
        if parada_edicion:
            valores_parada = {
                "nombre": parada_edicion["nombre"],
                "ubicacion": parada_edicion["ubicacion"] or "",
                "latitud": "" if parada_edicion["latitud"] is None else str(parada_edicion["latitud"]),
                "longitud": "" if parada_edicion["longitud"] is None else str(parada_edicion["longitud"]),
                "orden": parada_edicion["orden"],
                "ruta_id": parada_edicion["ruta_id"],
            }
        else:
            valores_parada = {
                "nombre": "",
                "ubicacion": "",
                "latitud": "",
                "longitud": "",
                "orden": 1,
                "ruta_id": ruta_seleccionada,
            }

    return render_template(
        "admin/panel.html",
        seccion_activa=seccion_activa,
        conductores=listar_conductores(busqueda),
        busqueda=busqueda,
        rutas=listar_rutas_admin(),
        paradas=listar_paradas_admin(ruta_seleccionada),
        ruta_seleccionada=ruta_seleccionada,
        conductor_edicion=conductor_edicion,
        ruta_edicion=ruta_edicion,
        parada_edicion=parada_edicion,
        valores_conductor=valores_conductor,
        valores_ruta=valores_ruta,
        valores_parada=valores_parada,
        error=error,
        csrf_token=_obtener_token_csrf(),
        mensaje=_tomar_mensaje_admin(),
    ), estado_http


@admin_bp.before_request
def proteger_rutas_administrativas():
    if request.endpoint == "admin.login":
        return None

    if session.get("admin_authenticated") is not True:
        return redirect(url_for("admin.login"))

    if request.method == "POST" and not _token_csrf_valido():
        abort(400)


@admin_bp.route("/")
def inicio():
    return redirect(url_for("admin.panel"))


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    csrf_token = _obtener_token_csrf()
    usuario = request.form.get("usuario", "").strip()
    error = None
    estado = 200

    if session.get("admin_authenticated") is True:
        return redirect(url_for("admin.panel"))

    usuario_configurado = os.environ.get("VIA_ADMIN_USERNAME")
    hash_configurado = os.environ.get("VIA_ADMIN_PASSWORD_HASH")

    if request.method == "POST":
        if not _token_csrf_valido():
            error = "La solicitud expiró. Recarga la página e inténtalo de nuevo."
            estado = 400
        elif not usuario or not request.form.get("contrasena", ""):
            error = "Escribe el usuario y la contraseña."
            estado = 400
        elif not usuario_configurado or not hash_configurado:
            error = "El acceso administrativo no está configurado en el servidor."
            estado = 503
        else:
            contrasena = request.form.get("contrasena", "")

            try:
                credenciales_validas = (
                    hmac.compare_digest(
                        usuario.encode("utf-8"),
                        usuario_configurado.encode("utf-8"),
                    )
                    and check_password_hash(hash_configurado, contrasena)
                )
            except (TypeError, ValueError):
                credenciales_validas = False

            if credenciales_validas:
                session["admin_authenticated"] = True
                session["admin_csrf_token"] = secrets.token_urlsafe(32)
                return redirect(url_for("admin.panel"), code=303)

            error = "Usuario o contraseña incorrectos."

    mensaje = _tomar_mensaje_admin()
    return render_template(
        "admin/login.html",
        csrf_token=csrf_token,
        error=error,
        mensaje=mensaje,
        usuario=usuario,
    ), estado


@admin_bp.route("/panel")
def panel():
    return _render_panel(request.args.get("seccion", "conductores"))


@admin_bp.route("/conductores/<int:conductor_id>/editar", methods=["GET", "POST"])
def editar_conductor_admin(conductor_id):
    conductor = obtener_conductor_admin(conductor_id)

    if conductor is None:
        abort(404)

    valores = {
        "nombre": conductor["nombre"],
        "usuario": conductor["usuario"],
        "unidad": conductor["unidad"],
    }
    error = None
    estado = 200

    if request.method == "POST":
        valores = {
            "nombre": request.form.get("nombre", "").strip(),
            "usuario": request.form.get("usuario", "").strip(),
            "unidad": request.form.get("unidad", "").strip(),
        }
        contrasena = request.form.get("contrasena", "")
        confirmar_contrasena = request.form.get("confirmar_contrasena", "")

        if not _token_csrf_valido():
            error = "La solicitud expiró. Recarga la página e inténtalo de nuevo."
            estado = 400
        elif not all(valores.values()):
            error = "Completa nombre, usuario y unidad."
            estado = 400
        elif contrasena and contrasena != confirmar_contrasena:
            error = "Las contraseñas no coinciden."
            estado = 400
        elif contrasena and not contrasena.strip():
            error = "La nueva contraseña no puede estar vacía."
            estado = 400
        elif not contrasena and confirmar_contrasena:
            error = "Deja vacíos ambos campos de contraseña para conservar la actual."
            estado = 400
        else:
            usuario_existente = existe_usuario_conductor(valores["usuario"], conductor_id)

            if usuario_existente is None:
                error = "No se pudo verificar el usuario. Inténtalo de nuevo."
                estado = 503
            elif usuario_existente:
                error = "Ya existe un conductor con ese nombre de usuario."
                estado = 409
            elif actualizar_conductor_admin(
                conductor_id,
                valores["nombre"],
                valores["usuario"],
                valores["unidad"],
                contrasena or None,
            ):
                _guardar_mensaje_admin("success", "Conductor actualizado correctamente.")
                return redirect(
                    url_for("admin.panel", seccion="conductores"),
                    code=303,
                )
            else:
                error = "No se pudo actualizar el conductor. Inténtalo de nuevo."
                estado = 503

    return _render_panel(
        seccion_activa="conductores",
        error=error,
        estado_http=estado,
        conductor_edicion=conductor,
        valores_conductor=valores,
    )


@admin_bp.route("/conductores/<int:conductor_id>/estado", methods=["POST"])
def estado_conductor_admin(conductor_id):
    if not _token_csrf_valido():
        abort(400)

    activo_formulario = request.form.get("activo")

    if activo_formulario not in {"0", "1"}:
        abort(400)

    if actualizar_estado_conductor(conductor_id, activo_formulario == "1"):
        texto = "Conductor activado." if activo_formulario == "1" else "Conductor desactivado."
        _guardar_mensaje_admin("success", texto)
    else:
        _guardar_mensaje_admin("error", "No se pudo actualizar el estado del conductor.")

    return redirect(url_for("admin.panel", seccion="conductores"), code=303)


@admin_bp.route("/rutas", methods=["GET", "POST"])
def rutas_admin():
    valores = {"nombre": "", "destinos": "", "descripcion": "", "estado": "Por_verificar"}
    error = None
    estado_http = 200

    if request.method == "POST":
        valores = {
            "nombre": request.form.get("nombre", "").strip(),
            "destinos": request.form.get("destinos", "").strip(),
            "descripcion": request.form.get("descripcion", "").strip(),
            "estado": request.form.get("estado", ""),
        }

        if not _token_csrf_valido():
            error = "La solicitud expiró. Recarga la página e inténtalo de nuevo."
            estado_http = 400
        elif not valores["nombre"]:
            error = "Escribe el nombre de la ruta."
            estado_http = 400
        elif valores["estado"] not in {"activa", "inactiva", "Por_verificar"}:
            error = "Selecciona un estado válido."
            estado_http = 400
        elif crear_ruta_admin(
            valores["nombre"],
            valores["destinos"] or None,
            valores["descripcion"] or None,
            valores["estado"],
        ):
            _guardar_mensaje_admin("success", "Ruta agregada correctamente.")
            return redirect(url_for("admin.rutas_admin"), code=303)
        else:
            error = "No se pudo agregar la ruta. Revisa la conexión e inténtalo de nuevo."
            estado_http = 503

    return _render_panel(
        seccion_activa="rutas",
        error=error,
        estado_http=estado_http,
        valores_ruta=valores,
    )


@admin_bp.route("/rutas/<int:ruta_id>/editar", methods=["GET", "POST"])
def editar_ruta_admin(ruta_id):
    ruta = obtener_ruta_admin(ruta_id)

    if ruta is None:
        abort(404)

    valores = {
        "nombre": ruta["nombre"],
        "destinos": ruta["destinos"] or "",
        "descripcion": ruta["descripcion"] or "",
        "estado": ruta["estado"] or "Por_verificar",
    }
    error = None
    estado_http = 200

    if request.method == "POST":
        valores = {
            "nombre": request.form.get("nombre", "").strip(),
            "destinos": request.form.get("destinos", "").strip(),
            "descripcion": request.form.get("descripcion", "").strip(),
            "estado": request.form.get("estado", ""),
        }

        if not _token_csrf_valido():
            error = "La solicitud expiró. Recarga la página e inténtalo de nuevo."
            estado_http = 400
        elif not valores["nombre"]:
            error = "Escribe el nombre de la ruta."
            estado_http = 400
        elif valores["estado"] not in {"activa", "inactiva", "Por_verificar"}:
            error = "Selecciona un estado válido."
            estado_http = 400
        elif actualizar_ruta_admin(
            ruta_id,
            valores["nombre"],
            valores["destinos"] or None,
            valores["descripcion"] or None,
            valores["estado"],
        ):
            _guardar_mensaje_admin("success", "Ruta actualizada correctamente.")
            return redirect(url_for("admin.rutas_admin"), code=303)
        else:
            error = "No se pudo actualizar la ruta. Inténtalo de nuevo."
            estado_http = 503

    return _render_panel(
        seccion_activa="rutas",
        error=error,
        estado_http=estado_http,
        ruta_edicion=ruta,
        valores_ruta=valores,
    )


@admin_bp.route("/paradas", methods=["GET", "POST"])
def paradas_admin():
    ruta_id = request.args.get("ruta_id", type=int)
    rutas = listar_rutas_admin()
    error = None
    estado_http = 200
    valores = {
        "nombre": "",
        "ubicacion": "",
        "latitud": "",
        "longitud": "",
        "orden": 1,
        "ruta_id": ruta_id,
    }

    if request.method == "POST":
        valores, error = _validar_datos_parada(request.form, incluir_ruta=True)

        if not _token_csrf_valido():
            error = "La solicitud expiró. Recarga la página e inténtalo de nuevo."
            estado_http = 400
        elif error:
            estado_http = 400
        elif valores["ruta_id"] not in {ruta["id"] for ruta in rutas}:
            error = "Selecciona una ruta existente."
            estado_http = 400
        elif crear_parada_admin(
            valores["nombre"],
            valores["ubicacion"],
            valores["latitud"],
            valores["longitud"],
            valores["ruta_id"],
            valores["orden"],
        ):
            _guardar_mensaje_admin("success", "Parada agregada a la ruta correctamente.")
            return redirect(
                url_for("admin.paradas_admin", ruta_id=valores["ruta_id"]),
                code=303,
            )
        else:
            error = "No se pudo agregar la parada. Inténtalo de nuevo."
            estado_http = 503

    return _render_panel(
        seccion_activa="paradas",
        error=error,
        estado_http=estado_http,
        ruta_seleccionada=ruta_id,
        valores_parada=valores,
    )


@admin_bp.route("/paradas/geocodificar", methods=["GET"])
def buscar_ubicacion_parada():
    consulta = request.args.get("q", "").strip()
    if len(consulta) < 2 or len(consulta) > 200:
        return jsonify({"error": "Escribe un nombre o una dirección válida para buscar."}), 400

    clave_cache = consulta.casefold()
    with _NOMINATIM_LOCK:
        resultados_cache = _NOMINATIM_ESTADO["cache"].get(clave_cache)
        if resultados_cache is not None:
            return jsonify(resultados_cache)

        espera = 1.1 - (time.monotonic() - _NOMINATIM_ESTADO["ultimo_inicio"])
        if espera > 0:
            time.sleep(espera)
        _NOMINATIM_ESTADO["ultimo_inicio"] = time.monotonic()

    parametros = urlencode(
        {
            "q": f"{consulta}, Ciudad Juárez, Chihuahua, México",
            "format": "jsonv2",
            "limit": 5,
            "countrycodes": "mx",
            "accept-language": "es",
        }
    )
    servicio_geocodificacion = os.environ.get(
        "VIA_GEOCODING_URL",
        "https://nominatim.openstreetmap.org/search",
    ).strip().rstrip("?")
    solicitud = HTTPRequest(
        servicio_geocodificacion + "?" + parametros,
        headers={
            "User-Agent": "VIA-Paradas/1.0",
            "Referer": request.url_root,
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(solicitud, timeout=10) as respuesta:
            datos = json.loads(respuesta.read().decode("utf-8"))
    except HTTPError as error:
        estado = 429 if error.code == 429 else 502
        return jsonify({"error": "El servicio de búsqueda no respondió. Inténtalo más tarde."}), estado
    except (URLError, TimeoutError, OSError, json.JSONDecodeError):
        return jsonify({"error": "No se pudo consultar el servicio de ubicaciones."}), 502

    resultados = []
    if isinstance(datos, list):
        for elemento in datos:
            try:
                latitud = Decimal(elemento.get("lat", ""))
                longitud = Decimal(elemento.get("lon", ""))
            except (InvalidOperation, TypeError):
                continue

            if (
                not latitud.is_finite()
                or not longitud.is_finite()
                or not Decimal("-90") <= latitud <= Decimal("90")
                or not Decimal("-180") <= longitud <= Decimal("180")
            ):
                continue

            resultados.append(
                {
                    "nombre": str(elemento.get("display_name", "Ubicación encontrada")),
                    "latitud": str(latitud),
                    "longitud": str(longitud),
                }
            )

    with _NOMINATIM_LOCK:
        cache = _NOMINATIM_ESTADO["cache"]
        if len(cache) >= 100:
            cache.pop(next(iter(cache)))
        cache[clave_cache] = resultados

    return jsonify(resultados)


@admin_bp.route("/paradas/<int:recorrido_id>/editar", methods=["GET", "POST"])
def editar_parada_admin(recorrido_id):
    parada = obtener_parada_recorrido_admin(recorrido_id)

    if parada is None:
        abort(404)

    valores = None
    error = None
    estado_http = 200

    if request.method == "POST":
        valores, error = _validar_datos_parada(request.form)

        if not _token_csrf_valido():
            error = "La solicitud expiró. Recarga la página e inténtalo de nuevo."
            estado_http = 400
        elif error:
            estado_http = 400
        elif actualizar_parada_admin(
            recorrido_id,
            valores["nombre"],
            valores["ubicacion"],
            valores["latitud"],
            valores["longitud"],
            valores["orden"],
        ):
            _guardar_mensaje_admin("success", "Parada y orden actualizados correctamente.")
            return redirect(
                url_for("admin.paradas_admin", ruta_id=parada["ruta_id"]),
                code=303,
            )
        else:
            error = "No se pudo actualizar la parada. Inténtalo de nuevo."
            estado_http = 503

    return _render_panel(
        seccion_activa="paradas",
        error=error,
        estado_http=estado_http,
        ruta_seleccionada=parada["ruta_id"],
        parada_edicion=parada,
        valores_parada=valores,
    )


@admin_bp.route("/conductores/registrar", methods=["GET", "POST"])
def registrar_conductor_admin():
    valores = {
        "nombre": "",
        "usuario": "",
        "unidad": "",
    }
    error = None
    estado = 200

    if request.method == "POST":
        valores = {
            "nombre": request.form.get("nombre", "").strip(),
            "usuario": request.form.get("usuario", "").strip(),
            "unidad": request.form.get("unidad", "").strip(),
        }
        contrasena = request.form.get("contrasena", "")
        confirmar_contrasena = request.form.get("confirmar_contrasena", "")

        if not _token_csrf_valido():
            error = "La solicitud expiró. Recarga la página e inténtalo de nuevo."
            estado = 400
        elif (
            not valores["nombre"]
            or not valores["usuario"]
            or not valores["unidad"]
            or not contrasena.strip()
            or not confirmar_contrasena
        ):
            error = "Completa todos los campos."
            estado = 400
        elif contrasena != confirmar_contrasena:
            error = "Las contraseñas no coinciden."
            estado = 400
        else:
            usuario_existente = existe_usuario_conductor(valores["usuario"])

            if usuario_existente is None:
                error = "No se pudo verificar el usuario. Inténtalo de nuevo."
                estado = 503
            elif usuario_existente:
                error = "Ya existe un conductor con ese nombre de usuario."
                estado = 409
            elif guardar_conductor(
                valores["nombre"],
                valores["usuario"],
                contrasena,
                valores["unidad"],
            ):
                session["admin_message"] = {
                    "tipo": "success",
                    "texto": "Conductor registrado correctamente.",
                }
                return redirect(
                    url_for("admin.panel", seccion="conductores"),
                    code=303,
                )
            else:
                error = "No se pudo registrar el conductor. Revisa la conexión e inténtalo de nuevo."
                estado = 503

    return _render_panel(
        seccion_activa="conductores",
        error=error,
        estado_http=estado,
        valores_conductor=valores,
    )


@admin_bp.route("/logout", methods=["POST"])
def logout():
    if not _token_csrf_valido():
        abort(400)

    session.pop("admin_authenticated", None)
    session.pop("admin_csrf_token", None)
    session["admin_message"] = {
        "tipo": "success",
        "texto": "Sesión administrativa cerrada.",
    }
    return redirect(url_for("admin.login"), code=303)

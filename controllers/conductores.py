from flask import (
    Blueprint, render_template, request,
    redirect, url_for, session, flash, jsonify
)

from models.conductores import (iniciar_sesion, iniciar_viaje, finalizar_viaje, obtener_viaje_activo, actualizar_ubicacion, obtener_unidades_activas, actualizar_ocupacion)
from models.rutas import obtener_rutas


conductores_bp = Blueprint(
    'conductores',
    __name__,
    url_prefix='/conductores'
)


@conductores_bp.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':
        usuario = request.form.get('usuario')
        contrasena = request.form.get('contrasena')

        conductor = iniciar_sesion(usuario, contrasena)

        if conductor:
            session['conductor_id'] = conductor['id']
            session['conductor_nombre'] = conductor['nombre']

            return redirect(url_for('conductores.panel'))

        flash('Usuario o contraseña incorrectos.')

    return render_template('login_conductor.html')


@conductores_bp.route('/panel')
def panel():

    if 'conductor_id' not in session:
        return redirect(url_for('conductores.login'))

    viaje = obtener_viaje_activo(session['conductor_id'])
    rutas=obtener_rutas()

    return render_template(
        'conductores.html',
        nombre=session['conductor_nombre'],
        viaje=viaje,
        rutas=rutas
    )

@conductores_bp.route('/iniciar-viaje', methods=['POST'])
def iniciar():

    if 'conductor_id' not in session:
        return redirect(url_for('conductores.login'))
    ruta_id = request.form.get('ruta_id', type=int)
    if ruta_id is None:
        flash('Debes seleccionar una ruta.')
        return redirect(url_for('conductores.panel'))

    resultado = iniciar_viaje(session['conductor_id'], ruta_id)

    if resultado:
        flash('Recorrido iniciado correctamente.')
    else:
        flash('No se pudo iniciar el recorrido.')

    return redirect(url_for('conductores.panel'))

@conductores_bp.route('/finalizar-viaje', methods=['POST'])
def finalizar():

    if 'conductor_id' not in session:
        return redirect(url_for('conductores.login'))

    resultado = finalizar_viaje(session['conductor_id'])

    if resultado:
        flash('Recorrido finalizado correctamente.')
    else:
        flash('No tienes un recorrido activo.')

    return redirect(url_for('conductores.panel'))


@conductores_bp.route('/ubicacion', methods=['POST'])
def recibir_ubicacion():

    if 'conductor_id' not in session:
        return {'error': 'No has iniciado sesión'}, 401

    viaje = obtener_viaje_activo(session['conductor_id'])

    if viaje is None:
        return {'error': 'No tienes un recorrido activo'}, 400

    datos = request.get_json(silent=True)

    if not datos:
        return {'error': 'No se recibieron coordenadas'}, 400

    latitud = datos.get('latitud')
    longitud = datos.get('longitud')
    precision = datos.get('precision')

    try:
        latitud = float(latitud)
        longitud = float(longitud)

        if precision is not None:
            precision = float(precision)

    except (TypeError, ValueError):
        return {'error': 'Coordenadas inválidas'}, 400

    if not (-90 <= latitud <= 90):
        return {'error': 'Latitud fuera de rango'}, 400

    if not (-180 <= longitud <= 180):
        return {'error': 'Longitud fuera de rango'}, 400

    resultado = actualizar_ubicacion(
        viaje['id'],
        latitud,
        longitud,
        precision
    )

    if resultado:
        return {'mensaje': 'Ubicación actualizada correctamente'}, 200

    return {'error': 'No se pudo actualizar la ubicación'}, 500

@conductores_bp.route('/salir')
def salir():
    session.pop('conductor_id', None)
    session.pop('conductor_nombre', None)
    return redirect(url_for('conductores.login'))

@conductores_bp.route('/unidades-activas', methods=['GET'])
def unidades_activas():
    ruta_id_parametro = request.args.get('ruta_id')

    if ruta_id_parametro is None:
        return jsonify(obtener_unidades_activas())

    try:
        ruta_id = int(ruta_id_parametro)
    except (TypeError, ValueError):
        return jsonify({'error': 'El identificador de ruta no es válido'}), 400

    if ruta_id < 1:
        return jsonify({'error': 'El identificador de ruta no es válido'}), 400

    unidades = obtener_unidades_activas(ruta_id)
    return jsonify(unidades)

@conductores_bp.route('/ocupacion', methods=['POST'])
def recibir_ocupacion():

    if 'conductor_id' not in session:
        return {'error': 'No has iniciado sesión'}, 401

    viaje = obtener_viaje_activo(session['conductor_id'])

    if viaje is None:
        return {'error': 'No tienes un recorrido activo'}, 400

    datos = request.get_json(silent=True)

    if not datos:
        return {'error': 'No se recibieron datos'}, 400

    nivel = datos.get('nivel')

    niveles_validos = [
        'con_espacio',
        'ocupada',
        'llena'
    ]

    if nivel not in niveles_validos:
        return {'error': 'Nivel de ocupación inválido'}, 400

    resultado = actualizar_ocupacion(
        viaje['id'],
        nivel
    )

    if resultado:
        return {
            'mensaje': 'Ocupación actualizada correctamente'
        }, 200

    return {
        'error': 'No se pudo actualizar la ocupación'
    }, 500

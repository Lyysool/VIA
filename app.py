import os
import secrets

from flask import Flask, render_template, request, send_from_directory
from models.rutas import obtener_rutas, obtener_paradas
from controllers.conductores import conductores_bp
from controllers.admin import admin_bp
app = Flask(__name__, 
template_folder='views/templates',static_folder= 'views/static')
app.secret_key = os.environ.get('VIA_SECRET_KEY') or secrets.token_urlsafe(48)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.environ.get('VIA_COOKIE_SECURE', '').lower()
    in {'1', 'true', 'yes'},
)
app.register_blueprint(conductores_bp)
app.register_blueprint(admin_bp)
@app.route("/sw.js")
def service_worker():
    return send_from_directory (
        app.static_folder,
        "sw.js",
        mimetype="application/javascript"
    )

@app.route('/')
def inicio():
    return render_template('index.html')

@app.route('/buscar')
def buscar():
    return render_template('buscar.html')

@app.route('/resultados')
def resultados():
    destino = request.args.get('destino', '')
    rutas = obtener_rutas(destino)
    return render_template('resultados.html', destino=destino, rutas=rutas)

@app.route('/recorrido/<int:ruta_id>')
def recorrido(ruta_id):
    destino = request.args.get('destino', '').strip()
    paradas = obtener_paradas(ruta_id)
    return render_template(
        'recorrido.html',
        ruta_id=ruta_id,
        paradas=paradas,
        destino=destino
    )

@app.route('/ruteras')
def ruteras():
    rutas = obtener_rutas()
    return render_template('ruteras.html', rutas=rutas)
if __name__ == '__main__':
    debug = os.environ.get('VIA_FLASK_DEBUG', '').lower() in {'1', 'true', 'yes'}
    app.run(debug=debug)

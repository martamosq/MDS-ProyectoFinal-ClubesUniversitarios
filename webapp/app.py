import os
from functools import wraps
import requests
import secrets

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash
)
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from psycopg.errors import UniqueViolation

from database import get_connection

app = Flask(__name__)

# Config de sesiones
app.secret_key = os.getenv("SECRET_KEY", "clave-temporal")

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax"
)

API_URL = os.getenv("API_URL", "http://api:8000")

# Decorador para proteger las rutas
def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "usuario_id" not in session:
            flash("Debe iniciar sesion para acceder.", "warning")
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


# Pagina principal
@app.route("/")
def inicio():
    if "usuario_id" in session:
        return redirect(url_for("clubes"))
    return redirect(url_for("login"))


# Registro de usuarios
@app.route("/registro", methods=["GET", "POST"])
def registro():
    if "usuario_id" in session:
        return redirect(url_for("clubes"))

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        correo = request.form.get("correo", "").strip().lower()
        password = request.form.get("password", "")

        if not nombre or not correo or not password:
            flash("Todos los campos son obligatorios.", "danger")
            return render_template("registro.html")

        if len(password) < 8:
            flash("La contrasena debe tener al menos 8 caracteres.", "danger")
            return render_template("registro.html")

        try:
            with get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "SELECT id FROM usuarios WHERE correo = %s",
                        (correo,)
                    )
                    usuario_existente = cursor.fetchone()

                    if usuario_existente:
                        flash("Este correo ya esta registrado.", "danger")
                        return render_template("registro.html")

                    password_hash = generate_password_hash(password)

                    cursor.execute(
                        """
                        INSERT INTO usuarios (nombre, correo, password_hash)
                        VALUES (%s, %s, %s)
                        """,
                        (nombre, correo, password_hash)
                    )
                conn.commit()

            flash("Cuenta registrada exitosamente. Puede iniciar sesion.", "success")
            return redirect(url_for("login"))

        except UniqueViolation:
            flash("Este correo ya esta registrado.", "danger")

        except Exception:
            app.logger.exception("Error durante el registro.")
            flash("No fue posible crear la cuenta. Intente nuevamente.", "danger")

    return render_template("registro.html")


# Inicio de sesion
@app.route("/login", methods=["GET", "POST"])
def login():
    if "usuario_id" in session:
        return redirect(url_for("clubes"))

    if request.method == "POST":
        correo = request.form.get("correo", "").strip().lower()
        password = request.form.get("password", "")

        if not correo or not password:
            flash("Ingrese correo y contrasena.", "danger")
            return render_template("login.html")

        try:
            with get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT id, nombre, correo, password_hash
                        FROM usuarios
                        WHERE correo = %s
                        """,
                        (correo,)
                    )
                    usuario = cursor.fetchone()

            if usuario is None or not check_password_hash(usuario[3], password):
                flash("Correo o contrasena incorrectos.", "danger")
                return render_template("login.html")

            session.clear()
            session["usuario_id"] = usuario[0]
            session["usuario_nombre"] = usuario[1]
            session["usuario_correo"] = usuario[2]

            flash(f"Bienvenido, {usuario[1]}!", "success")
            return redirect(url_for("clubes"))

        except Exception:
            app.logger.exception("Error durante el inicio de sesion")
            flash("No fue posible iniciar sesion. Intente nuevamente.", "danger")

    return render_template("login.html")


# Catalogo, pantalla temporal
@app.route("/clubes")
@login_required
def clubes():
    try:
        respuesta = requests.get(
            f"{API_URL}/clubes",
            timeout=5
        )
        respuesta.raise_for_status()

        lista_clubes = respuesta.json()

        return render_template(
            "catalogo.html",
            clubes=lista_clubes
        )

    except requests.RequestException:
        app.logger.exception("Error al consultar clubes.")
        flsh("No fue posible cargar el catalogo de clubes.", "danger")
        return render_template("catalogo.html", clubes=[])

@app.route("/clubes/<int:club_id>")
@login_required
def detalle_club(club_id):
    try:
        respuesta = requests.get(
            f"{API_URL}/clubes/{club_id}",
            timeout=5
        )

        if respuesta.status_code == 404:
            flash("El club solicitado no existe.", "warning")
            return redirect(url_for("clubes"))

        respuesta.raise_for_status()

        club = respuesta.json()

        # Crear un token para proteger el formulario de inscripción.
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)

        return render_template(
            "detalle_club.html",
            club = club
        )

    except requests.RequestException:
        app.logger.exception("Error al consultar el detalle del club")
        flash("No fue posible cargar la informacion del club.", "danger")
        return redirect(url_for("clubes"))


@app.route("/sesion-actual")
def sesion_actual():
    usuario_id = session.get("usuario_id")

    if usuario_id is None:
        return {"mensaje": "Debe iniciar sesión."}, 401

    return {"usuario_id": usuario_id}

# Enviar a la API la inscripción del usuario que inició sesión.
@app.route("/clubes/<int:club_id>/unirse", methods=["POST"])
@login_required
def unirse_club(club_id):
    token_recibido = request.form.get("csrf_token", "")
    token_sesion = session.get("csrf_token", "")

    if not token_sesion or not secrets.compare_digest(
        token_recibido, token_sesion
    ):
        flash("Formulario inválido. Intente nuevamente.", "danger")
        return redirect(url_for("detalle_club", club_id=club_id))

    nombre_cookie = app.config["SESSION_COOKIE_NAME"]

    try:
        respuesta = requests.post(
            f"{API_URL}/clubes/{club_id}/inscripciones",
            cookies={
                nombre_cookie: request.cookies.get(nombre_cookie, "")
            },
            timeout=10
        )

        if respuesta.status_code == 201:
            flash("Te has inscrito al club correctamente.", "success")

        elif respuesta.status_code in (401, 404, 409):
            mensaje = respuesta.json().get(
                "detail", "No se pudo realizar la inscripción."
            )
            flash(mensaje, "warning")

        else:
            flash(
                "No se pudo realizar la inscripción. Intente nuevamente.",
                "danger"
            )

    except (requests.RequestException, ValueError):
        app.logger.exception("Error al solicitar la inscripción.")
        flash("No fue posible comunicarse con la API.", "danger")

    return redirect(url_for("clubes"))

# Mostrar los datos del usuario y sus clubs.
@app.route("/perfil")
@login_required
def perfil():
    nombre_cookie = app.config["SESSION_COOKIE_NAME"]
    inscripciones = []
    error_consulta = False

    try:
        respuesta = requests.get(
            f"{API_URL}/mis-inscripciones",
            cookies={
                nombre_cookie: request.cookies.get(nombre_cookie, "")
            },
            timeout=10
        )
        respuesta.raise_for_status()
        inscripciones = respuesta.json()

    except (requests.RequestException, ValueError):
        app.logger.exception("Error al consultar el perfil.")
        error_consulta = True
        flash("No fue posible cargar tus inscripciones.", "danger")

    return render_template(
        "perfil.html",
        inscripciones=inscripciones,
        error_consulta=error_consulta
    )

# Cerrar sesion
@app.route("/logout")
def logout():
    session.clear()
    flash("Ha cerrado sesion correctamente.", "success")
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
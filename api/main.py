from fastapi import FastAPI, HTTPException, Request, Depends
from database import get_connection
import traceback
import json
from urllib.request import Request as PeticionHTTP, urlopen
from urllib.error import HTTPError, URLError

app = FastAPI(
    title="API - Plataforma de Clubes Universitarios",
    description="API para consultar catalogo de clubes universitarios"
)

def obtener_usuario_actual(request: Request):
    cookie = request.headers.get("cookie")

    if not cookie:
        raise HTTPException(
            status_code=401,
            detail="Debe iniciar sesión."
        )

    peticion = PeticionHTTP(
        "http://webapp:5000/sesion-actual",
        headers={"Cookie": cookie}
    )

    try:
        with urlopen(peticion, timeout=5) as respuesta:
            datos = json.load(respuesta)

    except HTTPError as error:
        if error.code == 401:
            raise HTTPException(
                status_code=401,
                detail="Debe iniciar sesión."
            )

        raise HTTPException(
            status_code=503,
            detail="No se pudo verificar la sesión."
        )

    except (URLError, TimeoutError, ValueError):
        raise HTTPException(
            status_code=503,
            detail="No se pudo verificar la sesión."
        )

    usuario_id = datos.get("usuario_id")

    if type(usuario_id) is not int or usuario_id <= 0:
        raise HTTPException(
            status_code=401,
            detail="Sesión inválida."
        )

    return usuario_id

@app.get("/")
def inicio():
    return {
        "mensaje": "API de clubes funcionando correctamente"
    }


@app.get("/health")
def health():
    return {
        "status": "ok"
    }


@app.get("/clubes")
def obtener_clubes():
    conn = None
    try:
        conn = get_connection()
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT id, nombre, descripcion, horario, lugar, contacto
                FROM clubes
            """)
            clubes = cursor.fetchall()

        return clubes

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Error al consultar el catalogo de clubes: {e}"
        )

    finally:
        if conn is not None:
            conn.close()


@app.get("/clubes/{club_id}")
def obtener_club(club_id: int):
    conn = None
    try:
        conn = get_connection()
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT id, nombre, descripcion, horario, lugar, contacto
                FROM clubes
                WHERE id = %s
            """, (club_id,))
            club = cursor.fetchone()

        if club is None:
            raise HTTPException(
                status_code=404,
                detail="El club solicitado no existe."
            )

        return club

    except HTTPException:
        raise

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Error al consultar la informacion del club: {e}"
        )

    finally:
        if conn is not None:
            conn.close()

#crear inscripcion
@app.post("/clubes/{club_id}/inscripciones", status_code=201)
def inscribirse_club(
    club_id: int,
    usuario_id: int = Depends(obtener_usuario_actual)
):
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                # Procesar de una en una las inscripciones del usuario.
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(%s, %s)",
                    (1, usuario_id)
                )

                cursor.execute(
                    "SELECT id FROM clubes WHERE id = %s",
                    (club_id,)
                )

                if cursor.fetchone() is None:
                    raise HTTPException(
                        status_code=404,
                        detail="El club no existe."
                    )

                cursor.execute("""
                    SELECT id
                    FROM clubes_miembros
                    WHERE usuario_id = %s AND club_id = %s
                """, (usuario_id, club_id))

                if cursor.fetchone() is not None:
                    raise HTTPException(
                        status_code=409,
                        detail="Ya estás inscrito en este club."
                    )

                cursor.execute("""
                    SELECT COUNT(*) AS total
                    FROM clubes_miembros
                    WHERE usuario_id = %s
                """, (usuario_id,))

                if cursor.fetchone()["total"] >= 2:
                    raise HTTPException(
                        status_code=409,
                        detail="Solo puedes inscribirte en dos clubes."
                    )

                cursor.execute("""
                    INSERT INTO clubes_miembros (usuario_id, club_id)
                    VALUES (%s, %s)
                    RETURNING id, club_id, fecha_inscripcion
                """, (usuario_id, club_id))

                inscripcion = cursor.fetchone()

        return {
            "mensaje": "Inscripción realizada correctamente.",
            "inscripcion": inscripcion
        }

    except HTTPException:
        raise

    except Exception:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail="No se pudo completar la inscripción."
        )

# Consultar los clubes inscritos del usuario
@app.get("/mis-inscripciones")
def obtener_mis_inscripciones(
    usuario_id: int = Depends(obtener_usuario_actual)
):
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        c.id,
                        c.nombre,
                        c.descripcion,
                        c.horario,
                        c.lugar,
                        c.contacto,
                        m.fecha_inscripcion
                    FROM clubes_miembros AS m
                    JOIN clubes AS c ON c.id = m.club_id
                    WHERE m.usuario_id = %s
                    ORDER BY m.fecha_inscripcion, c.id
                """, (usuario_id,))

                inscripciones = cursor.fetchall()

        return inscripciones

    except HTTPException:
        raise

    except Exception:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail="No se pudieron consultar tus inscripciones."
        )
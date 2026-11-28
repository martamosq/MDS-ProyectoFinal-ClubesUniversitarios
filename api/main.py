from fastapi import FastAPI, HTTPException
from database import get_connection
import traceback

app = FastAPI(
    title="API - Plataforma de Clubes Universitarios",
    description="API para consultar catalogo de clubes universitarios"
)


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
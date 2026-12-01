import os
import inspect
from flask import Flask, request, jsonify
from dotenv import load_dotenv
from azure.identity import ClientSecretCredential, DefaultAzureCredential
from azure.ai.projects import AIProjectClient

from db_packer import inicializar_bd, buscar_inventario

load_dotenv()

app = Flask(__name__, static_folder="static")


def _build_credential():
    client_id = os.environ.get("AZURE_CLIENT_ID")
    client_secret = os.environ.get("AZURE_CLIENT_SECRET")
    tenant_id = os.environ.get("AZURE_TENANT_ID")

    if client_id and client_secret and tenant_id:
        return ClientSecretCredential(
            tenant_id=tenant_id,
            client_id=client_id,
            client_secret=client_secret,
        )
    return DefaultAzureCredential()


credential = _build_credential()

project = AIProjectClient(
    endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
    credential=credential,
)

AGENTS = {
    "agente1": os.environ["AGENT_1_NAME"],
    "agente2": os.environ["AGENT_2_NAME"],
}

# Contexto conversacional independiente por agente (Reto 01)
conversation_state: dict[str, str | None] = {
    "agente1": None,
    "agente2": None,
}

# Inicializar BD SQLite con los 20 registros si aún no existe (Reto 02)
inicializar_bd()


def _supports_previous_response_id(responses_client) -> bool:
    try:
        sig = inspect.signature(responses_client.create)
        return "previous_response_id" in sig.parameters
    except (ValueError, TypeError):
        return False


def _extraer_termino_busqueda(mensaje: str) -> tuple[bool, str | None]:
    texto = mensaje.lower().strip()
    palabras_clave = [
        "stock", "precio", "precios", "costo", "cuesta", "cuanto", "cuánto",
        "disponible", "disponibilidad", "inventario", "lote", "medida", "medidas",
        "tamaño", "tamano", "caja", "cajas", "paneton", "panetón", "base", "bases",
        "torta", "tortas", "estado", "stock bajo", "ct-", "cp-", "br-"
    ]
    es_consulta_datos = any(p in texto for p in palabras_clave)

    for pista in [
        "20 x 20 x 12", "25 x 25 x 15", "30 x 30 x 18", "35 x 35 x 20",
        "20 x 20 x 15", "28 x 28 x 18", "32 x 32 x 20", "40 x 40 x 22",
        "500 g", "900 g", "1 kg", "22 x 22", "26 x 26", "32 x 32", "38 x 38",
        "24 cm", "30 cm", "panetón", "paneton", "base", "torta", "stock bajo",
        "ct-202012", "ct-252515", "ct-303018", "ct-353520", "cp-900cls", "br-3232"
    ]:
        if pista in texto:
            return True, pista

    return es_consulta_datos, None


def _construir_prompt_con_bd(mensaje_usuario: str) -> str:
    es_consulta_datos, termino = _extraer_termino_busqueda(mensaje_usuario)
    if not es_consulta_datos:
        return mensaje_usuario

    resultado = buscar_inventario(termino)

    if not resultado["disponible"]:
        return (
            f"Consulta del usuario: {mensaje_usuario}\n\n"
            "[AVISO DEL SISTEMA - BASE DE DATOS EXTERNA]: La base de datos de inventario "
            "no está disponible en este momento. NO inventes ni estimes stock, precios ni "
            "estados de productos; informa claramente que no se puede consultar la base de datos ahora."
        )

    items = resultado["items"]
    if not items:
        filtro_txt = termino if termino else mensaje_usuario
        return (
            f"Consulta del usuario: {mensaje_usuario}\n\n"
            f"[DATOS EXTERNOS - SQLITE]: No se encontraron registros que coincidan con '{filtro_txt}'. "
            "NO inventes productos, precios ni cantidades."
        )

    lineas = [
        f"- [{row['codigo']}] {row['categoria']} | Medida: {row['medida']} | "
        f"Material: {row['material']} | Precio unitario: S/ {row['precio_unitario']:.2f} | "
        f"Stock: {row['stock']} und. | Estado: {row['estado']}"
        for row in items
    ]
    bloque_bd = "\n".join(lineas)

    return (
        f"Consulta del usuario: {mensaje_usuario}\n\n"
        "[DATOS ACTUALIZADOS DESDE BASE DE DATOS EXTERNA - SOLO LECTURA]:\n"
        f"{bloque_bd}\n\n"
        "Instrucción de uso: Responde usando únicamente estos datos vigentes de la base de datos "
        "para valores de stock, precio unitario y estado, sin inventar cifras adicionales."
    )


@app.get("/")
def inicio():
    return app.send_static_file("index.html")


@app.post("/api/chat")
def chat():
    data = request.get_json(silent=True) or {}
    agent_key = data.get("agent")
    message = data.get("message")

    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400
    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Mensaje no válido"}), 400

    try:
        client = project.get_openai_client(
            agent_name=AGENTS[agent_key]
        )

        prompt_final = _construir_prompt_con_bd(message.strip())

        payload = {
            "input": prompt_final
        }

        prev_id = conversation_state.get(agent_key)
        if prev_id and _supports_previous_response_id(client.responses):
            payload["previous_response_id"] = prev_id

        response = client.responses.create(**payload)

        if getattr(response, "id", None):
            conversation_state[agent_key] = response.id

        return jsonify({
            "reply": response.output_text or "Sin respuesta",
            "agent": agent_key,
            "context_active": conversation_state.get(agent_key) is not None
        })
    except Exception:
        app.logger.exception("Error al consultar Foundry")
        return jsonify({
            "error": "No se pudo consultar el agente"
        }), 502


@app.post("/api/reset")
def reset_conversation():
    data = request.get_json(silent=True) or {}
    agent_key = data.get("agent")

    if agent_key is not None and agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400

    if agent_key:
        conversation_state[agent_key] = None
        return jsonify({
            "status": "ok",
            "message": f"Conversación reiniciada para {agent_key}",
            "agent": agent_key
        })

    for key in conversation_state:
        conversation_state[key] = None
    return jsonify({
        "status": "ok",
        "message": "Todas las conversaciones fueron reiniciadas"
    })


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true", use_reloader=False)

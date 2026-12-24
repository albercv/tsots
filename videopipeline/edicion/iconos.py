"""Catálogo de iconos que Claude puede pedir por su nombre."""
import difflib

# nombre en español -> nombre en Material Icons
ICONOS: dict[str, str] = {
    "documento": "description", "carpeta": "folder", "busqueda": "search", "candado": "lock",
    "seguridad": "security", "euro": "euro", "grafica": "bar_chart", "reloj": "schedule",
    "calendario": "calendar_month", "usuario": "person", "equipo": "groups", "idea": "lightbulb",
    "check": "check_circle", "alerta": "warning", "mensaje": "chat", "correo": "mail",
    "nube": "cloud", "ia": "smart_toy", "codigo": "code", "casa": "home", "edificio": "apartment",
    "contrato": "gavel", "firma": "draw", "dinero": "payments", "tiempo": "hourglass_empty",
    "objetivo": "flag", "cohete": "rocket_launch", "ajustes": "settings", "crecimiento": "trending_up",
    "escudo": "shield", "estrella": "star", "corazon": "favorite", "telefono": "call",
    "mundo": "language", "movil": "phone_iphone", "ojo": "visibility", "herramienta": "build",
    "educacion": "school", "tienda": "store", "carrito": "shopping_cart",
}


def parecidos(nombre: str, n: int = 5) -> list[str]:
    return difflib.get_close_matches(nombre, list(ICONOS), n=n, cutoff=0.5)

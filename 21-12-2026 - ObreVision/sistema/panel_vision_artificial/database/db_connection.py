import os
from secure_config import mysql_settings, CredentialError
from pathlib import Path

try:
    import mysql.connector
    from mysql.connector import Error
except ImportError:
    mysql = None
    Error = Exception



def get_connection():
    """
    Conexión MySQL para Sistema 1.
    Usa el perfil Windows protegido.
    """
    if os.environ.get('OBREVISION_VISION_MODE', 'auto') == 'offline':
        return None
    if mysql is None:
        print("[BD] Falta mysql-connector-python. Ejecuta el instalador.")
        return None
    try:
        connection = mysql.connector.connect(
            **mysql_settings("vision"),
            charset="utf8mb4",
            use_unicode=True,
            connection_timeout=4,
        )

        if connection.is_connected():
            return connection

        connection.close()
        return None

    except (Error, CredentialError):
        # El estado se comunica por el coordinador, sin inundar la consola.
        return None

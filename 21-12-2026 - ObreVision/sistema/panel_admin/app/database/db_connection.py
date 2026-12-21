"""Conexión MySQL con credencial DPAPI de la cuenta Windows actual."""
import mysql.connector
from app.secure_config import mysql_settings

def nombre_base_datos():return mysql_settings('admin')['database']

def get_connection():
    try:
        con=mysql.connector.connect(**mysql_settings('admin'),charset='utf8mb4',use_unicode=True,connection_timeout=5)
        if con.is_connected():return con
        con.close();return None
    except mysql.connector.Error:
        raise RuntimeError('No fue posible conectar con MySQL. Verifica el servicio, usuario y permisos.') from None

"""Verificación no destructiva de la conexión MySQL y su esquema de ObreGestor."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database.db_connection import get_connection

con=get_connection()
if con is None:raise SystemExit('Sin conexión MySQL.')
try:
    cur=con.cursor()
    try:
        cur.execute('SELECT DATABASE(),VERSION()')
        db,version=cur.fetchone()
        print('MySQL operativo. Base:',db,'Versión:',version)
        tablas=['usuarios','especies','categorias_aves','imagenes_especies','preguntas_quiz','minijuegos_config',
            'solicitudes_eliminacion','avistamientos','sesiones_ia','metricas_rendimiento_ia','auditoria_eventos']
        cur.execute('SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=DATABASE()')
        nombres={r[0] for r in cur.fetchall()}
        faltantes=[x for x in tablas if x not in nombres]
        print('Tablas institucionales:',len(tablas)-len(faltantes),'/',len(tablas))
        if faltantes:print('FALTAN:',', '.join(faltantes))
        if 'usuarios' in nombres:
            cur.execute("SELECT COUNT(*) FROM usuarios WHERE rol='obregestor_admin' AND activo=1 AND eliminado=0")
            print('Desarrolladores activos:',cur.fetchone()[0])
        for extra in ('evaluaciones_ia','telemetria_sistemas'):
            print(extra+':','instalada' if extra in nombres else 'opcional, aplicar migración 002')
        if faltantes:sys.exit(2)
    finally:cur.close()
finally:con.close()

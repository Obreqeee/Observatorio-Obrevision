"""Verificación de solo lectura de ObreGestor ↔ MySQL ↔ ObreVision.

Ejecutar desde la carpeta ObreGestor_3.3: python tools/comprobar_integracion.py
No instala, no crea ni modifica datos.
"""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.database.db_connection import get_connection

TABLAS = (
 'especies','categorias_aves','imagenes_especies','minijuegos_config',
 'contenidos_minijuego','recursos_interactivos','configuracion_interactiva',
 'eventos_interaccion','telemetria_sistemas','corridas_evaluacion_ia',
 'metricas_evaluacion_especie','dispositivos','transferencias_recursos','transferencias_contenido','transferencias_destinos'
)
JUEGOS = ('where','zoom','song','identify','image','quiz')

def main():
    con=get_connection()
    if con is None:
        raise SystemExit('No se pudo abrir la conexión MySQL. Revisa el almacén seguro y el servicio.')
    try:
        cur=con.cursor(dictionary=True)
        try:
            cur.execute('SELECT DATABASE() AS db, VERSION() AS version')
            db=cur.fetchone()
            print('MySQL:', db['db'], '| versión:', db['version'])
            cur.execute('SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE()')
            tablas={r['TABLE_NAME'] for r in cur.fetchall()}
            faltantes=[n for n in TABLAS if n not in tablas]
            print('Tablas requeridas:',len(TABLAS)-len(faltantes),'/',len(TABLAS))
            if faltantes:print('FALTAN:',', '.join(faltantes))
            if 'minijuegos_config' in tablas:
                cur.execute("SELECT codigo_panel,titulo,activo FROM minijuegos_config WHERE codigo_panel IN ('where','zoom','song','identify','image','quiz')")
                games=cur.fetchall()
                by_code={r['codigo_panel']:r for r in games}
                print('Juegos registrados:',len(by_code),'/6')
                for code in JUEGOS:
                    r=by_code.get(code)
                    print('  ',code,'OK activo='+str(r['activo']) if r else 'PENDIENTE')
            for table in ('recursos_interactivos','contenidos_minijuego','eventos_interaccion','telemetria_sistemas'):
                if table in tablas:
                    cur.execute('SELECT COUNT(*) AS n FROM '+table)
                    print(table,cur.fetchone()['n'],'registros (solo lectura)')
            requeridas = {
                'imagenes_especies': {'id_imagen','id_especie','tipo_imagen','sexo','orden','tipo_mime','imagen_blob','es_principal','activo','ruta_relativa','version_recurso','sha256','tamano_bytes'},
                'recursos_interactivos': {'id_recurso','clave','tipo','id_categoria','id_especie','tipo_mime','contenido_blob','sha256','revision','activo','titulo','nombre_archivo','peso_bytes','actualizado_en','ruta_relativa'},
                'dispositivos': {'id_dispositivo','uuid_instalacion','tipo_sistema','activo'},
                'transferencias_recursos': {'id_transferencia','uuid_solicitud','tipo_recurso','id_recurso','id_dispositivo_origen','operacion','version_objetivo','ruta_relativa','tipo_mime','sha256','tamano_bytes','estado'},
                'transferencias_contenido': {'id_transferencia','contenido'},
                'transferencias_destinos': {'id_transferencia','id_dispositivo','estado','intentos','token_proceso','reserva_hasta','recibido_en','confirmado_en','ultimo_error'},
            }
            estructura_ok = True
            for tabla, columnas in requeridas.items():
                if tabla not in tablas: continue
                cur.execute('SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s',(tabla,))
                faltan = columnas - {r['COLUMN_NAME'] for r in cur.fetchall()}
                print(tabla, 'columnas de sincronización: '+('FALTAN '+', '.join(sorted(faltan)) if faltan else 'OK'))
                estructura_ok = estructura_ok and not faltan
            if 'recursos_interactivos' in tablas and estructura_ok:
                from app.services.recursos_interactivos_service import tipos_audio_disponibles
                audio = tipos_audio_disponibles(con)
                print('Tipos de audio reconocidos:',audio,'(la escritura también depende de las restricciones y permisos reales)')
            return 0 if not faltantes and estructura_ok else 1
        finally:cur.close()
    finally:con.close()

if __name__=='__main__':
    raise SystemExit(main())

"""Diagnóstico SOLO LECTURA. Usa: py -3.11 tools/comprobar_integracion_ia.py"""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from database.db_connection import get_connection
from services.motor_monitoreo_ia import NOMBRES_ESPECIES


def main():
    model=ROOT/'assets/models/best.pt'
    print('Modelo best.pt:', 'EXISTE' if model.is_file() else 'FALTA')
    if model.is_file():print('Tamaño de modelo:',round(model.stat().st_size/1048576,2),'MiB')
    for nombre in ('cv2','customtkinter','ultralytics','torch','PIL'):
        try:
            mod=__import__(nombre);print('Librería',nombre,': OK',getattr(mod,'__version__',''))
        except Exception as e:print('Librería',nombre,': FALTA O FALLÓ',str(e)[:110])
    cn=get_connection()
    if cn is None:
        print('MySQL: SIN CONEXIÓN. Comprueba el perfil seguro / servidor / permisos.');return 1
    cursor=cn.cursor(dictionary=True)
    try:
        cursor.execute('SELECT DATABASE() AS db, CURRENT_USER() AS usuario, VERSION() AS version')
        print('MySQL:',cursor.fetchone())
        for tabla in ('especies','avistamientos','avistamientos_recientes','eventos_interaccion',
                      'dispositivos','sesiones_ia','metricas_rendimiento_ia','imagenes_especies'):
            cursor.execute('''SELECT COUNT(*) AS n FROM information_schema.tables
                          WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s''',(tabla,))
            print(tabla,':','OK' if cursor.fetchone()['n'] else 'FALTA')
        cursor.execute('''SELECT codigo_modelo,nombre_comun,id_especie,visible,reconocible_ia,estado_registro
                FROM especies WHERE codigo_modelo IS NOT NULL''')
        rows={r['codigo_modelo']:r for r in cursor.fetchall()}
        print('\nClases YOLO (8):')
        completos=0
        for codigo in NOMBRES_ESPECIES:
            r=rows.get(codigo)
            ok=bool(r and r['visible']==1 and r['reconocible_ia']==1 and r['estado_registro']=='activo')
            completos+=int(ok)
            print(' ',codigo,'OK' if ok else 'FALTA / DESHABILITADO')
        print('Vinculación IA:',completos,'/8')
        cursor.execute('''SELECT COUNT(DISTINCT id_especie) AS n FROM imagenes_especies
                       WHERE tipo_imagen='icono' AND activo=1''')
        print('Especies con icono en MySQL:',cursor.fetchone()['n'])
        return 0 if completos==8 else 2
    finally:
        cursor.close();cn.close()

if __name__=='__main__':sys.exit(main())

"""Diagnóstico sin modificar la BD ni mostrar credenciales."""
from .rutas_recursos import DATA,ROOT,installation_uuid
from .repository import Repository
from .secure_config import safe_error

def main():
    print('Datos:',DATA,'\nContenido:',ROOT)
    try:
        uid=installation_uuid();print('UUID:',uid)
        r=Repository(); print('MySQL:',r.query('SELECT DATABASE() AS bd, @@max_allowed_packet AS max_packet'))
        cols=r.query("SELECT COLUMN_NAME AS nombre FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='especies' AND COLUMN_NAME IN ('participa_minijuegos','foto_minijuego_id')")
        faltan={'participa_minijuegos','foto_minijuego_id'}-{c['nombre'] for c in cols}
        print('Migración de minijuegos:', 'PENDIENTE: '+', '.join(sorted(faltan)) if faltan else 'OK')
        print('Catálogo MySQL:',len(r.catalog()['birds']),'especies')
        for table in ('transferencias_recursos','transferencias_contenido','transferencias_destinos'):
            print(table, r.query(f'SELECT COUNT(*) AS total FROM {table}'))
        print('Dispositivo:',r.query('SELECT id_dispositivo,nombre_dispositivo,activo FROM dispositivos WHERE uuid_instalacion=?',(uid,)))
        print('Destinos:',r.query('SELECT d.estado,COUNT(*) AS cantidad FROM transferencias_destinos d JOIN dispositivos i ON i.id_dispositivo=d.id_dispositivo WHERE i.uuid_instalacion=? GROUP BY d.estado',(uid,)))
        print('Registro de sincronización:',DATA/'logs'/'sincronizacion.log')
    except Exception as exc:
        print('Error:',safe_error(exc), 'Código MySQL:',getattr(exc,'errno','no disponible'));return 1
    return 0
if __name__=='__main__':raise SystemExit(main())

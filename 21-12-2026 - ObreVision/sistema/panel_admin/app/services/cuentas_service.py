"""Edición de cuentas y contraseña propia; no modifica la política de roles."""
import bcrypt
import re
from app.services import usuarios_service as u, auth_service as auth, auditoria_service as audit
from app.services.permisos_service import verificar_en_bd


def editar(actor, datos, propio=False):
    uid=int(actor['id_usuario'] if propio else datos['id_usuario'])
    if not propio and uid==int(actor['id_usuario']):
        raise ValueError('Edita tu propia cuenta desde Mi perfil o Seguridad de cuentas.')
    nombre=str(datos.get('nombre') or '').strip()
    usuario=str(datos.get('usuario') or '').strip()
    if not 2 <= len(nombre) <= 100 or not re.fullmatch(r'[A-Za-z0-9_.-]{3,50}',usuario):
        raise ValueError('Nombre (2–100 caracteres) o usuario (3–50, letras, números, punto y guiones) inválido.')
    cnx=u._conectar(); cur=None
    try:
        cur=cnx.cursor(dictionary=True)
        if propio:
            if not verificar_en_bd(cur,uid,bloquear=True):raise PermissionError('Cuenta no autorizada.')
        else:
            u._autorizar(cur,int(actor['id_usuario']))
        row=u._objetivo(cur,uid)
        if row['eliminado']:raise ValueError('Restaura la cuenta antes de editarla.')
        if propio:
            cur.execute('SELECT password_hash, debe_cambiar_password FROM usuarios WHERE id_usuario=%s',(uid,))
            _verificar_actual(cur.fetchone(),datos.get('actual'))
        cur.execute('SELECT id_usuario FROM usuarios WHERE usuario=%s AND id_usuario<>%s',(usuario,uid))
        if cur.fetchone():raise ValueError('Ese nombre de usuario ya existe.')
        cur.execute('UPDATE usuarios SET nombre=%s, usuario=%s WHERE id_usuario=%s',(nombre,usuario,uid))
        audit.registrar('usuarios','perfil_editado','Datos de perfil actualizados.',entidad='usuario',id_entidad=uid,detalle=audit.diferencias(row,{'nombre':nombre,'usuario':usuario}),usuario=actor,cursor=cur)
        cnx.commit()
        return {'mensaje':'Perfil actualizado.', 'actor':{**actor,'nombre':nombre,'usuario':usuario} if uid==int(actor['id_usuario']) else None}
    except Exception as e:
        cnx.rollback()
        if getattr(e,'errno',None)==1062:raise ValueError('Ese nombre de usuario ya existe.') from None
        raise
    finally:u._cerrar(cnx,cur)


def _verificar_actual(row, actual):
    if not row or row['debe_cambiar_password']:raise PermissionError('Debes iniciar sesión nuevamente.')
    try: ok=bcrypt.checkpw(str(actual or '').encode('utf-8'),str(row['password_hash']).encode('utf-8'))
    except ValueError:ok=False
    if not ok:raise ValueError('La contraseña actual no es correcta.')


def cambiar_propia(actor, datos):
    uid=int(actor['id_usuario']); cnx=u._conectar();cur=None
    try:
        cur=cnx.cursor(dictionary=True)
        if not verificar_en_bd(cur,uid,bloquear=True):raise PermissionError('Cuenta no autorizada.')
        cur.execute('SELECT usuario,password_hash,debe_cambiar_password FROM usuarios WHERE id_usuario=%s FOR UPDATE',(uid,))
        row=cur.fetchone();actual=datos.get('actual');nueva=datos.get('nueva')
        _verificar_actual(row,actual)
        auth.validar_password_nueva(nueva,datos.get('confirmacion'),usuario=row['usuario'],anterior=actual)
        nuevo=bcrypt.hashpw(nueva.encode('utf-8'),bcrypt.gensalt(rounds=12)).decode('ascii')
        cur.execute('UPDATE usuarios SET password_hash=%s, debe_cambiar_password=0,password_temporal_expira=NULL,password_actualizado_en=NOW() WHERE id_usuario=%s',(nuevo,uid))
        audit.registrar('sesion','password_actualizada','Contraseña propia actualizada.',entidad='usuario',id_entidad=uid,usuario=actor,cursor=cur)
        cnx.commit();return {'mensaje':'Contraseña actualizada. Inicia sesión nuevamente.'}
    except Exception:cnx.rollback();raise
    finally:u._cerrar(cnx,cur)

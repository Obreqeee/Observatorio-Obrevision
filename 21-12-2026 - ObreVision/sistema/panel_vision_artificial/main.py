"""ObreVision IA 3.0 - Visor de aves con cámara DVR/NVR/IP o teléfono/webcam (pantalla completa)

- Dos conexiones: DVR / NVR / cámara IP (RTSP) y teléfono / webcam.
- Dos modos de detección: «Mira con recuadro» (se mueve la cámara a mano hasta que el ave
  queda en el recuadro central; 1,2 s de escaneo) y «Libre y múltiple» (cajas para todas las
  especies reconocidas). En ambos, cada especie tiene 40 s de enfriamiento.
- Solo MySQL: los avistamientos (con su imagen) se guardan únicamente en modo mira, con la
  cámara real y con MySQL conectado. Sin MySQL se detecta igual, pero no se guarda nada.
- Si la cámara se cae, se reproduce un video de la carpeta «videos_contingencia» (sin guardar
  nada) y se reintenta la cámara cada 5 s; al volver, la imagen se funde de vuelta a la cámara.
- F8 muestra u oculta los FPS y el rendimiento. ESC vuelve a las fuentes.
"""
from __future__ import annotations

import datetime
import math
import time
import os
import unicodedata
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
import base64
import threading
import queue

import customtkinter as ctk

# Importación de Pillow para procesamiento y difuminado del fondo del Lago Angostura
try:
    from PIL import Image, ImageFilter, ImageEnhance, ImageTk
    PIL_DISPONIBLE = True
except ImportError:
    PIL_DISPONIBLE = False

os.environ.setdefault('OPENCV_FFMPEG_LOGLEVEL','-8')
os.environ.setdefault('OPENCV_LOG_LEVEL','SILENT')
# Cargar .env ANTES de los servicios que establecen los tiempos por defecto.
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / '.env', override=False)
except ImportError:
    pass

from services.conectividad import fuente_red, fuente_telefono, probar_fuente
from services.visor_html import VisorHTMLLocal
from services.codificador_video import CodificadorVideo
from services.render_video import RenderVideo, mejores_visibles
from services.alertas_descubrimiento import AlertasDescubrimiento
from services.escaneo_aves import (
    EscanerAves, EstadoEscaneo, centro as centro_caja,
    _similar as cajas_similares, _iou as iou_cajas, PERDIDA_SEGUNDOS,
)
from services.descubrimientos_db import ColaDescubrimientos, TrabajoDescubrimiento, TrabajoCapturaPendiente
from services.multimedia_ia import start_sync, STATUS
import rutas_recursos as rr
from services.rendimiento_ia_service import MonitorRendimientoIA
from services.monitor_hardware_service import MonitorHardware
from services.modos_deteccion import EscanerMira, EscanerLibre, ENFRIAMIENTO_SEGUNDOS, ESCANEO_MIRA_SEGUNDOS
from services.fuente_continua import videos_contingencia, REINTENTO_SEGUNDOS
from services.motor_monitoreo_ia import (
    MotorMonitoreoIA, FuenteVideo, NOMBRES_ESPECIES, construir_url_rtsp,
    cv2,
)
from ui_shared.colors import (
    COLBUN_BACKGROUND, COLBUN_CARD, COLBUN_SURFACE_ALT,
    COLBUN_SECONDARY, COLBUN_TEXT, COLBUN_TEXT_SECONDARY,
    COLBUN_BORDER, COLBUN_BUTTON_HOVER,
)
from ui_shared.fonts import ui_font

# === PALETA DE COLORES REFINADA: LAGO ANGOSTURA (VARIANTE LUMINOSA Y CLARA) ===
COLOR_FONDO_BASE = "#102636"            # Azul lago profundo luminoso
COLOR_TARJETA_MARCO = "#16354A"         # Contenedor principal translúcido claro
COLOR_SUPERFICIE_OPCION = "#1E445E"     # Tarjetas interiores de opción en azul aguarina
COLOR_BORDE_CARD = "#38789C"            # Borde cian / turquesa brillante y definido
COLOR_TEXTO_TITULO = "#FFFFFF"          # Blanco puro brillante
COLOR_TEXTO_SUBTITULO = "#B0E0EF"       # Celeste glacial luminoso para textos secundarios
COLOR_BOTON_PRIMARIO = "#00A8E8"        # Azul cian eléctrico para botones principales
COLOR_BOTON_PRIMARIO_HOVER = "#0086BA"  # Hover cian profundo
COLOR_BOTON_CAMO = "#00B496"            # Verde esmeralda / Teal para Cámara Directa
COLOR_BOTON_HOVER_CAMO = "#008E76"      # Hover verde esmeralda
COLOR_BOTON_CERRAR_BG = "#C93B3B"       # Rojo carmesí con relieve para botón de cerrar
COLOR_BOTON_CERRAR_HOVER = "#A82B2B"    # Hover rojo intenso
COLOR_BOTON_CERRAR_BORDE = "#FF7B7B"    # Borde rojo luminoso para destacar profundidad
# =================================================================================

APP_DIR = Path(__file__).resolve().parent
# [obrevision-linux] En la Jetson el lanzador apunta a best.engine (TensorRT) si existe.
MODEL_PATH = Path(os.environ.get("OBREVISION_MODELO") or (APP_DIR / "assets" / "models" / "best.pt"))
CONTINGENCIA_DIR = APP_DIR / "videos_contingencia"   # videos de respaldo si la cámara se cae
LEEME_CONTINGENCIA = """VIDEOS DE CONTINGENCIA (RESPALDO)

Pon aquí uno o más videos de aves (.mp4, .avi, .mkv, .mov, .m4v o .webm).

Si la cámara (DVR/NVR/IP o teléfono/webcam) se desconecta, el visor reproduce estos
videos en bucle, sin cortes, mientras reintenta la cámara cada 5 segundos. Al volver
la señal, la imagen se funde de vuelta a la cámara.

Mientras corre un video de respaldo el visor detecta y muestra las aves, pero NO guarda
avistamientos ni imágenes en la base de datos.

Si esta carpeta está vacía se usan los videos de assets/videos (si hay).
"""

# Ruta de la imagen del Lago Angostura
RUTA_FONDO_LAGO = rr.ROOT / 'assets' / 'vision' / 'angostura-biobio.jpeg'

FORMATOS_VIDEO = (("Archivos de video", "*.mp4 *.avi *.mkv *.mov"), ("Todos los archivos", "*.*"))
COLOR_RECUADRO = "#66E6C8"
COLOR_ETIQUETA = "#123D64"

# Cada cuánto revisa la interfaz si hay un cuadro nuevo. 5 ms en Windows; en la Jetson un valor
# algo mayor libera CPU para decodificar video sin cambiar los FPS mostrados (IA_UI_FPS).
INTERVALO_UI_MS = max(1, min(40, int(os.getenv('IA_UI_POLL_MS', '5') or 5)))
VENTANA_VIDEO = "ObreVision - Monitoreo IA | ESC para volver"




class SistemaDeteccionIA(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title("ObreVision | Sistema 1 - Detección IA")
        self.minsize(880, 580)
        self.configure(fg_color=COLOR_FONDO_BASE)

        # Pantalla completa desde el inicio (Modo Quiosco)
        self.attributes("-fullscreen", True)

        # Se inicia el hilo de telemetría real (CPU/RAM y GPU sólo si hay sensor).
        self.monitor = MonitorRendimientoIA(MODEL_PATH)
        self.escaneo = None
        self.cola_db = None
        self._avisos_ia = []
        self._aviso_error = None

        self.motor = None
        self.en_monitoreo = False
        self._after_ui = None
        self._ultima_secuencia = -1
        self._ultima_dim = (0, 0)
        self._ventana_opencv = False
        self._mensaje = ""
        self._mensaje_tipo = "conexion"
        self._modo_formulario = False
        self._modo_deteccion = 'mira'    # 'mira' (recuadro central) o 'libre' (todas las especies)
        self._dialogo_modo_video = None
        self.visor_web = None
        self._usar_html = False
        self._aviso_seq = 0
        self._last_html_encoding = 0.0
        self.codificador = None
        self._render = None
        self._fps_visor = 0.0
        self._fps_contador = 0
        self._fps_inicio = time.monotonic()
        self._ultimo_envio_render = 0.0
        self._ui_fps_objetivo = max(15,min(120,int(os.getenv("IA_UI_FPS","60"))))
        # Control digital del visor. No emite comandos físicos al NVR/PTZ.
        self._zoom = 1.0
        self._centro_vista = None     # Coordenadas dentro del fotograma original
        self._cursor = None           # Coordenadas de la imagen mostrada por OpenCV
        self._cursor_habilitado = False
        self._arrastrando = False
        self._drag_anterior = None
        self._dim_fuente = (0, 0)
        self._vista_geometria = None  # origen x,y y escalas en el fotograma original

        # Variables para gestión dinámica de la imagen de fondo
        self.img_fondo_pil_base = None
        self.img_fondo_ctk = None
        self.lbl_fondo = None

        self._preparar_carpeta_contingencia()
        self._iconos = {}                 # especie -> icono (BGR/BGRA) del catálogo local
        self._f8_visible = False
        self._f8_hw = None
        self._f8_muestra = {}
        self._f8_hilo = None
        self._f8_stop = threading.Event()
        self._construir_selector()
        self._construir_visor_integrado()
        self._sync_stop=threading.Event()
        self._sync_thread=start_sync(self._sync_stop)
        self._actualizar_estado_bd()
        self.mostrar_selector()

        self.bind("<Escape>", self.salir_monitoreo)
        self.bind("<F8>", self._alternar_rendimiento)
        self.bind("<Control-q>", self.cerrar_aplicacion)
        self.protocol("WM_DELETE_WINDOW", self.cerrar_aplicacion)

    @staticmethod
    def _preparar_carpeta_contingencia():
        try:
            CONTINGENCIA_DIR.mkdir(parents=True, exist_ok=True)
            leeme = CONTINGENCIA_DIR / "LEEME.txt"
            if not leeme.exists():
                leeme.write_text(LEEME_CONTINGENCIA, encoding="utf-8")
        except OSError as exc:
            print("[IA] No se pudo preparar videos_contingencia:", exc)

    def _texto_contingencia(self):
        n = len(videos_contingencia(APP_DIR))
        if n:
            return f"Videos de respaldo: {n} (si la cámara se cae, se reproducen sin guardar nada)."
        return "Sin videos de respaldo: pon videos en la carpeta «videos_contingencia» del visor."

    def _cargar_y_procesar_fondo(self):
        """Carga la foto local del Lago Angostura y aplica difuminado."""
        if not PIL_DISPONIBLE:
            return None

        ruta_objetivo = RUTA_FONDO_LAGO
        if not ruta_objetivo.is_file():
            return None

        try:
            img_original = Image.open(ruta_objetivo).convert("RGB")
            img_blur = img_original.filter(ImageFilter.GaussianBlur(radius=18))
            potenciador_brillo = ImageEnhance.Brightness(img_blur)
            return potenciador_brillo.enhance(0.65)
        except Exception as e:
            print(f"[-] No se pudo procesar la imagen de fondo: {e}")
            return None

    def _construir_selector(self):
        self.selector = ctk.CTkFrame(self, fg_color='#0c202b', corner_radius=0)
        self.selector.grid_columnconfigure(1, weight=1)
        self.selector.grid_rowconfigure(1, weight=1)
        self._prueba_activa = False
        self._motor_anterior = None
        self._fuente_actual = None
        self._video_path = ''
        self._cargando = False
        self._inicio_carga = 0
        self._seccion = 'red'
        self._botones_seccion = {}
        self._formularios = {}
        header = ctk.CTkFrame(self.selector, fg_color='#112e3a', corner_radius=0)
        header.grid(row=0, column=0, columnspan=2, sticky='ew')
        ctk.CTkLabel(header, text='OBREVISION  /  VISIÓN ARTIFICIAL', font=ui_font('section_title', 19), text_color='#e5f4f3').pack(side='left', padx=26, pady=18)
        ctk.CTkButton(header, text='Cerrar aplicación', width=145, fg_color='#354955', hover_color='#57353a', command=self.cerrar_aplicacion).pack(side='right', padx=24)
        side = ctk.CTkFrame(self.selector, fg_color='#112e3a', width=250, corner_radius=0)
        side.grid(row=1, column=0, sticky='nsw'); side.grid_propagate(False)
        ctk.CTkLabel(side, text='FUENTES DE VIDEO', font=ui_font('caption_bold'), text_color='#8eb4bc', anchor='w').pack(fill='x', padx=20, pady=(30,12))
        for key, title in [('red','01   DVR / NVR / IP'),('telefono','02   Teléfono / webcam')]:
            b = ctk.CTkButton(side, text=title, anchor='w', height=52, corner_radius=8, font=ui_font('button', 14), fg_color='#193c49', hover_color='#265364', command=lambda k=key:self._mostrar_fuente(k))
            b.pack(fill='x', padx=14, pady=5); self._botones_seccion[key]=b
        self.estado_bd=ctk.CTkLabel(side,text='Procesamiento local',wraplength=210,justify='left',anchor='w',text_color='#95b8c1',font=ui_font('body'))
        self.estado_bd.pack(side='bottom',fill='x',padx=20,pady=25)
        body = ctk.CTkFrame(self.selector, fg_color='transparent')
        body.grid(row=1,column=1,sticky='nsew',padx=28,pady=20)
        body.grid_columnconfigure(0,weight=1); body.grid_rowconfigure(1,weight=1)
        self.titulo_fuente=ctk.CTkLabel(body,text='',font=ui_font('page_title',26),anchor='w',text_color='#eaf5f6')
        self.titulo_fuente.grid(row=0,column=0,sticky='ew',pady=(0,12))
        # Modo de detección: vale para las dos conexiones.
        modo=ctk.CTkFrame(body,fg_color='#173541',corner_radius=12)
        modo.grid(row=2,column=0,sticky='ew',pady=(12,0)); modo.grid_columnconfigure(1,weight=1)
        ctk.CTkLabel(modo,text='Modo de detección',font=ui_font('caption_bold'),text_color='#d0e7eb').grid(row=0,column=0,sticky='w',padx=16,pady=(12,4))
        self.modo_selector=ctk.CTkSegmentedButton(modo,values=['Mira con recuadro','Libre y múltiple'],height=40,
            selected_color='#167c71',selected_hover_color='#12675f',unselected_color='#254854',unselected_hover_color='#365c69',
            command=lambda _:self._actualizar_ayuda_modo())
        self.modo_selector.grid(row=0,column=1,sticky='ew',padx=(8,16),pady=(12,4)); self.modo_selector.set('Mira con recuadro')
        self.modo_ayuda=ctk.CTkLabel(modo,text='',wraplength=560,justify='left',anchor='w',text_color='#9bbec7',font=ui_font('body'))
        self.modo_ayuda.grid(row=1,column=0,columnspan=2,sticky='ew',padx=16,pady=(2,4))
        self.contingencia_info=ctk.CTkLabel(modo,text='',wraplength=560,justify='left',anchor='w',text_color='#ffd59a',font=ui_font('caption'))
        self.contingencia_info.grid(row=2,column=0,columnspan=2,sticky='ew',padx=16,pady=(0,12))
        self._actualizar_ayuda_modo()
        self.config_frame=ctk.CTkScrollableFrame(body,fg_color='#173541',corner_radius=14,border_width=1,border_color='#2b5360')
        self.config_frame.grid(row=1,column=0,sticky='nsew'); self.config_frame.grid_columnconfigure(0,weight=1)
        self._crear_formulario_camara()
        footer=ctk.CTkFrame(body,fg_color='#173541',corner_radius=12)
        footer.grid(row=3,column=0,sticky='ew',pady=(12,0)); footer.grid_columnconfigure(0,weight=1)
        self.estado_conexion=ctk.CTkLabel(footer,text='Configura una fuente para comenzar.',text_color='#b7d7df',anchor='w',justify='left',wraplength=480,font=ui_font('body'))
        self.estado_conexion.grid(row=0,column=0,columnspan=2,sticky='ew',padx=16,pady=(12,8))
        self.boton_prueba=ctk.CTkButton(footer,text='Probar conexión',height=42,fg_color='#305665',hover_color='#416b79',command=self._probar_conexion)
        self.boton_prueba.grid(row=1,column=0,sticky='e',padx=(12,8),pady=(0,14))
        self.boton_inicio=ctk.CTkButton(footer,text='Iniciar reconocimiento',height=42,width=195,fg_color='#167c71',hover_color='#12675f',command=self._iniciar_fuente)
        self.boton_inicio.grid(row=1,column=1,sticky='e',padx=(0,14),pady=(0,14))
        self._mostrar_fuente('red')
        self.pantalla_carga=ctk.CTkFrame(self,fg_color='#0c202b',corner_radius=0)
        panel=ctk.CTkFrame(self.pantalla_carga,fg_color='#173541',corner_radius=18,border_width=1,border_color='#315661')
        panel.place(relx=.5,rely=.5,anchor='center',relwidth=.68)
        ctk.CTkLabel(panel,text='OBREVISION  /  VISIÓN ARTIFICIAL',font=ui_font('caption_bold',14),text_color='#79c8c0').pack(pady=(32,14))
        ctk.CTkLabel(panel,text='Preparando reconocimiento',font=ui_font('page_title',28),text_color='#eaf5f6').pack(padx=20,pady=(0,10))
        self.carga_fuente=ctk.CTkLabel(panel,text='',font=ui_font('body'),text_color='#b7d7df');self.carga_fuente.pack(pady=(0,14))
        self.carga_barra=ctk.CTkProgressBar(panel,mode='indeterminate',height=7,progress_color='#64d6bc',fg_color='#30505b');self.carga_barra.pack(fill='x',padx=48,pady=(8,20))
        self.carga_estado=ctk.CTkLabel(panel,text='',font=ui_font('body',15),justify='left',text_color='#d4e9ed');self.carga_estado.pack(padx=25,pady=8)
        self.carga_tiempo=ctk.CTkLabel(panel,text='',font=ui_font('caption'),text_color='#9fbfc8');self.carga_tiempo.pack(pady=(5,12))
        ctk.CTkButton(panel,text='Cancelar y volver',fg_color='#354955',hover_color='#49606c',height=40,command=self.salir_monitoreo).pack(pady=(5,28))

    def _redimensionar_fondo(self, event):
        pass  # El nuevo centro de conexión no redimensiona imágenes en cada evento Tk.

    def _crear_formulario_camara(self):
        def pagina(key, description):
            f=ctk.CTkFrame(self.config_frame,fg_color='transparent'); f.grid_columnconfigure((0,1),weight=1)
            ctk.CTkLabel(f,text=description,justify='left',anchor='w',wraplength=560,text_color='#b7d7df',font=ui_font('body')).grid(row=0,column=0,columnspan=2,sticky='ew',padx=12,pady=(9,15))
            self._formularios[key]=f;return f
        def campo(f,row,col,label,default='',secret=False,span=1):
            w=ctk.CTkFrame(f,fg_color='transparent');w.grid(row=row,column=col,columnspan=span,sticky='ew',padx=12,pady=7)
            ctk.CTkLabel(w,text=label,anchor='w',font=ui_font('caption_bold'),text_color='#d0e7eb').pack(fill='x',pady=(0,4))
            e=ctk.CTkEntry(w,height=38,fg_color='#102a35',border_color='#42616b',show='*' if secret else '')
            e.pack(fill='x');e.insert(0,str(default));return e
        def opcion(f,row,col,label,values,default,command=None):
            w=ctk.CTkFrame(f,fg_color='transparent');w.grid(row=row,column=col,sticky='ew',padx=12,pady=7)
            ctk.CTkLabel(w,text=label,anchor='w',font=ui_font('caption_bold'),text_color='#d0e7eb').pack(fill='x',pady=(0,4))
            e=ctk.CTkOptionMenu(w,values=values,height=38,fg_color='#254854',button_color='#365c69',button_hover_color='#477785',command=command);e.pack(fill='x');e.set(default);return e
        f=pagina('red','Conecta una cámara IP o un DVR/NVR por su transmisión RTSP en la red local.')
        self.ip_entry=campo(f,1,0,'IP o nombre del equipo');self.puerto_entry=campo(f,1,1,'Puerto RTSP','554')
        self.perfil_option=opcion(f,2,0,'Perfil de transmisión',['Dahua / compatible','Hikvision','Personalizado'],'Dahua / compatible')
        self.canal_entry=campo(f,2,1,'Canal','1')
        self.usuario_entry=campo(f,3,0,'Usuario de visualización');self.clave_entry=campo(f,3,1,'Contraseña (no se guarda)',secret=True)
        self.subtipo_option=opcion(f,4,0,'Calidad',['0 - Principal','1 - Secundario'],'0 - Principal')
        self.alias_entry=campo(f,4,1,'Alias interno (opcional)')
        self.ruta_entry=campo(f,5,0,'Ruta RTSP opcional / personalizada',span=2)
        ctk.CTkLabel(f,text='Dahua y Hikvision usan rutas habituales. Para otros equipos consulta su ruta RTSP. HDMI no transmite video por IP.',wraplength=540,justify='left',text_color='#9bbec7',font=ui_font('caption')).grid(row=6,column=0,columnspan=2,sticky='w',padx=12,pady=7)
        f=pagina('telefono','Usa el teléfono mediante Camo Studio (cámara virtual de Windows) o una app que exponga un flujo de video RTSP/HTTP en la LAN.')
        self.telefono_tipo=opcion(f,1,0,'Tipo de conexión',['Camo / webcam','Video por IP'],'Camo / webcam',lambda _:self._actualizar_telefono())
        self.telefono_indice=campo(f,1,1,'Índice de cámara',os.getenv('CAMERA_SOURCE','1') if os.getenv('CAMERA_SOURCE','1').isdigit() else '1')
        self.telefono_url=campo(f,2,0,'URL completa del flujo de video',span=2,secret=True)
        self.telefono_ayuda=ctk.CTkLabel(f,text='',wraplength=530,justify='left',anchor='w',text_color='#9bbec7',font=ui_font('body'));self.telefono_ayuda.grid(row=3,column=0,columnspan=2,sticky='ew',padx=12,pady=18)
        self._actualizar_telefono()

    def _actualizar_telefono(self):
        camo=self.telefono_tipo.get()=='Camo / webcam'
        self.telefono_indice.configure(state='normal' if camo else 'disabled')
        self.telefono_url.configure(state='disabled' if camo else 'normal')
        self.telefono_ayuda.configure(text='Abre Camo Studio y verifica su vista previa. Selecciona el índice de cámara virtual (habitualmente 0 o 1) y prueba la conexión. No se selecciona otra cámara sin tu autorización.' if camo else 'Usa la URL directa de video indicada por la app, no su página web. El teléfono y este equipo deben estar en la misma red; no es necesario acceso a internet.')

    def _mostrar_fuente(self,key):
        if self._prueba_activa:return
        self._seccion=key
        for k,f in self._formularios.items():
            if k==key:f.grid(row=0,column=0,sticky='ew')
            else:f.grid_remove()
        for k,b in self._botones_seccion.items():b.configure(fg_color='#167c71' if k==key else '#193c49')
        self.titulo_fuente.configure(text={'red':'Conexión DVR / NVR / cámara IP','telefono':'Teléfono o webcam'}[key])
        self.estado_conexion.configure(text='Configura la fuente o comprueba que entrega video.',text_color='#b7d7df')
        self.contingencia_info.configure(text=self._texto_contingencia())

    def _actualizar_ayuda_modo(self):
        if self.modo_selector.get()=='Libre y múltiple':
            texto=('Detección libre: todas las especies que el modelo reconoce llevan su caja, en toda la imagen. '
                   f'Cada especie se anuncia como descubierta una vez cada {ENFRIAMIENTO_SEGUNDOS:.0f} s. No guarda imágenes.')
        else:
            texto=('Mira al centro con un recuadro: se mueve la cámara a mano hasta que el ave quede dentro del recuadro. '
                   f'En {ESCANEO_MIRA_SEGUNDOS:.1f} s queda descubierta y su especie lleva caja durante {ENFRIAMIENTO_SEGUNDOS:.0f} s. '
                   'Se guarda en MySQL (con su imagen) solo con la cámara real y MySQL conectado.').replace('.0 s',' s').replace('1.2 s','1,2 s')
        self.modo_ayuda.configure(text=texto)

    def _obtener_fuente(self):
        if self._seccion=='red':
            return fuente_red(self.ip_entry.get(),self.puerto_entry.get(),self.canal_entry.get(),self.subtipo_option.get()[0],self.usuario_entry.get().strip(),self.clave_entry.get(),self.ruta_entry.get(),self.perfil_option.get(),self.alias_entry.get())
        return fuente_telefono(self.telefono_tipo.get(),self.telefono_indice.get(),self.telefono_url.get())

    def _probar_conexion(self):
        if self._prueba_activa:return
        if self._motor_anterior and any(h.is_alive() for h in self._motor_anterior._hilos):
            self.estado_conexion.configure(text="La sesión anterior aún está liberando recursos.",text_color="#ffb4ad");return
        try:fuente=self._obtener_fuente()
        except (ValueError,TypeError) as exc:self.estado_conexion.configure(text=str(exc),text_color='#ffb4ad');return
        self._prueba_activa=True
        self.boton_prueba.configure(state='disabled');self.boton_inicio.configure(state='disabled')
        self.estado_conexion.configure(text='Comprobando recepción de video…',text_color='#b7d7df')
        resultado=queue.Queue(maxsize=1)
        threading.Thread(target=lambda:resultado.put(probar_fuente(fuente)),daemon=True).start()
        def revisar():
            try:ok,msg=resultado.get_nowait()
            except queue.Empty:self.after(100,revisar);return
            self._prueba_activa=False;self.boton_prueba.configure(state='normal');self.boton_inicio.configure(state='normal')
            self.estado_conexion.configure(text=msg,text_color='#89e3c9' if ok else '#ffb4ad')
        self.after(100,revisar)

    def _iniciar_fuente(self):
        if self._prueba_activa:return
        try:fuente=self._obtener_fuente()
        except (ValueError,TypeError) as exc:self.estado_conexion.configure(text=str(exc),text_color='#ffb4ad');return
        modo='libre' if self.modo_selector.get()=='Libre y múltiple' else 'mira'
        self.iniciar_monitoreo(fuente,modo)

    def _actualizar_estado_bd(self):
        info=STATUS.copy(); texto=info['text']+f"\nPendientes locales: {info['pending']}"
        self.estado_bd.configure(text=texto,text_color='#89e3c9' if info['connected'] else '#ffc78b')
        if hasattr(self,'estado_bd_visor'):self.estado_bd_visor.configure(text=texto.replace('\n',' · '))
        self.after(1200,self._actualizar_estado_bd)

    def mostrar_selector(self):
        self.deiconify();self.attributes('-fullscreen',True)
        self.pantalla_carga.pack_forget();self.visor_integrado.pack_forget();self.selector.pack(fill='both',expand=True)
        self.config(cursor='arrow');self.focus_force();self.en_monitoreo=False

    def iniciar_monitoreo(self, fuente, modo_deteccion='mira'):
        if self.en_monitoreo:
            return
        if self._motor_anterior and any(h.is_alive() for h in self._motor_anterior._hilos):
            self.estado_conexion.configure(text="La sesión anterior aún está liberando la cámara o el modelo. Intenta nuevamente.",text_color="#ffb4ad")
            return
        if cv2 is None:
            messagebox.showerror("OpenCV", "Falta instalar opencv-python (con interfaz).", parent=self)
            return
        if not MODEL_PATH.is_file():
            messagebox.showerror("Modelo no encontrado", f"Copia best.pt en:\n{MODEL_PATH}", parent=self)
            return

        # Verificación explícita en consola del archivo de pesos cargado
        stat_modelo = MODEL_PATH.stat()
        fecha_modelo = datetime.datetime.fromtimestamp(stat_modelo.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        peso_mb = stat_modelo.st_size / (1024 * 1024)
        print(f"[IA] Cargando modelo: {MODEL_PATH} | Tamaño: {peso_mb:.2f} MB | Modificado: {fecha_modelo}")

        self._modo_deteccion = modo_deteccion if modo_deteccion in ('mira', 'libre') else 'mira' 
        self._mensaje = "Preparando reconocimiento..."
        self._mensaje_tipo = "conexion"
        self._ultima_secuencia = -1
        self._ultima_dim = (0, 0)
        self._last_html_encoding=0.0
        self._zoom = 1.0
        self._centro_vista = None
        self._cursor = None
        self._cursor_habilitado = False
        self._arrastrando = False
        self._drag_anterior = None
        self._dim_fuente = (0, 0)
        self._vista_geometria = None
        self.selector.pack_forget()
        self.pantalla_carga.pack(fill="both",expand=True)
        self.carga_barra.start()
        self.carga_fuente.configure(text=f"Fuente: {fuente.alias}")
        self._cargando=True
        self._inicio_carga=time.monotonic()
        self._fuente_actual=fuente
        self.estado_conexion.configure(text="Sesión iniciada.",text_color="#b7d7df")
        # Las credenciales permanecen solamente en la fuente de esta sesión.
        self.clave_entry.delete(0,"end")
        if self._seccion=="telefono" and self.telefono_tipo.get()=="Video por IP":self.telefono_url.delete(0,"end")

        self.escaneo = EscanerLibre() if self._modo_deteccion == 'libre' else EscanerMira()
        self.cola_db = ColaDescubrimientos()
        self._avisos_ia.clear()
        self._aviso_error = None
        self.motor = MotorMonitoreoIA(fuente, MODEL_PATH, self.monitor,
                                      videos_contingencia=videos_contingencia(APP_DIR))
        self.en_monitoreo = True
        self.motor.iniciar()
        self._vigilar_carga()

    def _vigilar_carga(self):
        """Orden de carga: 1) modelo YOLO, 2) conexión MySQL, 3) cámara (o video de respaldo)."""
        self._after_ui=None
        if not self.en_monitoreo or not self.motor:return
        m=self.motor
        if m.error_fatal:
            error=m.error_fatal;self.salir_monitoreo();self.estado_conexion.configure(text=error,text_color="#ffb4ad");return
        for tipo,msg in m.leer_mensajes():
            if tipo in ("conexion","error","modelo"):self._mensaje=msg
        modelo=m.modelo_listo.is_set();arranque=m.arranque_listo.is_set();inferencia=m.primera_inferencia.is_set()
        mysql=STATUS.get('connected')
        fuente=m.estado_fuente
        if not modelo:camara='Cámara: espera al modelo'
        elif not arranque:camara='Conectando a la cámara…'
        elif fuente=='camara':camara='Cámara conectada'
        elif fuente=='contingencia':camara='Cámara sin señal · video de respaldo (reintento cada 5 s)'
        else:camara='Cámara sin señal y sin videos de respaldo · reintentando'
        self.carga_estado.configure(text=("1. Modelo YOLO cargado" if modelo else "1. Cargando modelo YOLO…")+"\n"
            +("2. MySQL conectado" if mysql else "2. Sin MySQL: se detectará, pero no se guardará")+"\n"
            +"3. "+camara+("\n4. Primera inferencia lista" if inferencia else ""))
        self.carga_tiempo.configure(text=f"{int(time.monotonic()-self._inicio_carga)} s · {self._mensaje}")
        if time.monotonic()-self._inicio_carga>180 and not modelo:
            self.salir_monitoreo();self.estado_conexion.configure(text="El modelo no terminó de cargar. Revisa la consola.",text_color="#ffb4ad");return
        if modelo and arranque and (inferencia or fuente=='sin_senal'):
            self.carga_barra.stop();self._cargando=False
            if not self._abrir_visor():
                self.salir_monitoreo();return
            self.pantalla_carga.pack_forget();self.visor_integrado.pack(fill="both",expand=True);self._mensaje=""
            self._actualizar_visor();return
        self._after_ui=self.after(100,self._vigilar_carga)

    def _construir_visor_integrado(self):
        self.visor_integrado=ctk.CTkFrame(self,fg_color='#08191f',corner_radius=0)
        # Pantalla completa: la barra superior y el pie no se muestran (Esc vuelve, F8 rendimiento).
        # Sus etiquetas se siguen actualizando; los avisos importantes salen discretos sobre el video.
        barra=ctk.CTkFrame(self.visor_integrado,fg_color='#112e3a',corner_radius=0)
        ctk.CTkLabel(barra,text='OBREVISION  /  VISIÓN ARTIFICIAL',font=ui_font('section_title',19),text_color='#e5f4f3').pack(side='left',padx=24,pady=12)
        self.visor_info=ctk.CTkLabel(barra,text='Preparando señal',text_color='#9bcac5');self.visor_info.pack(side='left',padx=15)
        ctk.CTkButton(barra,text='Volver a fuentes  ·  Esc',fg_color='#305665',hover_color='#416b79',command=self.salir_monitoreo).pack(side='right',padx=20,pady=10)
        self.video_canvas=tk.Canvas(self.visor_integrado,bg='#071318',highlightthickness=0,cursor='crosshair')
        self.video_canvas.pack(fill='both',expand=True)
        self._canvas_image=self.video_canvas.create_image(0,0,anchor='nw')
        self._canvas_msg=self.video_canvas.create_text(0,0,text='Preparando señal…',fill='#b7d7df',font=('Segoe UI',18))
        self._canvas_transform=None;self._photo=None
        self.alertas = AlertasDescubrimiento(self.video_canvas, APP_DIR / "web")
        self.video_canvas.bind('<Motion>',self._canvas_motion)
        self.video_canvas.bind('<Leave>',self._canvas_leave)
        self.video_canvas.bind('<ButtonPress-3>',self._canvas_pan_start)
        self.video_canvas.bind('<ButtonRelease-3>',self._canvas_pan_end)
        self.video_canvas.bind('<MouseWheel>',self._canvas_zoom)
        self.video_canvas.bind('<Button-4>',self._canvas_zoom)
        self.video_canvas.bind('<Button-5>',self._canvas_zoom)
        self.video_canvas.bind('<Configure>',lambda e:self.video_canvas.coords(self._canvas_msg,e.width/2,e.height/2))
        self._canvas_estado=self.video_canvas.create_text(18,0,text='',anchor='sw',fill='#d9e8e6',font=('Segoe UI',11))
        self.video_canvas.bind('<Configure>',lambda e:(self.video_canvas.coords(self._canvas_msg,e.width/2,e.height/2),
                                                       self.video_canvas.coords(self._canvas_estado,18,e.height-14)),add='+')
        pie=ctk.CTkFrame(self.visor_integrado,fg_color='#112e3a',corner_radius=0)
        self.visor_ayuda=ctk.CTkLabel(pie,text='',text_color='#b7d7df',anchor='w');self.visor_ayuda.pack(side='left',padx=24,pady=9)
        self.estado_bd_visor=ctk.CTkLabel(pie,text='',text_color='#89c8d0');self.estado_bd_visor.pack(side='right',padx=14)

    def _abrir_visor(self):
        self._usar_html=False;self._ventana_opencv=False;self.visor_web=None
        self._canvas_transform=None;self._photo=None
        self._render=RenderVideo()
        self._fps_visor=0.;self._fps_contador=0;self._fps_inicio=time.monotonic();self._ultimo_envio_render=0.
        self.alertas.limpiar()
        self.video_canvas.itemconfigure(self._canvas_image,image='')
        self.video_canvas.itemconfigure(self._canvas_msg,state='normal',text='Preparando señal…')
        # La cámara se mueve a mano: el mouse no controla nada sobre el video.
        try:self.video_canvas.configure(cursor='none')
        except tk.TclError:self.video_canvas.configure(cursor='arrow')
        self.visor_ayuda.configure(text=self._ayuda_visor())
        print('[IA] Visor integrado: preparación de video en hilo independiente; objetivo visual',self._ui_fps_objetivo,'FPS.')
        return PIL_DISPONIBLE

    def _canvas_point(self,e):
        if not self._canvas_transform:return None
        ox,oy,w,h,ancho,alto=self._canvas_transform
        if not (ox<=e.x<ox+w and oy<=e.y<oy+h):return None
        return ((e.x-ox)*ancho/w,(e.y-oy)*alto/h)

    def _canvas_motion(self,e):
        if self._modo_deteccion!='cursor':return
        p=self._canvas_point(e)
        if p is None:self._cursor_habilitado=False;return
        if self._arrastrando and self._drag_anterior:
            cx,cy=self._centro_vista or (self._dim_fuente[0]/2,self._dim_fuente[1]/2)
            self._centro_vista=(cx-(p[0]-self._drag_anterior[0])/self._zoom,cy-(p[1]-self._drag_anterior[1])/self._zoom)
            self._drag_anterior=p
        self._cursor=p;self._cursor_habilitado=not self._arrastrando

    def _canvas_leave(self,e):
        self._cursor_habilitado=False;self._arrastrando=False;self._drag_anterior=None

    def _canvas_pan_start(self,e):
        if self._modo_deteccion!='cursor':return
        self._drag_anterior=self._canvas_point(e);self._arrastrando=bool(self._drag_anterior);self._cursor_habilitado=False

    def _canvas_pan_end(self,e):
        self._arrastrando=False;self._drag_anterior=None;self._canvas_motion(e)

    def _canvas_zoom(self,e):
        if self._modo_deteccion!='cursor':return
        p=self._canvas_point(e)
        if p is None or not self._dim_fuente[0]:return
        ancho,alto=self._dim_fuente;fuente=self._punto_fuente(p,self._geometria(ancho,alto))
        up=(getattr(e,'delta',0)>0 or getattr(e,'num',0)==4)
        nuevo=self._limitar(self._zoom*(1.18 if up else 1/1.18),1.,4.)
        self._zoom=nuevo;self._centro_vista=(fuente[0]+(ancho/2-p[0])/nuevo,fuente[1]+(alto/2-p[1])/nuevo)
        self._cursor=p

    def _mostrar_video_integrado(self, resultado):
        ppm,transform=resultado
        ox,oy,w,h,ancho,alto=transform
        self._canvas_transform=transform
        # Una única imagen Tk reutilizable, con los bytes RGB ya preparados.
        if self._photo is None:
            self._photo=tk.PhotoImage(width=w,height=h,data=ppm,format='PPM')
            self.video_canvas.itemconfigure(self._canvas_image,image=self._photo)
        else:
            self._photo.configure(width=w,height=h,data=ppm,format='PPM')
        self.video_canvas.coords(self._canvas_image,ox,oy)
        self.video_canvas.itemconfigure(self._canvas_image,state='normal')
        self.video_canvas.itemconfigure(self._canvas_msg,state='hidden')
        self._fps_contador+=1

    def _telemetria_visor(self,ahora):
        dt=ahora-self._fps_inicio
        if dt<1.:return
        self._fps_visor=self._fps_contador/dt;self._fps_contador=0;self._fps_inicio=ahora
        d=self.motor.obtener_diagnostico()
        modo='Mira con recuadro' if self._modo_deteccion=='mira' else 'Libre y múltiple'
        fuente={'camara':'Cámara en vivo','contingencia':'Video de respaldo','sin_senal':'Sin señal'}.get(d['fuente'],'Conectando')
        info=f"{fuente}  ·  {modo}  ·  {self._fps_visor:.0f} FPS"
        if self.visor_info.cget('text')!=info:self.visor_info.configure(text=info)

    @staticmethod
    def _nombre_cv(codigo):
        nombre = NOMBRES_ESPECIES.get(codigo, codigo.replace("_", " ").capitalize())
        return "".join(
            c for c in unicodedata.normalize("NFKD", nombre)
            if not unicodedata.combining(c)
        )

    @staticmethod
    def _texto_cv(texto):
        return "".join(c for c in unicodedata.normalize("NFKD", str(texto))
                       if not unicodedata.combining(c)).encode("ascii", "ignore").decode("ascii")

    @staticmethod
    def _rotulo(visual, texto, origen, escala=.64, bg=(20, 65, 58), grosor=2):
        fuente=cv2.FONT_HERSHEY_SIMPLEX
        texto=SistemaDeteccionIA._texto_cv(texto)
        ancho, alto = visual.shape[1], visual.shape[0]
        (tw,th),base=cv2.getTextSize(texto,fuente,escala,grosor)
        x=max(0,min(ancho-tw-16,int(origen[0])));y=max(th+12,min(alto-8,int(origen[1])))
        cv2.rectangle(visual,(x,y-th-10),(min(ancho-1,x+tw+14),min(alto-1,y+base+4)),bg,-1,cv2.LINE_AA)
        cv2.putText(visual,texto,(x+7,y),fuente,escala,(248,255,251),grosor,cv2.LINE_AA)

    @staticmethod
    def _rectangulo_punteado(visual, bbox, color, grosor=3):
        x1,y1,x2,y2=[int(v) for v in bbox]
        tramo=max(18,min(x2-x1,y2-y1)//6)
        for a,b in [((x1,y1),(x1+tramo,y1)),((x1,y1),(x1,y1+tramo)),
                    ((x2,y1),(x2-tramo,y1)),((x2,y1),(x2,y1+tramo)),
                    ((x1,y2),(x1+tramo,y2)),((x1,y2),(x1,y2-tramo)),
                    ((x2,y2),(x2-tramo,y2)),((x2,y2),(x2,y2-tramo))]:
            cv2.line(visual,a,b,color,grosor,cv2.LINE_AA)

    @staticmethod
    def _captura_jpeg(frame, bbox, cajas_adicionales=()):
        """Captura del fotograma original con las aves confirmadas señaladas."""
        imagen=frame.copy()
        for caja in (bbox, *cajas_adicionales):
            x1,y1,x2,y2=map(int,caja)
            cv2.rectangle(imagen,(x1,y1),(x2,y2),(42,230,122),
                          max(2,imagen.shape[1]//360),cv2.LINE_AA)
        alto,ancho=imagen.shape[:2]
        factor=min(1.,900/max(1,ancho),720/max(1,alto))
        if factor<1:
            imagen=cv2.resize(imagen,(round(ancho*factor),round(alto*factor)),interpolation=cv2.INTER_AREA)
        ok,codificada=cv2.imencode('.jpg',imagen,[cv2.IMWRITE_JPEG_QUALITY,77])
        if not ok:raise RuntimeError('OpenCV no pudo preparar la captura JPEG.')
        return bytes(codificada),imagen.shape[1],imagen.shape[0]

    def _puede_guardar(self):
        """Solo se guarda (en MySQL, con imagen) en modo mira, con la cámara real y MySQL conectado."""
        m=self.motor
        return (self._modo_deteccion=='mira' and m is not None and not m.contingencia
                and m.estado_fuente=='camara' and bool(STATUS.get('connected')))

    def _icono_especie(self, codigo):
        """Nombre e icono de la especie desde el catálogo (se cachea por especie)."""
        if codigo in self._iconos:return self._iconos[codigo]
        nombre=NOMBRES_ESPECIES.get(codigo,codigo.replace('_',' ').capitalize());icono=None
        try:
            from services.cola_local import especie_local
            import numpy as np
            e,img=especie_local(codigo)
            if e and e.get('nombre_comun'):nombre=e['nombre_comun']
            datos=rr.read(img['ruta_relativa'],img['tipo_mime'],img.get('sha256')) if img else None
            if datos:
                icono=cv2.imdecode(np.frombuffer(datos,dtype=np.uint8),cv2.IMREAD_UNCHANGED)
                if icono is not None:
                    h,w=icono.shape[:2];f=min(1.,96/max(h,w))
                    if f<1:icono=cv2.resize(icono,(max(1,round(w*f)),max(1,round(h*f))),interpolation=cv2.INTER_AREA)
        except Exception as exc:
            print('[IA] Icono de',codigo,':',type(exc).__name__)
        self._iconos[codigo]=(nombre,icono)
        return nombre,icono

    def _registrar_confirmaciones(self, frame, eventos):
        """Cada especie descubierta: aviso «Ave descubierta» con su icono, al instante.
        Además se guarda en MySQL solo si corresponde (ver _puede_guardar)."""
        if self.motor is None:return
        guardar=self._puede_guardar() and self.cola_db is not None
        for ev in eventos:
            nombre,icono=self._icono_especie(ev['codigo'])
            self._aviso_seq+=1
            self._avisos_ia.append({'inicio':time.monotonic(),'id':self._aviso_seq,'nombre':nombre,
                                    'bbox':ev['bbox'],'icono':icono,'avatar_src':''})
            self._avisos_ia=self._avisos_ia[-4:]
            self.alertas.agregar(nombre,icono)
            if self.monitor is not None:
                self.monitor.registrar_eventos(self.motor.token,[{'confidence':float(ev['confianza']),'count':int(ev['cantidad_detectada'])}])
            if not guardar:
                print('[IA] Ave descubierta:',nombre,'| no se guarda (',
                      'modo libre' if self._modo_deteccion=='libre' else 'video de respaldo' if self.motor.contingencia else 'sin MySQL',')')
                continue
            adicionales=tuple(b for b in ev.get('bboxes_grupo',()) if b!=ev['bbox'])
            try:
                trabajo=TrabajoCapturaPendiente(
                    codigo=ev['codigo'],confianza=ev['confianza'],
                    confianza_promedio=ev['confianza_promedio'],
                    cantidad=ev['cantidad_detectada'],bbox=tuple(ev['bbox']),
                    frame=frame,cajas=adicionales,origen='camara',
                    fuente=self.motor.fuente.alias,
                )
                if not self.cola_db.enviar(trabajo):
                    self._aviso_error=(time.monotonic(),'Cola de capturas llena; captura no registrada')
            except Exception as error:
                self._aviso_error=(time.monotonic(),str(error)[:90])

    def _recibir_descubrimientos(self):
        """Resultados del guardado (el aviso al visitante ya se mostró al descubrir)."""
        if self.cola_db is None:return
        for res in self.cola_db.leer():
            if res.get('ok') and res.get('registrado'):
                print('[IA] Guardado para MySQL:',res.get('nombre'))
            elif not res.get('ok'):
                mensaje=res.get('motivo','error de MySQL')
                print('[IA] No se guardó:',mensaje)
                self._aviso_error=(time.monotonic(),mensaje[:105])

    @staticmethod
    def _pintar_avatar(visual,icono,cx,cy,tam):
        alto,ancho=visual.shape[:2]
        cx=int(cx);cy=int(cy);tam=int(tam)
        if icono is None:
            cv2.circle(visual,(max(0,min(ancho-1,cx)),max(0,min(alto-1,cy))),
                       tam//2,(40,217,141),-1,cv2.LINE_AA)
            cv2.putText(visual,'?',(cx-tam//5,cy+tam//5),cv2.FONT_HERSHEY_SIMPLEX,
                        max(.7,tam/60), (16,52,39),3,cv2.LINE_AA)
            return
        try:
            icono=cv2.resize(icono,(tam,tam),interpolation=cv2.INTER_AREA)
            x1=max(0,cx-tam//2);y1=max(0,cy-tam//2)
            x2=min(ancho,cx+tam//2);y2=min(alto,cy+tam//2)
            if x2<=x1 or y2<=y1:return
            ix=x1-(cx-tam//2);iy=y1-(cy-tam//2)
            parte=icono[iy:iy+y2-y1,ix:ix+x2-x1]
            destino=visual[y1:y2,x1:x2]
            if parte.shape[2]==4:
                a=parte[:,:,3:4].astype('float32')/255.0
                destino[:]=(parte[:,:,:3]*a+destino*(1-a)).astype('uint8')
            else:destino[:]=parte[:,:,:3]
        except Exception:pass

    @staticmethod
    def _limitar(valor, minimo, maximo):
        return max(minimo, min(maximo, valor))

    def _geometria(self, ancho, alto):
        """Recorte central del video con la forma de la pantalla: el video la llena entera, sin barras."""
        cw,ch=self.video_canvas.winfo_width(),self.video_canvas.winfo_height()
        if cw>10 and ch>10:
            aspecto=cw/ch
            if ancho/alto>aspecto:
                vw,vh=alto*aspecto,float(alto)
            else:
                vw,vh=float(ancho),ancho/aspecto
            x1=int(round((ancho-vw)/2.));y1=int(round((alto-vh)/2.))
            x2=min(ancho,x1+max(1,int(round(vw))));y2=min(alto,y1+max(1,int(round(vh))))
            return (x1,y1,x2,y2,ancho/max(1,x2-x1),alto/max(1,y2-y1))
        return self._geometria_zoom(ancho,alto)

    def _geometria_zoom(self, ancho, alto):
        """Área visible en unidades del video; imagen mostrada conserva tamaño original."""
        zoom = max(1., min(4., self._zoom))
        vw, vh = ancho/zoom, alto/zoom
        if self._centro_vista is None:
            self._centro_vista = (ancho/2., alto/2.)
        cx = self._limitar(self._centro_vista[0], vw/2., ancho-vw/2.)
        cy = self._limitar(self._centro_vista[1], vh/2., alto-vh/2.)
        self._centro_vista = (cx, cy)
        # Límites enteros usados exactamente tanto para el recorte como para las cajas.
        x1 = int(round(cx-vw/2.))
        y1 = int(round(cy-vh/2.))
        x1 = max(0, min(x1, ancho-1))
        y1 = max(0, min(y1, alto-1))
        x2 = min(ancho, max(x1+1, int(round(cx+vw/2.))))
        y2 = min(alto, max(y1+1, int(round(cy+vh/2.))))
        return (x1, y1, x2, y2, ancho/max(1, x2-x1), alto/max(1, y2-y1))

    def _punto_fuente(self, punto, geometria):
        x1, y1, x2, y2, sx, sy = geometria
        return (self._limitar(x1+punto[0]/sx, 0., self._dim_fuente[0]-1.),
                self._limitar(y1+punto[1]/sy, 0., self._dim_fuente[1]-1.))

    @staticmethod
    def _caja_vista(caja, geometria):
        ox, oy, _, _, sx, sy = geometria
        x1, y1, x2, y2 = caja
        return (round((x1-ox)*sx), round((y1-oy)*sy),
                round((x2-ox)*sx), round((y2-oy)*sy))

    def _estado_vista(self, estado, geometria):
        """Transforma solo la visualización; MySQL recibe la caja original."""
        def trasladar(lista):
            return [{**r, 'caja': self._caja_vista(r['caja'], geometria)} for r in lista]
        return EstadoEscaneo(
            self._caja_vista(estado.foco, geometria),
            trasladar(estado.pendientes), trasladar(estado.confirmados),
            estado.descubrimientos, estado.objetivo,
        )

    def _imagen_vista(self, frame, geometria, ancho_max=None):
        x1, y1, x2, y2, _, _ = geometria
        recorte = frame[y1:y2, x1:x2]
        alto, ancho = frame.shape[:2]
        if recorte.shape[:2] == (alto, ancho):
            return frame
        # Zoom para HTML: no agrandar un video 4K para volver a reducirlo en JPEG.
        if ancho_max is not None:
            ancho_salida = min(ancho, ancho_max)
            alto_salida = max(1, round(alto * ancho_salida / ancho))
        else:
            ancho_salida, alto_salida = ancho, alto
        return cv2.resize(recorte, (ancho_salida, alto_salida),
                          interpolation=cv2.INTER_LINEAR)

    def _evento_raton(self, evento, x, y, flags, _userdata):
        if self._modo_deteccion != 'cursor' or not self.en_monitoreo:
            return
        ancho,alto = self._dim_fuente
        if ancho <= 0 or alto <= 0:
            return
        if evento == cv2.EVENT_RBUTTONDOWN:
            self._arrastrando = True
            self._drag_anterior = (x,y)
            self._cursor_habilitado = False
        elif evento == cv2.EVENT_RBUTTONUP:
            self._arrastrando = False
            self._drag_anterior = None
        elif evento == cv2.EVENT_MOUSEMOVE:
            if self._arrastrando and self._drag_anterior:
                antx,anty=self._drag_anterior
                ox,oy=self._centro_vista or (ancho/2.,alto/2.)
                self._centro_vista=(ox-(x-antx)/self._zoom,oy-(y-anty)/self._zoom)
                self._drag_anterior=(x,y)
            self._cursor=(x,y)
        elif evento == cv2.EVENT_LBUTTONDOWN:
            self._cursor=(x,y)
            self._cursor_habilitado=True
        elif evento == cv2.EVENT_LBUTTONUP:
            self._cursor_habilitado=False
        elif evento == cv2.EVENT_MOUSEWHEEL:
            try:
                delta=cv2.getMouseWheelDelta(flags)
            except (AttributeError,TypeError):
                delta=1 if flags>0 else -1
            if delta:
                geom=self._geometria(ancho,alto)
                fuente=self._punto_fuente((x,y),geom)
                nuevo=self._limitar(self._zoom*(1.25 if delta>0 else .8),1.,4.)
                self._zoom=nuevo
                self._centro_vista=(fuente[0]+(ancho/2.-x)/nuevo,
                                    fuente[1]+(alto/2.-y)/nuevo)
                self._cursor=(x,y)

    def _pintar_fotograma(self, frame, estado):
        visual=frame.copy()
        alto,ancho=visual.shape[:2]
        grosor=max(2,int(min(ancho,alto)/380))
        escala=max(.53,min(.93,alto/1000))
        fuente=cv2.FONT_HERSHEY_SIMPLEX
        en_carga=bool(estado.pendientes)
        if self._modo_deteccion == 'cursor' and self._cursor_habilitado and not self._arrastrando and not en_carga:
            x1,y1,x2,y2=estado.foco;cx,cy=(x1+x2)//2,(y1+y2)//2
            radio=max(22,int(min(x2-x1,y2-y1)*.32))
            for ang in (25,115,205,295):
                cv2.ellipse(visual,(cx,cy),(radio,radio),0,ang,ang+48,(235,218,132),grosor,cv2.LINE_AA)
        pendientes=sorted(mejores_visibles(estado.pendientes,(0,0,ancho,alto)),key=lambda x:(not x['prioritario'],x['id']))
        for idx,r in enumerate(pendientes):
            x1,y1,x2,y2=map(int,r['caja'])
            if x2<0 or y2<0 or x1>=ancho or y1>=alto:continue
            progreso=r['progreso'];cx,cy=(x1+x2)//2,(y1+y2)//2
            radio=max(24,min(int(min(ancho,alto)*.24),int(max(x2-x1,y2-y1)*.62)))
            for ang in (25,115,205,295):
                cv2.ellipse(visual,(cx,cy),(radio,radio),0,ang,ang+52,(98,210,170),grosor,cv2.LINE_AA)
            cv2.ellipse(visual,(cx,cy),(radio+7,radio+7),0,210,330,(36,85,76),grosor+2,cv2.LINE_AA)
            cv2.ellipse(visual,(cx,cy),(radio+7,radio+7),0,210,210+int(120*progreso),(107,255,186),grosor+2,cv2.LINE_AA)
            if idx<3:
                texto=f'ANALIZANDO {int(progreso*100)}%' if progreso<.99 else 'VERIFICANDO CONFIANZA'
                self._rotulo(visual,texto,(max(4,cx-radio),max(24,cy-radio-12)),max(.48,escala*.78),(24,84,57),1)
        for r in mejores_visibles(estado.confirmados,(0,0,ancho,alto)):
            x1,y1,x2,y2=map(int,r['caja'])
            if x2 < 0 or y2 < 0 or x1 >= ancho or y1 >= alto:
                continue
            cv2.rectangle(visual,(x1,y1),(x2,y2),(235,204,65),grosor+1,cv2.LINE_AA)
            etiqueta=f"{self._nombre_cv(r['codigo'])} | {r['confianza']*100:.0f}% | {r['restante']:.0f}s"
            self._rotulo(visual,etiqueta,(x1,max(22,y1-8)),escala,(105,68,23),2)
        # Cabecera translúcida con la actividad real.
        banda=visual[:min(52,alto)];capa=banda.copy();capa[:]=(19,40,42)
        cv2.addWeighted(capa,.75,banda,.25,0,banda)
        cabecera = ('OBREVISION IA  |  MULTIPLE: HASTA 4 CAJAS POR ESPECIE  |  ESC: VOLVER'
                    if self._modo_deteccion == 'multiple'
                    else 'OBREVISION IA  |  ACERCA EL CURSOR AL AVE  |  ESC: VOLVER')
        cv2.putText(visual,cabecera,
                    (max(14,int(ancho*.018)),min(34,alto-4)),fuente,
                    max(.44,min(.7,ancho/1650)),(208,255,236),1,cv2.LINE_AA)
        if self._modo_deteccion == 'multiple':
            self._rotulo(visual, 'BUSQUEDA AUTOMATICA EN TODO EL VIDEO  |  ESCANEO 1.5 S',
                         (18, max(82, alto-54)), .48, (30, 54, 62), 1)
        else:
            self._rotulo(visual,
                         f'ZOOM {self._zoom:.2f}x  |  ESCANEO AUTOMATICO  |  CLIC DER: MOVER',
                         (18, max(82, alto-54)), .48, (30, 54, 62), 1)
            if not self._cursor_habilitado:
                self._rotulo(visual, 'ACERCA EL CURSOR A UN AVE PARA ESCANEAR',
                             (18, max(65, alto-92)), .53, (40, 62, 63), 1)
        ahora=time.monotonic()
        # Aviso de logro: aparece tras confirmarse la transacción con MySQL.
        self._avisos_ia=[av for av in self._avisos_ia if ahora-av['inicio']<=3.7]
        for i,av in enumerate(self._avisos_ia[-2:]):
            dt=ahora-av['inicio']
            ancho_toast=min(ancho-28,max(340,int(ancho*.48)))
            x=(ancho-ancho_toast)//2;y=64+i*85
            if dt<3.2:
                capa=visual.copy()
                cv2.rectangle(capa,(x,y),(x+ancho_toast,y+72),(25,72,53),-1,cv2.LINE_AA)
                cv2.addWeighted(capa,.83,visual,.17,0,visual)
                cv2.rectangle(visual,(x,y),(x+ancho_toast,y+72),(82,245,143),2,cv2.LINE_AA)
                cv2.putText(visual,'* AVE DESCUBIERTA *',(x+18,y+28),fuente,
                            .73,(130,255,183),2,cv2.LINE_AA)
                self._rotulo(visual,av['nombre'],(x+14,y+55),.62,(25,72,53),1)
            if dt<2.65:
                caja_icono = (self._caja_vista(av['bbox'], self._vista_geometria)
                              if self._vista_geometria is not None else av['bbox'])
                base_x=(caja_icono[0]+caja_icono[2])/2
                base_y=min(alto-65,(caja_icono[1]+caja_icono[3])/2)
                if dt<1.5:
                    etapa=dt/.75
                    avance=etapa%1
                    salto=-70*(4*avance*(1-avance))
                    px=base_x+(15 if etapa>=1 else 0)
                    py=base_y+salto
                else:
                    avance=min(1.,(dt-1.5)/1.15)
                    px=base_x+(ancho+90-base_x)*(avance**1.22)
                    py=base_y+min(8,8*math.sin(avance*math.pi*6))
                self._pintar_avatar(visual,av['icono'],px,py,min(170,max(112,ancho//9)))
        if self._aviso_error and ahora-self._aviso_error[0]<4.5:
            self._rotulo(visual,'SIN SINCRONIZAR MYSQL: '+self._aviso_error[1],
                         (20,alto-27),.58,(45,49,133),1)
        elif self._mensaje:
            self._rotulo(visual,self._mensaje,(20,alto-27),.63,
                         (45,49,133) if self._mensaje_tipo=='error' else (29,69,75),1)
        return visual

    def _procesar_controles_web(self):
        """Aplica en el hilo Tk los controles recibidos por HTTP local."""
        visor = self.visor_web
        for ev in visor.recoger_controles():
            tipo = ev.get('tipo')
            if tipo == 'salir':
                self.salir_monitoreo()
                return True
            if self._modo_deteccion != 'cursor':
                continue
            ancho, alto = self._dim_fuente
            if ancho <= 0 or alto <= 0:
                continue
            pos = ev.get('pos') or [0.5,0.5]
            try:
                x = self._limitar(float(pos[0]),0,1)*ancho
                y = self._limitar(float(pos[1]),0,1)*alto
            except (TypeError,ValueError,IndexError):
                continue
            if tipo in ('puntero','mantener','soltar'):
                self._cursor=(x,y)
                if tipo == 'mantener': self._cursor_habilitado=True
                elif tipo == 'soltar': self._cursor_habilitado=False
            elif tipo == 'zoom':
                delta = float(ev.get('delta',0))
                if not delta:continue
                geom=self._geometria(ancho,alto)
                fuente=self._punto_fuente((x,y),geom)
                nuevo=self._limitar(self._zoom*(1.18 if delta<0 else 1/1.18),1.,4.)
                self._zoom=nuevo
                self._centro_vista=(fuente[0]+(ancho/2.-x)/nuevo,
                                    fuente[1]+(alto/2.-y)/nuevo)
            elif tipo == 'pan':
                dx=float(ev.get('dx',0))*ancho
                dy=float(ev.get('dy',0))*alto
                cx,cy=self._centro_vista or (ancho/2.,alto/2.)
                self._centro_vista=(cx-dx/self._zoom,cy-dy/self._zoom)
        return False

    def _actualizar_web(self, frame, estado, ahora):
        if self.visor_web is None:return
        # Las cajas están en píxeles originales, incluso si el JPEG fue reducido.
        ancho,alto=self._dim_fuente
        convertir=lambda caja: [max(-1.,min(2.,float(v)/float(ancho if i%2==0 else alto)))
                                for i,v in enumerate(caja)]
        def transferir(lista):
            return [{'id':r['id'],'codigo':r['codigo'],
                     'nombre':NOMBRES_ESPECIES.get(r['codigo'],r['codigo'].replace('_',' ').title()),
                     'bbox':convertir(r['caja']),
                     'confianza':round(float(r.get('confianza',0))*100,1),
                     'progreso':round(float(r.get('progreso',0)),3),
                     'restante':round(float(r.get('restante',0)),1),
                     'cooldown':bool(r.get('cooldown',False)),
                     'prioritario':bool(r.get('prioritario',False))} for r in lista]
        notificaciones=[]
        for av in self._avisos_ia[-3:]:
            if ahora-av['inicio']<=4.8:
                bbox=(self._caja_vista(av['bbox'],self._vista_geometria)
                      if self._vista_geometria else av['bbox'])
                notificaciones.append({'id':av['id'],'nombre':av['nombre'],
                    'bbox':convertir(bbox),'avatar':av.get('avatar_src','')})
        estado_json={'modo':self._modo_deteccion,'zoom':round(self._zoom,2),
            'ancho':ancho,'alto':alto,'pendientes':transferir(mejores_visibles(estado.pendientes,(0,0,ancho,alto))),
            'confirmados':transferir(mejores_visibles(estado.confirmados,(0,0,ancho,alto))),
            'foco':convertir(estado.foco),'objetivo':estado.objetivo,
            'notificaciones':notificaciones,'mensaje':self._mensaje,
            'error':self._aviso_error[1] if self._aviso_error and ahora-self._aviso_error[0]<5 else '',
            'fps_captura':(self.motor.obtener_diagnostico()['fps_captura_real'] if self.motor else 0),
            'fps_visor':(round(self.codificador.fps_real,1) if self.codificador else 0)}
        # El estado puede cambiar a 60 Hz sin esperar a la compresión JPEG.
        self.visor_web.actualizar_estado(estado_json)
        if self.codificador is not None:
            self.codificador.enviar(frame, ahora)

    def _cerrar_ventana_cv(self):
        if self._render is not None:
            self._render.cerrar();self._render=None
        self.alertas.limpiar()
        if self.codificador is not None:
            self.codificador.cerrar()
            self.codificador = None
        if self.visor_web is not None:
            self.visor_web.cerrar()
            self.visor_web = None
            self._usar_html = False
        if self._ventana_opencv:
            try:
                cv2.destroyWindow(VENTANA_VIDEO)
            except Exception:
                pass
            self._ventana_opencv = False

    def salir_monitoreo(self, event=None):
        if not self.en_monitoreo:
            return
        self.en_monitoreo = False
        self._cargando=False
        self.carga_barra.stop()
        if self._after_ui is not None:
            try:
                self.after_cancel(self._after_ui)
            except (ValueError, tk.TclError):
                pass
            self._after_ui = None
        if self.motor is not None:
            anterior=self.motor;self._motor_anterior=anterior;self.motor=None
            threading.Thread(target=anterior.detener,args=("salida_esc",),daemon=True).start()
        if self.cola_db is not None:
            cola=self.cola_db;self.cola_db=None
            threading.Thread(target=cola.cerrar,daemon=True).start()
        self._fuente_actual=None
        self.escaneo = None
        if self._f8_visible:self._alternar_rendimiento()
        self._cursor_habilitado = False
        self._vista_geometria = None
        self._cerrar_ventana_cv()
        self._canvas_transform=None;self._photo=None
        self.video_canvas.itemconfigure(self._canvas_image,image="")
        self.mostrar_selector()

    def _actualizar_visor(self):
        self._after_ui = None
        if not self.en_monitoreo or self.motor is None:
            return
        for tipo, mensaje in self.motor.leer_mensajes():
            if tipo == 'fatal':
                self.salir_monitoreo();self.estado_conexion.configure(text=mensaje,text_color='#ffb4ad');return
            if tipo in ('error','conexion','modelo'):
                self._mensaje,self._mensaje_tipo=mensaje,tipo
                if tipo=='error':print('[ObreVision IA]',mensaje)
            elif tipo in ('conectado','modelo_listo','inferencia_ok'):
                self._mensaje=''
        self._recibir_descubrimientos()
        ahora_ui=time.monotonic()
        self.alertas.actualizar(ahora_ui)
        self._telemetria_visor(ahora_ui)
        aviso=("No guardado: "+self._aviso_error[1] if self._aviso_error and ahora_ui-self._aviso_error[0]<5 else '')
        ayuda=aviso or self._ayuda_visor()
        if self.visor_ayuda.cget('text')!=ayuda:self.visor_ayuda.configure(text=ayuda)
        # Sobre el video solo se avisa lo que importa al equipo (respaldo, sin MySQL, error al guardar).
        alerta=aviso or (ayuda if (self.motor and self.motor.estado_fuente!='camara') else
                         'Sin MySQL: se detecta, no se guarda' if (self._modo_deteccion=='mira' and not STATUS.get('connected')) else '')
        if self.video_canvas.itemcget(self._canvas_estado,'text')!=alerta:
            self.video_canvas.itemconfigure(self._canvas_estado,text=alerta)
            self.video_canvas.tag_raise(self._canvas_estado)
        if self._f8_visible:self._actualizar_rendimiento(ahora_ui)
        try:
            if self._render is not None:
                resultado=self._render.recibir()
                if resultado is not None:
                    ident,datos,error=resultado
                    if error:print("[IA] Error render:",error)
                    elif datos is not None and self.motor.obtener_estado_extendido()[5]==ident[0]:self._mostrar_video_integrado(datos)
            if self._usar_html and self.visor_web is not None:
                if not self.visor_web.ventana_activa():
                    self._aviso_error = (time.monotonic(), 'Se cerró el visor integrado. Comprueba WebView2/WebKitGTK.')
                    self.salir_monitoreo()
                    self.estado_conexion.configure(text="El visor integrado se cerró. Revisa el motor gráfico.",text_color="#ffb4ad")
                    return
                if self._procesar_controles_web():
                    return
            if self.motor.error_fatal:
                error=self.motor.error_fatal;self.salir_monitoreo();self.estado_conexion.configure(text=error,text_color="#ffb4ad");return
            numero,frame,detecciones,inferencia,movimiento,epoch=self.motor.obtener_estado_extendido()
            if frame is None:
                self._cursor_habilitado=False
                self._dim_fuente=(0,0)
            if frame is None and self._usar_html and self.visor_web is not None:
                self.visor_web.actualizar_estado({"modo":self._modo_deteccion,"ancho":1280,"alto":720,"mensaje":self._mensaje or "Esperando señal…","sin_video":True,"pendientes":[],"confirmados":[],"notificaciones":[]})
            elif frame is None:
                self._canvas_transform=None
                self.video_canvas.itemconfigure(self._canvas_image,state="hidden")
                self.video_canvas.itemconfigure(self._canvas_msg,state="normal",text=self._mensaje or "Esperando señal…")
            if frame is not None and numero!=self._ultima_secuencia and ahora_ui-self._ultimo_envio_render>=1/self._ui_fps_objetivo-.003:
                alto,ancho=frame.shape[:2]
                ahora=time.monotonic()
                # Fallback de un resultado YOLO muy reciente si el LK no pudo
                # extraer suficientes puntos de un ave pequeña. No se usan
                # coordenadas viejas ni predicciones de otro fotograma.
                posiciones=list(detecciones)
                if inferencia is not None and 0<=ahora-float(inferencia[1])<.18:
                    usados=set()
                    for code,conf,box in sorted(inferencia[2],key=lambda d:d[1],reverse=True):
                        opciones=[(iou_cajas(b,box),i) for i,(c,_,b) in enumerate(detecciones)
                                  if c==code and i not in usados and iou_cajas(b,box)>.18]
                        if opciones:usados.add(max(opciones)[1])
                        else:posiciones.append((code,conf,box))
                self._ultimo_envio_render=ahora_ui
                self._dim_fuente = (ancho, alto)
                geometria = self._geometria(ancho, alto)
                self._vista_geometria = geometria
                puntero_fuente = (self._punto_fuente(self._cursor, geometria)
                                  if self._modo_deteccion == 'cursor' and self._cursor is not None
                                  else None)
                estado=self.escaneo.actualizar(
                    ahora,ancho,alto,posiciones,inferencia=inferencia,
                    centro_movimiento=movimiento,epoch=epoch,
                    cursor=puntero_fuente,
                    cursor_activo=self._cursor_habilitado and not self._arrastrando,
                    zoom=self._zoom,
                )
                if estado.descubrimientos:
                    # Capturas y coordenadas originales, independientes del zoom digital.
                    self._registrar_confirmaciones(frame,estado.descubrimientos)
                if self._render is not None:
                    cw,ch=self.video_canvas.winfo_width(),self.video_canvas.winfo_height()
                    if cw>2 and ch>2:
                        self._render.enviar((epoch,numero),frame,estado,geometria,(cw,ch),self._modo_deteccion,self._cursor_habilitado,self._arrastrando)
                self._ultima_secuencia=numero
        except (cv2.error,tk.TclError) as exc:
            print("[IA] Error de visor:",exc)
            self.salir_monitoreo();self.estado_conexion.configure(text="Error del visor: revisa la consola.",text_color="#ffb4ad");return
        self._after_ui=self.after(INTERVALO_UI_MS,self._actualizar_visor)

    def _ayuda_visor(self):
        m=self.motor
        if m is not None and m.estado_fuente in ('contingencia','sin_senal'):
            d=m.obtener_diagnostico()
            espera=f" · reintento en {d['proximo_intento']:.0f} s" if d['proximo_intento']>0 else " · reintentando"
            base=('Cámara sin señal · video de respaldo' if m.estado_fuente=='contingencia' else 'Cámara sin señal')
            return base+espera+' · no se guardan avistamientos'
        if self._modo_deteccion=='libre':
            texto='Detección libre y múltiple · todas las especies reconocidas · no guarda imágenes'
        else:
            texto='Mueve la cámara hasta que el ave quede dentro del recuadro · 1,2 s para descubrirla'
        if not STATUS.get('connected') and self._modo_deteccion=='mira':
            texto+=' · sin MySQL: no se guarda'
        return texto+' · F8: rendimiento · Esc: volver'

    # ------------------------------------------------------------------ F8: FPS y rendimiento
    def _alternar_rendimiento(self, event=None):
        self._f8_visible=not self._f8_visible
        if not hasattr(self,'_f8_label'):
            self._f8_label=tk.Label(self.visor_integrado,justify='left',anchor='nw',bg='#06141a',fg='#bff5e3',
                                    font=('Consolas',11),padx=12,pady=10,bd=0,highlightthickness=1,highlightbackground='#2f6b62')
        if self._f8_visible:
            self._f8_stop.clear()
            if self._f8_hilo is None or not self._f8_hilo.is_alive():
                self._f8_hilo=threading.Thread(target=self._muestrear_hardware,name='ObreVisionF8',daemon=True)
                self._f8_hilo.start()
            self._f8_label.place(x=16,y=16)
            self._f8_label.lift()
            self._actualizar_rendimiento(time.monotonic(),forzar=True)
        else:
            self._f8_stop.set()
            self._f8_label.place_forget()
        return 'break'

    def _muestrear_hardware(self):
        """CPU, RAM y GPU cada 1 s, solo mientras el panel F8 está visible."""
        if self._f8_hw is None:
            try:self._f8_hw=MonitorHardware()
            except Exception as exc:print('[IA] F8 sin sensores:',exc);self._f8_hw=False
        while not self._f8_stop.is_set():
            if self._f8_hw:
                try:self._f8_muestra=self._f8_hw.tomar_muestra()
                except Exception:pass
            self._f8_stop.wait(1.0)

    def _actualizar_rendimiento(self, ahora, forzar=False):
        if not forzar and ahora-getattr(self,'_f8_ultimo',0.)<.5:return
        self._f8_ultimo=ahora
        def v(x,fmt):
            return fmt.format(x) if x is not None else '—'
        hw=self._f8_muestra or {}
        lineas=['RENDIMIENTO  (F8 para ocultar)','']
        m=self.motor
        if m is not None:
            d=m.obtener_diagnostico()
            fuente={'camara':'cámara en vivo','contingencia':'video de respaldo','sin_senal':'sin señal'}.get(d['fuente'],d['fuente'])
            lineas+=[f"Visor (pantalla)   {self._fps_visor:5.1f} FPS",
                     f"Fuente de video    {d['fps_video']:5.1f} FPS  ({fuente})",
                     f"Captura publicada  {d['fps_captura_real']:5.1f} FPS",
                     f"Cámara recibida    {d['fps_camara']:5.1f} FPS",
                     f"YOLO               {d.get('fps_inferencia_real',0):5.1f} FPS · {d['inferencia_ms']:.0f} ms/cuadro",
                     f"Decodificación     {d['captura_ms']:5.1f} ms"]
            if self._dim_fuente[0]:lineas.append(f"Resolución         {self._dim_fuente[0]}×{self._dim_fuente[1]}")
            if d['fuente']!='camara':
                lineas.append(f"Reintento cámara   en {d['proximo_intento']:.0f} s · intentos {d['intentos_camara']}")
                if d['respaldo']:lineas.append(f"Respaldo           {d['respaldo'][:34]}")
        lineas+=['',
                 f"CPU proceso / sist {v(hw.get('cpu_proceso'),'{:.0f}')} % / {v(hw.get('cpu_sistema'),'{:.0f}')} %",
                 f"RAM proceso        {v(hw.get('ram_proceso'),'{:.0f}')} MB",
                 f"GPU                {v(hw.get('gpu_utilizacion'),'{:.0f}')} % · VRAM {v(hw.get('vram_utilizada'),'{:.0f}')} MB",
                 f"Temperatura GPU    {v(hw.get('temperatura_gpu'),'{:.0f}')} °C · CPU {v(hw.get('temperatura_cpu'),'{:.0f}')} °C",
                 '',
                 f"MySQL              {'conectado' if STATUS.get('connected') else 'sin conexión'}",
                 f"Modo               {'mira con recuadro' if self._modo_deteccion=='mira' else 'libre y múltiple'}",
                 f"Guarda avistamient {'sí' if self._puede_guardar() else 'no'}"]
        if self.escaneo is not None:
            activas=getattr(self.escaneo,'especies',{})
            if activas:
                lineas.append('Enfriamiento       '+', '.join(f"{NOMBRES_ESPECIES.get(k,k)} {max(0,ENFRIAMIENTO_SEGUNDOS-(ahora-t)):.0f}s" for k,t in list(activas.items())[:4]))
        texto='\n'.join(lineas)
        if self._f8_label.cget('text')!=texto:self._f8_label.configure(text=texto)

    def cerrar_aplicacion(self, event=None):
        self._sync_stop.set()
        self._f8_stop.set()
        self.en_monitoreo = False
        if self._after_ui is not None:
            try:
                self.after_cancel(self._after_ui)
            except (ValueError, tk.TclError):
                pass
            self._after_ui = None
        if self.motor is not None:
            self.motor.detener("cierre_aplicacion")
            self.motor = None
        if self.cola_db is not None:
            self.cola_db.cerrar(timeout=10)
            self.cola_db=None
        self._cerrar_ventana_cv()
        if self.monitor is not None:
            self.monitor.cerrar(timeout=4)
        self.destroy()


if __name__ == "__main__":
    rr.prepare()
    app = SistemaDeteccionIA()
    app.mainloop()
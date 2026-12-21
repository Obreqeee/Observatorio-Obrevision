"""La interfaz se ejecuta como ventana Python y no invoca ningún navegador."""
from pathlib import Path
from unittest import TestCase, mock
import io
import sys
import types

from services.visor_html import VisorHTMLLocal
from services import ventana_escritorio

ROOT=Path(__file__).resolve().parents[1]


class DesktopTests(TestCase):
    def test_solo_loopback(self):
        fake=types.SimpleNamespace(create_window=mock.Mock(),start=mock.Mock())
        with mock.patch.dict(sys.modules,{'webview':fake}):
            with self.assertRaises(ValueError):
                ventana_escritorio.iniciar('https://example.com/')
            with self.assertRaises(ValueError):
                ventana_escritorio.iniciar('http://192.168.1.20:8080')
            fake.create_window.assert_not_called()

    def test_arranca_ventana_integrada_sin_navegador(self):
        fake=types.SimpleNamespace(create_window=mock.Mock(),start=mock.Mock())
        with mock.patch.dict(sys.modules,{'webview':fake}):
            ventana_escritorio.iniciar('http://127.0.0.1:51234/')
        self.assertEqual(fake.create_window.call_args.args[1], 'http://127.0.0.1:51234/')
        self.assertTrue(fake.create_window.call_args.kwargs['fullscreen'])
        fake.start.assert_called_once()
        self.assertFalse('webbrowser' in ventana_escritorio.__dict__)

    def test_visor_usa_subproceso_python_no_chromium(self):
        v=VisorHTMLLocal(ROOT/'web')
        class Proceso:
            def poll(self): return None
            def terminate(self): return None
            def wait(self,timeout=None): return 0
        with mock.patch('services.visor_html.importlib.util.find_spec',return_value=object()), \
             mock.patch('services.visor_html.subprocess.Popen',return_value=Proceso()) as popen, \
             mock.patch('services.visor_html.time.sleep'):
            v.iniciar()
            try:
                v.abrir_ventana_escritorio()
                cmd=popen.call_args.args[0]
                self.assertEqual(cmd[1:3],['-m','services.ventana_escritorio'])
                self.assertTrue(v.ventana_activa())
                self.assertNotIn('chromium',str(cmd).lower())
                self.assertNotIn('firefox',str(cmd).lower())
            finally:v.cerrar()

    def test_recursos_html_no_tienen_dependencias_externas(self):
        html=(ROOT/'web'/'visor.html').read_text(encoding='utf8')
        js=(ROOT/'web'/'visor.js').read_text(encoding='utf8')
        self.assertNotIn('https://',html)
        self.assertNotIn('https://',js)
        self.assertIn("fetch('/api/state'",js)

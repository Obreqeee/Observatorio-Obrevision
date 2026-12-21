"""Prueba el arranque y cierre sin necesitar un entorno gráfico de Windows.

No sustituye una prueba real de Microsoft WebView2 en Windows.
"""
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import desktop


class FakeEvent:
    def __init__(self): self.callback = None
    def __iadd__(self, callback):
        self.callback = callback
        return self


class FakeWindow:
    def __init__(self, url):
        self.url = url
        self.events = type('Events', (), {})()
        self.events.closing = FakeEvent()
        self.destroyed = threading.Event()
        self.js = []

    def run_js(self, expression):
        self.js.append(expression)

    def destroy(self):
        if self.events.closing.callback and self.events.closing.callback() is False:
            return
        self.destroyed.set()


class FakeWebview:
    def __init__(self):
        self.window = None
        self.fullscreen = None

    def create_window(self, title, url, *, fullscreen, **kwargs):
        self.fullscreen = fullscreen
        self.window = FakeWindow(url)
        return self.window

    def start(self, **kwargs):
        self.start_kwargs = kwargs
        # An attempted native close without PIN is rejected.
        self.window.destroy()
        assert not self.window.destroyed.wait(.1), 'Se cerró sin clave'
        # Then send the same request as the UI form.
        request = urllib.request.Request(
            self.window.url + 'api/exit',
            data=json.dumps({'pin': '618427'}).encode('utf-8'),
            headers={'Content-Type': 'application/json', 'X-ObreVision-Exit': '1'},
            method='POST',
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            assert response.status == 200
        assert self.window.destroyed.wait(5), 'No se cerró después de PIN correcto'


class DesktopTests(unittest.TestCase):
    def test_native_window_and_verified_exit(self):
        fake = FakeWebview()
        # Ventana simulada; el health check no debe requerir MySQL real en esta prueba.
        class HealthRepo:
            driver='mysql'
            def query(self, sql, args=()):return [{'ok':1}]
        with patch.dict(sys.modules, {'webview': fake}), patch('app.server.Repository',HealthRepo), patch('app.exit_control.load_profile',return_value={'pin':'618427'}):
            result = desktop.start_app()
        self.assertEqual(result, 0)
        self.assertTrue(fake.fullscreen)
        self.assertTrue(fake.window.destroyed.is_set())
        self.assertEqual(fake.start_kwargs.get('gui'), 'edgechromium' if sys.platform == 'win32' else 'gtk')  # [obrevision-linux]
        self.assertFalse(fake.start_kwargs.get('private_mode'))


if __name__ == '__main__': unittest.main()

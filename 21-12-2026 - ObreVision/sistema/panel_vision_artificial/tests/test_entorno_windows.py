"""Pruebas de flujo sin instalar paquetes ni modificar Windows."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import entorno_windows as env


class EntornoTests(unittest.TestCase):
    def test_cuda_actual_y_formato_anterior(self):
        self.assertEqual(env.parse_nvidia_report('CUDA UMD Version: 13.4'), (13,4))
        self.assertEqual(env.parse_nvidia_report('CUDA Version: 12.8'), (12,8))
        self.assertIsNone(env.parse_nvidia_report('CUDA Version: N/A'))

    def test_gpu_seleccionada_en_rtx3050(self):
        with patch.object(env.shutil,'which',return_value='nvidia-smi.exe'), patch.object(env,'capture',return_value='NVIDIA GeForce RTX 3050 CUDA UMD Version: 13.4'):
            self.assertEqual(env.select_backend(Path('.'),{}),'cu128')

    def test_cpu_sin_nvidia(self):
        with patch.object(env,'capture',side_effect=FileNotFoundError()):
            self.assertEqual(env.select_backend(Path('.'),{}),'cpu')
        with patch.object(env,'capture') as capture:
            self.assertEqual(env.select_backend(Path('.'),{},True),'cpu')
            capture.assert_not_called()

    def test_ruta_larga_no_modifica_entorno(self):
        with tempfile.TemporaryDirectory() as d:
            app=Path(d)/('x'*90);app.mkdir()
            with patch.object(env,'ensure') as ensure:
                with self.assertRaisesRegex(RuntimeError,'Ruta fisica demasiado larga'):
                    env.install(app,{})
                ensure.assert_not_called()
                self.assertFalse((app/'.venv').exists())

    def test_no_toca_entorno_ajeno(self):
        with tempfile.TemporaryDirectory() as d:
            app=Path(d); (app/'.venv').mkdir();(app/'.venv'/'datos.txt').write_text('no borrar')
            with self.assertRaises(RuntimeError): env.guard_venv(app)
            self.assertTrue((app/'.venv'/'datos.txt').exists())

    def test_wheelhouse_local_no_red(self):
        with tempfile.TemporaryDirectory() as d:
            app=Path(d);wheel=app/'wheelhouse';wheel.mkdir();(wheel/'prueba.whl').touch()
            for backend in ('cu128','cpu',None):
                self.assertEqual(env.source_options(app,backend),['--no-index','--find-links',wheel])

    def test_cpu_instalado_se_actualiza_a_cuda_y_se_fija(self):
        app=Path('C:/ObreVision/panel_vision_artificial'); e={}
        fail=subprocess.CalledProcessError(1,['python'],stderr='CUDA no disponible')
        info={'torch':'2.9.1+cu128','torchvision':'0.24.1+cu128','cuda':'12.8','device':'RTX 3050'}
        with patch.object(env,'check_install_path'),patch.object(env,'select_backend',return_value='cu128'),patch.object(env,'ensure'),patch.object(env,'unblock'),patch.object(env,'probe',side_effect=[fail,info,info]),patch.object(env,'run') as run:
            env.install(app,e)
            calls=[list(map(str,c.args[1])) for c in run.call_args_list]
            first=next(c for c in calls if 'torch==2.9.1+cu128' in c and '-r' not in c)
            self.assertIn('--extra-index-url',first)
            self.assertIn('https://pypi.org/simple',first)
            self.assertTrue(any('--upgrade' in c and 'pip' in c for c in calls))
            self.assertIn('https://download.pytorch.org/whl/cu128',first)
            self.assertIn('torch==2.9.1+cu128',first)
            self.assertIn('torchvision==0.24.1+cu128',first)
            base=next(c for c in calls if '-r' in c)
            self.assertIn('torch==2.9.1+cu128',base)
            self.assertTrue(any('pip' in c and 'check' in c for c in calls))
            self.assertEqual(run.call_args.args[2]['OBREVISION_DEVICE'],'cuda')
            self.assertEqual(run.call_args.args[2]['OBREVISION_VISION_MODE'],'offline')

    def test_gpu_funcional_no_se_reemplaza(self):
        app=Path('C:/ObreVision/panel_vision_artificial')
        info={'torch':'2.9.1+cu128','torchvision':'0.24.1+cu128','cuda':'12.8','device':'RTX 3050'}
        with patch.object(env,'check_install_path'),patch.object(env,'select_backend',return_value='cu128'),patch.object(env,'ensure'),patch.object(env,'unblock'),patch.object(env,'probe',return_value=info),patch.object(env,'run') as run:
            env.install(app,{})
            installs=[c.args[1] for c in run.call_args_list if 'install' in c.args[1]]
            self.assertEqual(len(installs),1)
            self.assertIn('-r',installs[0])

    def test_no_oculta_fallo_cuda_con_cpu(self):
        app=Path('C:/ObreVision/panel_vision_artificial')
        fail=subprocess.CalledProcessError(1,['python'],stderr='CUDA no disponible')
        with patch.object(env,'check_install_path'),patch.object(env,'select_backend',return_value='cu128'),patch.object(env,'ensure'),patch.object(env,'unblock'),patch.object(env,'probe',side_effect=fail),patch.object(env,'run') as run:
            with self.assertRaisesRegex(RuntimeError,'No se cambiara a CPU'):
                env.install(app,{})
            self.assertEqual(run.call_count,2)
            self.assertIn('torch==2.9.1+cu128',run.call_args.args[1])

    def test_cpu_explicito_verifica_en_cpu(self):
        app=Path('C:/ObreVision/panel_vision_artificial')
        info={'torch':'2.9.1+cpu','torchvision':'0.24.1+cpu','cuda':None,'device':'CPU'}
        with patch.object(env,'check_install_path'),patch.object(env,'select_backend',return_value='cpu'),patch.object(env,'ensure'),patch.object(env,'unblock'),patch.object(env,'probe',return_value=info),patch.object(env,'run') as run:
            env.install(app,{},True)
            self.assertEqual(run.call_args.args[2]['OBREVISION_DEVICE'],'cpu')

    def test_native_files_skip_torch_internal_tree(self):
        with tempfile.TemporaryDirectory() as d:
            app=Path(d); site=app/'.venv'/'Lib'/'site-packages'
            yes=['torch/lib/torch_cuda.dll','torch/_C.pyd','pythonnet/runtime/Python.Runtime.dll',
                 'webview/lib/runtimes/win-x64/native/WebView2Loader.dll','numpy.libs/native.dll']
            no=['torch/ao/pruning/deep/ignore.dll','torch/_inductor/__pycache__/ignore.dll',
                'numpy/_core/include/ignore.dll','torch/lib/README.txt']
            for f in yes+no:
                p=site/f;p.parent.mkdir(parents=True,exist_ok=True);p.touch()
            self.assertEqual(set(env.native_files(app)),{site/f for f in yes})

    def test_only_download_stream_removed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.dll';p.write_bytes(b'untouched')
            with patch.object(env.os,'unlink') as unlink:
                self.assertTrue(env.remove_download_mark(p))
                self.assertTrue(unlink.call_args.args[0].endswith(str(p)+':Zone.Identifier'))
            self.assertEqual(p.read_bytes(),b'untouched')
            with patch.object(env.os,'unlink',side_effect=FileNotFoundError):
                self.assertFalse(env.remove_download_mark(p))

    def test_pytorch_indexes_include_pypi(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(env.source_options(Path(d),'cu128'),
                ['--index-url','https://pypi.org/simple','--extra-index-url',env.INDEX+'cu128'])

if __name__=='__main__': unittest.main()

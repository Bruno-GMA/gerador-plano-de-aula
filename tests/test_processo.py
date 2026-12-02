import tempfile
import threading
import time
import unittest
from pathlib import Path

from plano.processo import AmostradorRss, achar_pid_llama, ler_cmdline, parametros_do_servidor


def processo(raiz: Path, pid: int, comm: str, cmdline: list[str] | None = None, rss_kb: int | None = None):
    d = raiz / str(pid)
    d.mkdir()
    (d / "comm").write_text(comm + "\n")
    (d / "cmdline").write_bytes(b"\0".join(a.encode() for a in (cmdline or [comm])) + b"\0")
    if rss_kb is not None:
        (d / "status").write_text(f"Name:\t{comm}\nVmPeak:\t 9999999 kB\nVmRSS:\t {rss_kb} kB\n")


class AcharPidTest(unittest.TestCase):
    def test_acha_o_unico_llama_server(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            processo(raiz, 10, "bash")
            processo(raiz, 42, "llama-server")
            (raiz / "self").mkdir()  # entradas não numéricas são ignoradas
            self.assertEqual(achar_pid_llama(raiz), 42)

    def test_nenhum_llama_server(self):
        with tempfile.TemporaryDirectory() as d:
            processo(Path(d), 10, "bash")
            self.assertIsNone(achar_pid_llama(Path(d)))

    def test_mais_de_um_llama_server(self):
        with tempfile.TemporaryDirectory() as d:
            processo(Path(d), 42, "llama-server")
            processo(Path(d), 43, "llama-server")
            with self.assertRaises(ValueError) as cm:
                achar_pid_llama(Path(d))
            self.assertIn("--llama-pid", str(cm.exception))


class ParametrosTest(unittest.TestCase):
    def test_cmdline_e_parametros(self):
        with tempfile.TemporaryDirectory() as d:
            cmd = ["llama-server", "-m", "x.gguf", "-t", "2", "--reasoning-budget", "0"]
            processo(Path(d), 42, "llama-server", cmd)
            lida = ler_cmdline(42, Path(d))
            self.assertEqual(lida, cmd)
            self.assertEqual(parametros_do_servidor(lida), {"threads": 2, "thinking": False})

    def test_threads_na_forma_longa(self):
        self.assertEqual(parametros_do_servidor(["llama-server", "--threads", "1"])["threads"], 1)

    def test_parametros_ausentes(self):
        self.assertEqual(parametros_do_servidor(["llama-server"]), {"threads": None, "thinking": None})

    def test_reasoning_budget_diferente_de_zero(self):
        self.assertIs(parametros_do_servidor(["llama-server", "--reasoning-budget", "-1"])["thinking"], True)

    def test_cmdline_ilegivel(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(ler_cmdline(999, Path(d)), [])


class AmostradorTest(unittest.TestCase):
    def test_amostrador_pega_o_pico(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            processo(raiz, 42, "llama-server", rss_kb=1000)
            status = raiz / "42" / "status"
            with AmostradorRss(42, raiz, intervalo=0.01) as a:
                time.sleep(0.05)
                status.write_text("VmRSS:\t 2048 kB\n")
                time.sleep(0.05)
                status.write_text("VmRSS:\t 1500 kB\n")
                time.sleep(0.05)
            self.assertEqual(a.pico_mb, 2.0)

    def test_amostrador_sem_pid(self):
        with tempfile.TemporaryDirectory() as d:
            with AmostradorRss(None, Path(d)) as a:
                pass
            self.assertIsNone(a.pico_mb)

    def test_amostrador_status_ilegivel(self):
        with tempfile.TemporaryDirectory() as d:
            with AmostradorRss(777, Path(d), intervalo=0.01) as a:
                time.sleep(0.02)
            self.assertIsNone(a.pico_mb)

    def test_amostrador_para_a_thread(self):
        with tempfile.TemporaryDirectory() as d:
            processo(Path(d), 42, "llama-server", rss_kb=1024)
            antes = threading.active_count()
            with AmostradorRss(42, Path(d), intervalo=0.01):
                pass
            time.sleep(0.05)
            self.assertEqual(threading.active_count(), antes)


if __name__ == "__main__":
    unittest.main()

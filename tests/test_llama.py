import json
import socket
import unittest

from plano.llama import ErroServidor, chat_stream, metricas, props
from tests.fake_llama_server import ServidorFalso, trechos_de_conteudo

TIMINGS = {"prompt_n": 10, "cache_n": 2, "predicted_n": 5, "predicted_per_second": 11.5}


def porta_fechada() -> str:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    porta = s.getsockname()[1]
    s.close()
    return f"http://127.0.0.1:{porta}"


class ChatStreamTest(unittest.TestCase):
    def test_junta_conteudo_e_guarda_timings(self):
        trechos = [
            json.dumps({"choices": [{"delta": {"content": '{"a":'}}]}),
            json.dumps({"choices": [{"delta": {"content": "1}"}}]}),
            json.dumps({"choices": [], "timings": TIMINGS, "usage": {"prompt_tokens": 12, "completion_tokens": 5}}),
            "[DONE]",
        ]
        with ServidorFalso(trechos) as srv:
            r = chat_stream(srv.url, {"messages": []})
        self.assertEqual(r.content, '{"a":1}')
        self.assertGreater(r.ttft_ms, 0)
        self.assertGreaterEqual(r.total_ms, r.ttft_ms)
        m = metricas(r)
        self.assertEqual((m["prompt_tokens"], m["gen_tokens"], m["tokens_per_s"]), (12, 5, 11.5))

    def test_tokens_pelo_timings_sem_usage(self):
        with ServidorFalso(trechos_de_conteudo("{}", timings=TIMINGS)) as srv:
            m = metricas(chat_stream(srv.url, {"messages": []}))
        self.assertEqual((m["prompt_tokens"], m["gen_tokens"]), (12, 5))

    def test_sem_timings_metricas_nulas(self):
        with ServidorFalso(trechos_de_conteudo('{"x": 1}')) as srv:
            r = chat_stream(srv.url, {"messages": []})
        m = metricas(r)
        self.assertEqual(r.content, '{"x": 1}')
        self.assertIsNone(m["prompt_tokens"])
        self.assertIsNone(m["gen_tokens"])
        self.assertIsNone(m["tokens_per_s"])
        self.assertIsNotNone(m["ttft_ms"])

    def test_trecho_sem_conteudo_nao_conta_para_ttft(self):
        trechos = [json.dumps({"choices": [{"delta": {}}]}), "[DONE]"]
        with ServidorFalso(trechos) as srv:
            r = chat_stream(srv.url, {"messages": []})
        self.assertEqual(r.content, "")
        self.assertIsNone(r.ttft_ms)

    def test_forca_stream_true(self):
        with ServidorFalso(trechos_de_conteudo("{}")) as srv:
            chat_stream(srv.url, {"messages": [], "stream": False})
        self.assertIs(srv.requisicoes[0]["stream"], True)

    def test_http_500_vira_erro_servidor(self):
        with ServidorFalso(status_http=500) as srv:
            with self.assertRaises(ErroServidor):
                chat_stream(srv.url, {"messages": []})

    def test_evento_de_erro_no_stream(self):
        with ServidorFalso([json.dumps({"error": {"message": "contexto cheio"}})]) as srv:
            with self.assertRaises(ErroServidor) as cm:
                chat_stream(srv.url, {"messages": []})
        self.assertIn("contexto cheio", str(cm.exception))

    def test_trecho_com_json_quebrado(self):
        with ServidorFalso(["{quebrado"]) as srv:
            with self.assertRaises(ErroServidor):
                chat_stream(srv.url, {"messages": []})

    def test_stream_interrompido_sem_done(self):
        # o servidor fecha a conexão depois de um trecho, sem [DONE] (ex.: llama-server morto no meio)
        with ServidorFalso([json.dumps({"choices": [{"delta": {"content": '{"a'}}]})]) as srv:
            with self.assertRaises(ErroServidor) as cm:
                chat_stream(srv.url, {"messages": []})
        self.assertIn("interrompido", str(cm.exception))

    def test_finish_reason_sem_done_e_fim_normal(self):
        trechos = [json.dumps({"choices": [{"delta": {"content": "{}"}, "finish_reason": "stop"}]})]
        with ServidorFalso(trechos) as srv:
            self.assertEqual(chat_stream(srv.url, {"messages": []}).content, "{}")

    def test_linha_error_do_sse(self):
        with ServidorFalso([("error", json.dumps({"message": "slot indisponível"}))]) as srv:
            with self.assertRaises(ErroServidor) as cm:
                chat_stream(srv.url, {"messages": []})
        self.assertIn("slot indisponível", str(cm.exception))

    def test_servidor_fora_do_ar(self):
        with self.assertRaises(ErroServidor):
            chat_stream(porta_fechada(), {"messages": []}, timeout=5)


class PropsTest(unittest.TestCase):
    def test_props(self):
        p = {"model_path": "/m/Qwen3.5-2B-Q4_0.gguf", "default_generation_settings": {"n_ctx": 4096}}
        with ServidorFalso(props=p) as srv:
            self.assertEqual(props(srv.url), p)

    def test_props_fora_do_ar(self):
        with self.assertRaises(ErroServidor):
            props(porta_fechada(), timeout=5)


class AoTrechoTest(unittest.TestCase):
    def test_chat_stream_chama_ao_trecho_em_ordem(self):
        recebidos = []
        with ServidorFalso(trechos_de_conteudo('{"a": "olá"}', partes=3)) as srv:
            r = chat_stream(srv.url, {"messages": []}, ao_trecho=recebidos.append)
        self.assertEqual("".join(recebidos), '{"a": "olá"}')
        self.assertEqual(len(recebidos), 3)
        self.assertEqual(r.content, '{"a": "olá"}')


if __name__ == "__main__":
    unittest.main()

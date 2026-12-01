"""
Testes da ponte para a placa ESP32 (nebell_esp.py): traducao dos
estados, montagem do quadro/aperto de mao WebSocket, e um teste de ponta
a ponta com um socket de verdade no localhost.
"""
import json
import socket
import threading
import time
import unittest

import nebell_esp as E


class TestTraducao(unittest.TestCase):
    def test_estados_conhecidos(self):
        self.assertEqual(E.traduzir("idle"), "espera")
        self.assertEqual(E.traduzir("listening"), "ouvindo")
        self.assertEqual(E.traduzir("thinking"), "pensando")
        self.assertEqual(E.traduzir("speaking"), "falando")
        self.assertEqual(E.traduzir("erro"), "alerta")
        self.assertEqual(E.traduzir("alerta"), "alerta")

    def test_ja_em_portugues_passa(self):
        self.assertEqual(E.traduzir("falando"), "falando")

    def test_caixa_e_espacos_nao_importam(self):
        self.assertEqual(E.traduzir("  Speaking "), "falando")

    def test_desconhecido_vira_espera(self):
        self.assertEqual(E.traduzir("qualquer_coisa"), "espera")
        self.assertEqual(E.traduzir(None), "espera")


class TestQuadroEAperto(unittest.TestCase):
    def test_quadro_texto_curto(self):
        q = E._quadro_texto("oi")
        self.assertEqual(q[0], 0x81)       # FIN + texto
        self.assertEqual(q[1], 2)          # tamanho, sem mascara
        self.assertEqual(q[2:], b"oi")

    def test_aperto_de_mao_do_exemplo_da_rfc(self):
        pedido = (
            "GET / HTTP/1.1\r\n"
            "Upgrade: websocket\r\n"
            "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n"
        )
        resp = E._aperto_de_mao(pedido).decode("ascii")
        self.assertIn("101 Switching Protocols", resp)
        self.assertIn("Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=", resp)

    def test_sem_chave_nao_aperta(self):
        self.assertIsNone(E._aperto_de_mao("GET / HTTP/1.1\r\n\r\n"))


class _Leitor:
    """Le quadros de texto do WebSocket, com buffer (os bytes podem vir
    em pedacos ou grudados na resposta do aperto de mao)."""

    def __init__(self, sock, resto=b""):
        self.s = sock
        self.buf = resto
        self.s.settimeout(3)

    def _garantir(self, n):
        while len(self.buf) < n:
            pedaco = self.s.recv(256)
            if not pedaco:
                raise ConnectionError("fechou")
            self.buf += pedaco

    def estado(self):
        return json.loads(self.texto())["estado"]

    def texto(self):
        """O próximo quadro de texto, como string JSON crua."""
        self._garantir(2)
        tam = self.buf[1] & 0x7F
        self._garantir(2 + tam)
        corpo = self.buf[2:2 + tam]
        self.buf = self.buf[2 + tam:]
        return corpo.decode("utf-8")

    def fechar(self):
        try:
            self.s.close()
        except Exception:
            pass


class TestEnviadorPontaAPonta(unittest.TestCase):
    """Sobe o servidor numa porta livre, conecta como a placa faria e
    confere que o estado chega (na conexao e a cada mudanca)."""

    def setUp(self):
        self.env = E.EnviadorESP(porta=0, host="127.0.0.1", batimento=60)
        self.assertTrue(self.env.iniciar())
        self.porta = self.env._servidor_sock.getsockname()[1]

    def tearDown(self):
        self.env.parar()

    def _conectar(self):
        """Conecta, faz o aperto de mao e devolve um leitor de quadros.
        O leitor ja carrega os bytes que vieram grudados na resposta 101
        (senao o primeiro estado se perderia)."""
        s = socket.create_connection(("127.0.0.1", self.porta), timeout=3)
        s.sendall(
            b"GET / HTTP/1.1\r\n"
            b"Upgrade: websocket\r\n"
            b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n"
        )
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += s.recv(256)
        self.assertIn(b"101", buf)
        resto = buf.split(b"\r\n\r\n", 1)[1]
        return _Leitor(s, resto)

    def test_recebe_estado_na_conexao(self):
        self.env.enviar_estado("thinking")    # vira "pensando"
        time.sleep(0.05)
        leitor = self._conectar()
        self.assertEqual(leitor.estado(), "pensando")
        leitor.fechar()

    def test_recebe_mudancas(self):
        leitor = self._conectar()
        leitor.estado()                       # estado inicial (espera)
        self.env.enviar_estado("speaking")
        self.assertEqual(leitor.estado(), "falando")
        self.env.enviar_estado("idle")
        self.assertEqual(leitor.estado(), "espera")
        leitor.fechar()

    def test_enviar_sem_placa_nao_quebra(self):
        # sem ninguem conectado, enviar_estado so guarda, sem erro
        self.env.enviar_estado("listening")
        self.assertEqual(self.env._estado, "ouvindo")

    def test_recebe_sensores_da_placa(self):
        # a placa manda um quadro MASCARADO com as leituras; o servidor
        # desmascara e entrega o dict ao on_mensagem.
        recebidos = []
        self.env.on_mensagem = lambda d: recebidos.append(d)
        leitor = self._conectar()
        leitor.estado()                        # consome o estado inicial
        leitor.s.sendall(_quadro_mascarado(
            json.dumps({"tipo": "quarto", "temp": 28.5, "presenca": 1})))
        for _ in range(100):
            if recebidos:
                break
            time.sleep(0.02)
        self.assertTrue(recebidos, "o sensor não chegou")
        self.assertEqual(recebidos[0]["temp"], 28.5)
        self.assertEqual(recebidos[0]["tipo"], "quarto")
        leitor.fechar()

    def test_enviar_comando_chega_na_placa(self):
        leitor = self._conectar()
        leitor.estado()                        # estado inicial
        self.env.enviar({"acao": "ar", "ligar": True})
        obj = json.loads(leitor.texto())
        self.assertEqual(obj["acao"], "ar")
        self.assertTrue(obj["ligar"])
        leitor.fechar()

    def test_repassa_quarto_para_as_outras_placas(self):
        # O DevKit manda 'quarto'; a CYD (outra placa) recebe o repasse.
        a = self._conectar(); a.estado()
        b = self._conectar(); b.estado()
        a.s.sendall(_quadro_mascarado(
            json.dumps({"tipo": "quarto", "temperatura": 24, "luz": 100})))
        obj = json.loads(b.texto())
        self.assertEqual(obj["tipo"], "quarto")
        self.assertEqual(obj["temperatura"], 24)
        a.fechar(); b.fechar()

    def test_nao_repassa_luz_nem_ola(self):
        # Só 'quarto' é repassado; 'luz'/'ola' param no PC (senão tirariam
        # a CYD do monitoramento). Mandamos luz e depois quarto: a outra
        # placa só pode receber o quarto.
        a = self._conectar(); a.estado()
        b = self._conectar(); b.estado()
        a.s.sendall(_quadro_mascarado(json.dumps({"tipo": "luz", "valor": 1})))
        a.s.sendall(_quadro_mascarado(json.dumps({"tipo": "quarto", "temperatura": 25})))
        obj = json.loads(b.texto())
        self.assertEqual(obj["tipo"], "quarto")       # o luz não passou
        a.fechar(); b.fechar()

    def test_json_quebrado_da_placa_e_ignorado(self):
        recebidos = []
        self.env.on_mensagem = lambda d: recebidos.append(d)
        leitor = self._conectar()
        leitor.estado()
        leitor.s.sendall(_quadro_mascarado("isto nao e json"))
        leitor.s.sendall(_quadro_mascarado(json.dumps({"temp": 20})))
        for _ in range(100):
            if recebidos:
                break
            time.sleep(0.02)
        self.assertTrue(recebidos)
        self.assertEqual(recebidos[0]["temp"], 20)   # só o válido passou
        leitor.fechar()


def _quadro_mascarado(texto):
    """Um quadro de texto cliente->servidor, MASCARADO como manda a RFC
    6455 (só para payloads curtos, que é o caso dos sensores)."""
    import os
    dados = texto.encode("utf-8")
    mask = os.urandom(4)
    corpo = bytes(b ^ mask[i & 3] for i, b in enumerate(dados))
    return bytes([0x81, 0x80 | len(dados)]) + mask + corpo


if __name__ == "__main__":
    unittest.main(verbosity=2)

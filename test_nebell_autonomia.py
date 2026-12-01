"""
Testes do cérebro autônomo (nebell_autonomia): histerese, tempo mínimo
ligado, cooldown, memória de presença e o interruptor-mestre. Relógio
injetado para controlar o tempo sem esperar.
"""

import unittest

import nebell_autonomia as A


def motor(**cfg):
    """Uma Autonomia com relógio controlável. Devolve (aut, rel) -- mexa
    em rel[0] para avançar o tempo."""
    rel = [1000.0]
    aut = A.Autonomia(cfg=cfg, agora=lambda: rel[0])
    return aut, rel


class TestNormalizar(unittest.TestCase):
    def test_aliases_e_ignora_o_resto(self):
        d = A.normalizar({"tipo": "quarto", "temperatura": 28.5,
                          "umidade": 60, "ldr": 300, "pir": 1})
        self.assertEqual(d["temp"], 28.5)
        self.assertEqual(d["umid"], 60.0)
        self.assertEqual(d["luz"], 300.0)
        self.assertTrue(d["presenca"])
        self.assertNotIn("tipo", d)

    def test_presenca_textual_e_numerica(self):
        self.assertTrue(A.normalizar({"presenca": "detectado"})["presenca"])
        self.assertTrue(A.normalizar({"pir": 1})["presenca"])
        self.assertFalse(A.normalizar({"presenca": "0"})["presenca"])
        self.assertFalse(A.normalizar({"movimento": False})["presenca"])

    def test_lixo_nao_quebra(self):
        self.assertEqual(A.normalizar("nao e dict"), {})
        self.assertEqual(A.normalizar({"temp": "quente"}), {})  # não numérico


class TestAr(unittest.TestCase):
    def test_liga_so_ao_passar_do_limite_mais_margem(self):
        aut, _ = motor(luz_regra=False, ar_cooldown=0, ar_min_ligado=0,
                       temp_limite=26, temp_margem=1)
        self.assertEqual(aut.avaliar({"temp": 26.5}), [])      # não cruzou 27
        acoes = aut.avaliar({"temp": 27.0})
        self.assertEqual(len(acoes), 1)
        self.assertEqual(acoes[0]["alvo"], "ar")
        self.assertTrue(acoes[0]["ligar"])
        self.assertTrue(aut.ar)

    def test_histerese_nao_desliga_no_fio(self):
        aut, _ = motor(luz_regra=False, ar_cooldown=0, ar_min_ligado=0,
                       temp_limite=26, temp_margem=1)
        aut.avaliar({"temp": 27.5})                            # liga
        self.assertEqual(aut.avaliar({"temp": 25.5}), [])      # entre margens
        self.assertTrue(aut.ar)
        acoes = aut.avaliar({"temp": 25.0})                    # <= 25: desliga
        self.assertEqual(len(acoes), 1)
        self.assertFalse(acoes[0]["ligar"])
        self.assertFalse(aut.ar)

    def test_tempo_minimo_ligado(self):
        aut, rel = motor(luz_regra=False, ar_cooldown=0, ar_min_ligado=300,
                         temp_limite=26, temp_margem=1)
        aut.avaliar({"temp": 28})                              # liga em t=1000
        self.assertTrue(aut.ar)
        rel[0] = 1100
        self.assertEqual(aut.avaliar({"temp": 20}), [])        # 100s < 300: segura
        self.assertTrue(aut.ar)
        rel[0] = 1301
        acoes = aut.avaliar({"temp": 20})
        self.assertFalse(aut.ar)
        self.assertTrue(any(not a["ligar"] for a in acoes))

    def test_cooldown_antes_de_religar(self):
        aut, rel = motor(luz_regra=False, ar_cooldown=180, ar_min_ligado=0,
                         temp_limite=26, temp_margem=1)
        aut.avaliar({"temp": 28})                              # liga t=1000
        aut.avaliar({"temp": 20})                              # desliga t=1000
        self.assertFalse(aut.ar)
        self.assertEqual(aut.avaliar({"temp": 28}), [])        # cooldown 180
        rel[0] = 1181
        self.assertTrue(any(a["ligar"] for a in aut.avaliar({"temp": 28})))

    def test_modo_aquecedor_inverte(self):
        aut, _ = motor(luz_regra=False, ar_cooldown=0, ar_min_ligado=0,
                       ar_acao="abaixo", temp_limite=18, temp_margem=1)
        self.assertEqual(aut.avaliar({"temp": 18.5}), [])      # não caiu abaixo de 17
        self.assertTrue(any(a["ligar"] for a in aut.avaliar({"temp": 17})))


class TestLuz(unittest.TestCase):
    def test_acende_com_presenca(self):
        aut, _ = motor(ar_regra=False, luz_so_no_escuro=False, luz_timeout=120)
        acoes = aut.avaliar({"presenca": True})
        self.assertTrue(any(a["alvo"] == "luz" and a["ligar"] for a in acoes))
        self.assertTrue(aut.luz)

    def test_apaga_apos_timeout_sem_presenca(self):
        aut, rel = motor(ar_regra=False, luz_so_no_escuro=False, luz_timeout=120)
        aut.avaliar({"presenca": True})                        # acende t=1000
        rel[0] = 1100
        self.assertEqual(aut.avaliar({"presenca": False}), []) # 100s < 120: segura
        self.assertTrue(aut.luz)
        rel[0] = 1130
        acoes = aut.avaliar({"presenca": False})
        self.assertFalse(aut.luz)
        self.assertTrue(any(not a["ligar"] for a in acoes))

    def test_de_dia_nao_acende(self):
        aut, _ = motor(ar_regra=False, luz_so_no_escuro=True, luz_limite=400,
                       luz_timeout=120)
        self.assertEqual(aut.avaliar({"presenca": True, "luz": 800}), [])
        self.assertFalse(aut.luz)
        aut.avaliar({"presenca": True, "luz": 100})            # escuro: acende
        self.assertTrue(aut.luz)


class TestReverter(unittest.TestCase):
    def test_desfaz_a_ultima_acao(self):
        aut, _ = motor(luz_regra=False, ar_cooldown=0, ar_min_ligado=0,
                       temp_limite=26, temp_margem=1, reverter_silencio=1800)
        aut.avaliar({"temp": 28})                 # liga o ar
        self.assertTrue(aut.ar)
        rev = aut.reverter()
        self.assertIsNotNone(rev)
        self.assertEqual(rev["alvo"], "ar")
        self.assertFalse(rev["ligar"])
        self.assertFalse(aut.ar)

    def test_apos_reverter_fica_em_silencio(self):
        aut, rel = motor(luz_regra=False, ar_cooldown=0, ar_min_ligado=0,
                         temp_limite=26, temp_margem=1, reverter_silencio=600)
        aut.avaliar({"temp": 28})
        aut.reverter()
        self.assertEqual(aut.avaliar({"temp": 30}), [])   # calor, mas respeita
        self.assertFalse(aut.ar)
        rel[0] += 601
        self.assertTrue(any(a["ligar"] for a in aut.avaliar({"temp": 30})))

    def test_nada_a_desfazer(self):
        aut, _ = motor()
        self.assertIsNone(aut.reverter())

    def test_reverter_zera_o_desfazer(self):
        aut, _ = motor(luz_regra=False, ar_cooldown=0, ar_min_ligado=0)
        aut.avaliar({"temp": 30})
        self.assertTrue(aut.estado_atual()["tem_desfazer"])
        aut.reverter()
        self.assertFalse(aut.estado_atual()["tem_desfazer"])
        self.assertIsNone(aut.reverter())


class TestMestre(unittest.TestCase):
    def test_desligada_nao_age(self):
        aut, _ = motor(ligada=False, luz_so_no_escuro=False)
        self.assertEqual(aut.avaliar({"temp": 40, "presenca": True}), [])
        self.assertFalse(aut.ar)
        self.assertFalse(aut.luz)

    def test_liga_desliga_a_autonomia(self):
        aut, _ = motor(ligada=False)
        self.assertFalse(aut.ligada)
        aut.ligar_autonomia(True)
        self.assertTrue(aut.ligada)

    def test_guarda_as_ultimas_leituras(self):
        aut, _ = motor(luz_regra=False, ar_regra=False)
        aut.avaliar({"temp": 24, "umid": 55})
        self.assertEqual(aut.ultimas_leituras.get("temp"), 24.0)
        self.assertEqual(aut.ultimas_leituras.get("umid"), 55.0)


class TestComandar(unittest.TestCase):
    """Comando manual do usuário (voz): liga/desliga e a autonomia respeita."""

    def test_liga_e_desliga(self):
        aut, _ = motor()
        acao = aut.comandar("ar", True)
        self.assertTrue(aut.ar)
        self.assertEqual(acao["alvo"], "ar")
        self.assertTrue(acao["ligar"])
        aut.comandar("ar", False)
        self.assertFalse(aut.ar)

    def test_alvo_invalido_devolve_none(self):
        aut, _ = motor()
        self.assertIsNone(aut.comandar("tv", True))

    def test_respeita_o_comando_por_um_tempo(self):
        # usuário liga o ar a 24°C (abaixo do limite 26); a autonomia
        # quereria desligar, mas o silêncio do comando a segura.
        aut, rel = motor(temp_limite=26.0, temp_margem=1.0, reverter_silencio=1800.0)
        aut.comandar("ar", True)
        self.assertTrue(aut.ar)
        self.assertEqual(aut.avaliar({"temp": 24}), [])   # calada pelo silêncio
        self.assertTrue(aut.ar)
        rel[0] += 1801                                     # passado o silêncio
        aut.avaliar({"temp": 24})
        self.assertFalse(aut.ar)                           # agora pode desligar

    def test_deixa_algo_para_desfazer(self):
        aut, _ = motor()
        aut.comandar("luz", True)
        self.assertTrue(aut.estado_atual()["tem_desfazer"])


if __name__ == "__main__":
    unittest.main()

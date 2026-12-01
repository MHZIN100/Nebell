"""
Autonomia da NEBELL: o cérebro que transforma leituras de sensor em
decisões ("liga o ar", "acende a luz"). É propositalmente BURRO de rede e
de hardware -- só recebe números e devolve ações; quem lê o ESP e quem
avisa/aciona é o nebell.py.

Desenho pensado para a vida real, não para o laboratório:

- HISTERESE: não liga e desliga no fio do limiar. Liga quando passa do
  limite + margem; só desliga quando volta do limite - margem.
- TEMPO MÍNIMO LIGADO (ar): um compressor não gosta de ligar/desligar a
  cada minuto. Depois de ligar, o ar fica no mínimo um tempo.
- COOLDOWN: um respiro entre mudanças, para ruído de sensor não virar
  uma dança de liga-desliga.
- PRESENÇA COM MEMÓRIA: a luz não apaga no instante em que o PIR para de
  ver; espera um tempo sem presença.
- LUZ SÓ NO ESCURO (opcional): de dia, presença não precisa acender nada.

Tudo é configurável pelo nebell_config.json. O relógio é injetável para os
testes (agora=...).
"""

import time


# Padrões pensados para um quarto em clima quente (liga o ar quando
# esquenta). Troque pelo nebell_config.json sem mexer no código.
PADROES = {
    "ligada": True,            # interruptor-mestre da autonomia
    # --- ar pela temperatura ---
    "ar_regra": True,
    "ar_acao": "acima",        # "acima": liga quando passa do limite (ar frio)
    #                            "abaixo": liga quando cai abaixo (aquecedor)
    "temp_limite": 26.0,       # °C
    "temp_margem": 1.0,        # histerese (°C) para cada lado
    "ar_cooldown": 180.0,      # s mínimos entre mudanças do ar
    "ar_min_ligado": 1800.0,   # s que o ar fica ligado antes de poder desligar (30 min)
    # --- luz pela presença ---
    "luz_regra": True,
    "luz_timeout": 120.0,      # s sem presença até apagar
    "luz_so_no_escuro": True,  # só acende se estiver escuro
    "luz_limite": 400,         # leitura do LDR acima da qual se considera claro
    # --- reverter ---
    "reverter_silencio": 1800.0,  # após você desfazer, ela não mexe nesse alvo por este tempo (30 min)
}

# Como os vários nomes que a placa pode mandar viram as nossas chaves.
_ALIAS = {
    "temp": "temp", "temperatura": "temp", "temperature": "temp", "t": "temp",
    "umid": "umid", "umidade": "umid", "humidity": "umid", "h": "umid",
    "luz": "luz", "lux": "luz", "ldr": "luz", "luminosidade": "luz",
    "presenca": "presenca", "presente": "presenca", "pir": "presenca",
    "movimento": "presenca", "presence": "presenca",
}


def _num(v):
    """Converte para float; None quando não dá (sensor ausente)."""
    try:
        if v is None or isinstance(v, bool):
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def normalizar(bruto):
    """Pega o dict cru da placa e devolve só as leituras que entendemos,
    com nomes padronizados. Ignora o resto (ex.: "tipo":"quarto")."""
    saida = {}
    if not isinstance(bruto, dict):
        return saida
    for chave, valor in bruto.items():
        alvo = _ALIAS.get(str(chave).strip().lower())
        if not alvo:
            continue
        if alvo == "presenca":
            saida["presenca"] = _verdade(valor)
        else:
            n = _num(valor)
            if n is not None:
                saida[alvo] = n
    return saida


def _verdade(v):
    """Presença pode vir como 1/0, true/false, "sim", "detectado"..."""
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    s = str(v).strip().lower()
    return s in ("1", "true", "sim", "detectado", "presente", "on", "yes")


class Autonomia:
    """O cérebro. Guarda o estado do que comandou (ar/luz) e, a cada
    leitura, devolve as AÇÕES que mudaram -- lista vazia quando nada muda.
    Cada ação: {"alvo","ligar","motivo","texto"}."""

    def __init__(self, cfg=None, agora=None):
        self.cfg = dict(PADROES)
        if cfg:
            self.cfg.update({k: v for k, v in cfg.items() if k in PADROES})
        self.agora = agora or time.monotonic

        self.ar = False
        self.luz = False
        self._ar_desde = -1e9       # quando o ar mudou pela última vez
        self._ultima_presenca = -1e9
        self.ultimas_leituras = {}
        self.ultima_acao = None     # a última ação dela (para o "desfazer")
        self._silencio = {}         # alvo -> t até quando a regra fica muda

    # ---- interruptor-mestre ----
    def ligar_autonomia(self, ligada=True):
        self.cfg["ligada"] = bool(ligada)

    @property
    def ligada(self):
        return bool(self.cfg["ligada"])

    # ---- o coração ----
    def avaliar(self, bruto):
        """Recebe o dict cru da placa, devolve a lista de ações a tomar."""
        leituras = normalizar(bruto)
        self.ultimas_leituras = {**self.ultimas_leituras, **leituras}

        if not self.cfg["ligada"]:
            return []

        t = self.agora()
        self._limpar_silencio(t)
        acoes = []

        # registra presença antes de decidir a luz (memória de presença)
        if "presenca" in leituras and leituras["presenca"]:
            self._ultima_presenca = t

        # --- AR por temperatura ---
        temp = leituras.get("temp")
        if (self.cfg["ar_regra"] and temp is not None
                and not self._silenciado("ar", t)):
            quer = self._quer_ar(temp)
            if quer is not None and quer != self.ar and self._pode_mudar_ar(quer, t):
                self.ar = quer
                self._ar_desde = t
                acoes.append(self._acao("ar", quer, temp))

        # --- LUZ por presença ---
        if self.cfg["luz_regra"] and not self._silenciado("luz", t):
            quer_luz = self._quer_luz(leituras, t)
            if quer_luz != self.luz:
                self.luz = quer_luz
                acoes.append(self._acao("luz", quer_luz, temp))

        if acoes:
            self.ultima_acao = acoes[-1]
        return acoes

    # ---- desfazer / hibernar / espelho de estado ----
    def reverter(self, alvo=None):
        """Desfaz a última ação dela (ou a do alvo pedido) e RESPEITA você
        por um tempo: não volta a mexer nesse alvo até o silêncio passar.
        Devolve a ação de reversão, ou None se não houver o que desfazer."""
        if alvo is None:
            if not self.ultima_acao:
                return None
            alvo = self.ultima_acao["alvo"]
        if alvo not in ("ar", "luz"):
            return None

        atual = self.ar if alvo == "ar" else self.luz
        novo = not atual
        if alvo == "ar":
            self.ar = novo
            self._ar_desde = self.agora()
        else:
            self.luz = novo

        self._silencio[alvo] = self.agora() + self.cfg["reverter_silencio"]
        self.ultima_acao = None     # desfez; nada mais a desfazer
        return {
            "alvo": alvo, "ligar": novo, "motivo": "revertido",
            "texto": self._texto_revert(alvo, novo),
        }

    def comandar(self, alvo, ligar):
        """Comando MANUAL do usuário (voz): liga/desliga o alvo e RESPEITA a
        escolha por um tempo (silêncio), para a autonomia não desfazer logo
        em seguida. Devolve a ação, ou None se o alvo for inválido."""
        if alvo not in ("ar", "luz"):
            return None
        ligar = bool(ligar)
        if alvo == "ar":
            self.ar = ligar
            self._ar_desde = self.agora()
        else:
            self.luz = ligar
        # respeita o comando: não mexe nesse alvo pelo tempo de silêncio
        self._silencio[alvo] = self.agora() + self.cfg["reverter_silencio"]
        acao = {"alvo": alvo, "ligar": ligar, "motivo": "comando",
                "texto": self._texto_comando(alvo, ligar)}
        self.ultima_acao = acao     # permite desfazer depois
        return acao

    def _texto_comando(self, alvo, ligado):
        nome = "o ar" if alvo == "ar" else "a luz"
        return f"{'Liguei' if ligado else 'Desliguei'} {nome}, senhor."

    def estado_atual(self):
        """Espelho para a janela: o que está ligado e se há o que desfazer."""
        return {
            "ligada": self.ligada,
            "ar": self.ar,
            "luz": self.luz,
            "tem_desfazer": self.ultima_acao is not None,
            "leituras": dict(self.ultimas_leituras),
        }

    def _silenciado(self, alvo, t):
        ate = self._silencio.get(alvo)
        return ate is not None and t < ate

    def _limpar_silencio(self, t):
        for k in [k for k, ate in self._silencio.items() if t >= ate]:
            del self._silencio[k]

    # ---- regras ----
    def _quer_ar(self, temp):
        """True (ligar) / False (desligar) / None (manter). Histerese."""
        lim = self.cfg["temp_limite"]
        m = self.cfg["temp_margem"]
        acima = self.cfg["ar_acao"] == "acima"
        if not self.ar:
            if acima:
                return True if temp >= lim + m else None
            return True if temp <= lim - m else None
        else:
            if acima:
                return False if temp <= lim - m else None
            return False if temp >= lim + m else None

    def _pode_mudar_ar(self, quer, t):
        if quer:
            return (t - self._ar_desde) >= self.cfg["ar_cooldown"]
        # desligar respeita o tempo mínimo ligado
        return (t - self._ar_desde) >= self.cfg["ar_min_ligado"]

    def _quer_luz(self, leituras, t):
        presente = (t - self._ultima_presenca) <= self.cfg["luz_timeout"]
        if not presente:
            return False
        if self.cfg["luz_so_no_escuro"]:
            luz = leituras.get("luz")
            # claridade suficiente: não força acender (mas não apaga o que
            # já estava aceso só por causa da luz do dia)
            if luz is not None and luz > self.cfg["luz_limite"] and not self.luz:
                return False
        return True

    # ---- mensagem para o usuário (sempre com o MOTIVO) ----
    def _acao(self, alvo, ligar, temp):
        if alvo == "ar":
            if ligar:
                lim = self.cfg["temp_limite"]
                mins = int(self.cfg["ar_min_ligado"] // 60)
                onde = f"Está {temp:.0f}°C" if temp is not None else "Esquentou"
                texto = (f"{onde} — passou dos {lim:.0f}°C que você pediu. "
                         f"Liguei o ar e mantenho por pelo menos {mins} min.")
            else:
                texto = "A sala esfriou de novo, abaixo do limite. Desliguei o ar."
            motivo = "temperatura"
        else:
            if ligar:
                texto = "Detectei presença na sala. Acendi a luz."
            else:
                texto = "Ninguém na sala faz um tempo. Apaguei a luz."
            motivo = "presenca"
        return {"alvo": alvo, "ligar": bool(ligar), "motivo": motivo,
                "texto": texto}

    def _texto_revert(self, alvo, ligado):
        nome = "o ar" if alvo == "ar" else "a luz"
        est = "ligado" if ligado else "desligado"
        mins = int(self.cfg["reverter_silencio"] // 60)
        return (f"Desfeito, senhor. Deixei {nome} {est} e não mexo nisso "
                f"pelos próximos {mins} min.")

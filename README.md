# NEBELL

Assistente de voz local para Windows, em português. Roda **inteiramente
na sua máquina**: nada do que você fala ou pede sai do computador.

Ela ouve, responde falando, enxerga a tela, mexe em arquivos e
programas, lê documentos, lembra das conversas e tem uma janela própria
com uma nuvem de partículas que muda de forma conforme o que ela está
fazendo. E agora também **controla uma casa inteligente**: lê sensores
de um ESP32, decide sozinha (ligar o ar quando esquenta) e obedece a
comandos de voz ("acende a luz", "liga o ar").

---

## Instalação

Baixe este repositório e **dê dois cliques em `Instalar.bat`**.

É só isso. Ele cuida de tudo sozinho:

- instala o **Python**, se não houver nenhum na máquina;
- cria o ambiente do projeto e instala os pacotes;
- baixa e instala o **Ollama** (que normalmente é um download manual à
  parte);
- baixa o modelo **qwen3.5:4b** (a mente geral). O especialista de
  programação (**qwen2.5-coder:3b**) entra na primeira vez que você usa
  o modo Programação;
- instala a **voz**: por padrão a **voz online da Microsoft** (quase
  humana, pt-BR) quando há internet, caindo sozinha no **Kokoro**
  (offline, leve) quando não há; o **Piper** é a última reserva. O
  **XTTS** (offline, muito natural, mas pesado) fica pronto porém
  desligado — só vale em máquina com bastante RAM (`USAR_XTTS`);
- instala o **Tesseract**, para ela ler a tela (opcional).

Da primeira vez leva um tempo e baixa uns 6,5 GB (o XTTS sozinho é
~1.8 GB, mais o PyTorch). Pode rodar de novo
quando quiser: ele pula o que já está pronto.

No fim ele mostra um resumo do que ficou pronto e do que faltou — e
cada linha que faltou diz como resolver.

Depois: **dois cliques em `Iniciar_NEBELL.bat`**.

### Se preferir pular o OCR

```
Instalar.bat --sem-tesseract
```

### Para só conferir o que está instalado

```
.venv\Scripts\python.exe instalar.py --so-conferir
```

### Se o Tesseract não baixar (erro 403)

O Tesseract é **opcional** — ele só serve para a NEBELL ler texto da sua
tela. Todo o resto funciona sem ele.

O servidor oficial do Tesseract às vezes recusa o download automático
(responde "403 Forbidden"). Quando isso acontece, o instalador tenta
instalar pelo **winget** (o gerenciador que vem no Windows 10/11). Se
mesmo assim não entrar, instale você mesmo, no PowerShell:

```
winget install UB-Mannheim.TesseractOCR
```

ou baixe o instalador na mão em
<https://github.com/UB-Mannheim/tesseract/wiki> e, na tela de idiomas,
marque **Portuguese**. O resto da NEBELL continua funcionando enquanto
isso.

---

## O que ela faz

| | |
|---|---|
| **Fala e ouve** | voz online da Microsoft (pt-BR) quando há internet, Kokoro offline quando não há, Piper de reserva (XTTS opcional); faster-whisper para a escuta |
| **Pensa** | Ollama local; mente geral (qwen3.5:4b) e especialista de código (qwen2.5-coder:3b) |
| **Enxerga** | lê a sua tela, lê e edita imagens (OCR com Tesseract) |
| **Mexe no PC** | abre programas, controla janelas, digita, busca e edita arquivos |
| **Documentos** | lê e cria Word, Excel, PowerPoint e PDF |
| **Internet** | pesquisa, lê páginas, clima, cotação |
| **Casa inteligente** | lê sensores de um ESP32, decide sozinha e obedece a comandos de voz (ar, luz) |
| **Lembra** | memória em SQLite, com backup automático; arquivar e apagar conversas |
| **Agenda** | lembretes e avisos |
| **Vigia a máquina** | temperatura, memória, disco — avisa quando algo aperta |
| **Janela** | HUD com um núcleo de partículas que muda de forma conforme o trabalho |

---

## Casa inteligente (ESP32)

A NEBELL conversa com placas **ESP32** por **WebSocket** (porta 8765, na
sua rede local). São duas placas:

- **DevKit (sem tela)** — a placa de **sensores**: temperatura e umidade
  (DHT22), luz (LDR) e um sensor de obstáculo (KY-032). Ela só lê e
  manda para o PC uma linha JSON por envio.
- **CYD (com tela)** — o **painel**: mostra relógio, clima da rua, os
  sensores do quarto e o que a NEBELL está decidindo. Quando ela liga ou
  desliga algo, a tela dá um aviso em tela cheia (floco de neve para o
  ar, lâmpada para a luz).

O código das placas está em `esp/` (com as credenciais como
*placeholders* — preencha as suas na sua cópia e **não** suba senha).

### Autonomia

Com os sensores chegando, a NEBELL **decide sozinha** e avisa o motivo:
passou do limite de temperatura (26 °C por padrão) → liga o ar e mantém
por pelo menos 30 min; e assim por diante. Tudo com histerese, tempo
mínimo ligado e carência, para não ficar ligando e desligando. Há um
botão de **hibernar** (ela observa mas não age) e a opção de **desfazer**
qualquer ação. Esse painel aparece no modo **Automação** da janela.

### Controle por voz

No modo **Automação**, você manda e ela faz, direto:

- *"NEBELL, liga o ar"* → "Liguei o ar, senhor." (e a tela mostra **AR
  ON**)
- *"NEBELL, apaga as luzes"* → "Luzes apagadas."
- *"Como está o quarto?"* → ela responde a temperatura e a umidade
  **reais** dos sensores, não o clima da rua.

> **Saída física:** hoje a NEBELL **decide, avisa e mostra** na tela. Para
> ela acionar um aparelho de verdade (ligar o ar), falta só o hardware de
> saída — um **relé** ou um **emissor infravermelho**. O código já manda o
> comando para a placa; é ligar a peça e habilitar.

---

## A janela

A janela (HUD) tem uma barra lateral com o **histórico** de conversas
(com uma aba de **arquivadas**), um seletor de **Cérebro** (Conversa,
Programação, Automação), um controle de **esforço** e um painel de
**configurações**. No modo Automação aparecem os botões de **hibernar** e
**desfazer**.

No canto fica o **núcleo**: uma nuvem de partículas com física que
"respira" e **muda de forma conforme o estado** — ouvindo, pensando,
falando, alerta. Bater o olho e saber o que ela está fazendo, sem ler
nada. A cor sai da profundidade e da energia de cada partícula, e tudo é
desenhado em canvas 2D, sem WebGL e sem biblioteca nenhuma.

---

## Os atalhos

| Arquivo | Para quê |
|---|---|
| `Instalar.bat` | instalação completa, do zero |
| `Iniciar_NEBELL.bat` | abrir |
| `Testar_NEBELL.bat` | rodar as suítes de teste |
| `Empacotar.bat` | gerar um zip para levar para outro PC |
| `Limpar.bat` | tirar da pasta o que não serve mais |
| `Baixar_Voz.bat` | baixar ou trocar a voz |
| `Liberar_Maquina.bat` | soltar a placa de vídeo sem abrir a NEBELL |
| `Restaurar_Memoria.bat` | voltar a memória a partir do backup |
| `Instalar_Pacotes.bat` | refazer só o ambiente Python |
| `Desinstalar.bat` | **apagar tudo**: NEBELL, Ollama, modelos e Tesseract |

### Desinstalar

`Desinstalar.bat` remove **de vez** a NEBELL (esta pasta inteira), o
**Ollama** e **todos os modelos de IA**, o **Tesseract**, a regra de
firewall e os atalhos. Pede administrador e exige que você digite
`APAGAR` para confirmar — não dá para desfazer.

No menu há **duas opções**:

- **Apagar tudo, inclusive a memória** — leva junto o `memoria.db` (suas
  conversas).
- **Apagar tudo, menos a memória** — salva o `memoria.db` (e os arquivos
  `-wal`/`-shm`) em `NEBELL-memoria-backup`, **ao lado da pasta da
  NEBELL** (na pasta-mãe), antes de apagar. Se você **reinstalar no mesmo
  lugar**, o `Instalar.bat` encontra esse backup e **restaura a memória
  sozinho** — você não precisa mover nada.

---

## O que precisa da máquina

- **Windows 10 ou 11**
- **8 GB de RAM**
- Placa de vídeo com **6 GB** roda confortável. Sem placa também
  funciona, mais devagar.
- Uns **10 GB de disco** com tudo instalado (a voz XTTS e o PyTorch
  pesam). Em máquina mais fraca, a NEBELL cai sozinha para o Kokoro (voz
  neural leve) ou o Piper — continua falando.
- Internet **só na instalação**. Depois roda offline (a casa inteligente
  usa só a sua rede local, sem internet).

A NEBELL solta a placa de vídeo e fecha o Ollama quando você a encerra,
para não pesar em jogo.

---

## O que não vem no repositório

| | Por quê |
|---|---|
| `.venv` | guarda o caminho do Python que o criou; não roda em outra máquina. O `Instalar.bat` cria um novo. |
| `voices/` | os modelos de voz (XTTS ~1.8 GB, Kokoro ~350 MB) e a voz do Piper. O instalador baixa. |
| `whisper_models/` | meio giga. Baixa sozinho na primeira fala. |
| `memoria.db` | **são as suas conversas.** Fica só na sua máquina. |
| `microfone.json` | é o número do microfone *daquela* máquina. |
| `nebell_config.json` | as suas preferências locais (voz, ESP ligado, etc.). |

As credenciais de Wi-Fi dos sketches em `esp/` ficam como *placeholders*:
preencha na sua cópia e não suba senha (o repositório é público).

Se quiser levar a memória de uma máquina para outra, use o
`Empacotar.bat` — ele inclui o `memoria.db` no zip.

---

## Testes

```
Testar_NEBELL.bat
```

Onze suítes, mais de 1.500 testes. Cobrem desde o reconhecimento de
fala e a memória até o instalador, a autonomia, a ponte com o ESP e a
consistência entre o Python e a janela — por exemplo, toda ferramenta da
NEBELL precisa ter uma forma correspondente na HUD, e o teste falha
dizendo o nome se faltar.

---

## Licença

Uso pessoal. O Ollama, o Piper, o faster-whisper, o Tesseract e os
modelos têm cada um a sua própria licença.

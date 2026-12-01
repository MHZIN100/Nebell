# NEBELL na placa ESP32 (CYD) — monitor remoto

A placa **ESP32-2432S028R ("Cheap Yellow Display", 320×240)** mostra, de
longe, o que a NEBELL está fazendo no PC: ela recebe o estado por WebSocket
e anima a tela conforme (espera, ouvindo, pensando, falando, alerta), além
de um monitoramento de sala (relógio, clima e presença) quando está parada.

## Como as duas pontas conversam

- **PC:** `nebell_esp.py` (na raiz do projeto) é um servidor WebSocket na
  porta `8765`. A cada mudança de estado, o `ui_state` da NEBELL manda
  `{"estado": "..."}` para a placa — já traduzido para português
  (`idle→espera`, `listening→ouvindo`, `thinking→pensando`,
  `speaking→falando`, `erro→alerta`). Funciona mesmo com a janela fechada.
- **Placa:** `CYD_Nebell/CYD_Nebell.ino` conecta no PC como cliente
  WebSocket e anima conforme o estado recebido.

## Ligar o lado do PC

No `nebell_config.json` (ao lado do `nebell.py`):

```json
{ "esp_ligado": true, "esp_porta": 8765 }
```

Reinicie a NEBELL. A porta `8765` precisa estar liberada no firewall do
Windows (você já criou a regra).

## Autonomia (a NEBELL age sozinha)

A ponte agora é de **mão dupla**: a placa pode mandar leituras de volta
(um JSON por linha, ex.: `{"tipo":"quarto","temp":28.5,"umid":60,"luz":120,"presenca":1}`)
e a NEBELL decide o que fazer. Ela entende vários nomes (`temp`/`temperatura`,
`umid`/`umidade`, `luz`/`lux`/`ldr`, `presenca`/`pir`/`movimento`) e ignora
o resto (como `"tipo"`).

As regras (temperatura → ar, presença → luz) têm **histerese**, **tempo
mínimo ligado** e **cooldown**, para não ficar ligando/desligando à toa.
Por padrão a NEBELL só **decide e avisa** (mostra na janela e no console);
ela só manda o comando para a placa quando você tiver o hardware de saída
(emissor IR para o ar, relé para a luz) e ligar `autonomia_aciona_esp`.

Ajustes (todos opcionais) no `nebell_config.json`:

```json
{
  "esp_ligado": true,
  "autonomia_aciona_esp": false,
  "autonomia": {
    "ligada": true,
    "ar_regra": true,
    "ar_acao": "acima",      // "acima": liga o ar quando esquenta; "abaixo": aquecedor
    "temp_limite": 26.0,
    "temp_margem": 1.0,
    "ar_cooldown": 180.0,
    "ar_min_ligado": 300.0,
    "luz_regra": true,
    "luz_timeout": 120.0,
    "luz_so_no_escuro": true,
    "luz_limite": 400
  }
}
```

Para a regra da **luz** funcionar, a placa precisa mandar `presenca` (um
PIR). Para a do **ar**, precisa mandar `temp`. O que não chegar, a NEBELL
simplesmente não decide.

## Flashar a placa

1. **Bibliotecas** (Gerenciador de Bibliotecas do Arduino): `TFT_eSPI`,
   `ArduinoJson`, `WebSockets` (de Markus Sattler / Links2004).
2. Copie a pasta `CYD_Nebell/` para a sua pasta de sketches do Arduino.
3. Abra `CYD_Nebell.ino` e preencha, no topo, **seus dados**:
   - `WIFI_NOME` e `WIFI_SENHA`: o hotspot (2,4 GHz) onde o **PC também**
     está. (Não commite suas senhas — este repositório é público.)
   - `PC_IP`: o IP do PC nesse wifi (veja com `ipconfig`; é o endereço do
     PC, **não** o `.1` do roteador).
4. Compile e grave na placa.

## Conferir a conexão

- No Monitor Serial (115200), a placa imprime `WebSocket conectado ao PC`
  e os estados que chegam. Também mostra os `fps` a cada 2 s.
- Fale/use a NEBELL no PC: a tela da placa deve entrar em tela cheia com a
  animação do estado e **voltar na hora** ao monitoramento quando parar.

## Ajustes rápidos (no topo do .ino)

- `MOSTRAR_NOME_ESTADO` — `1` mostra o nome do estado embaixo; `0` esconde.
- `TEMPO_VOLTA` — `0` volta na hora ao monitoramento; aumente (ms) para
  segurar a animação um pouco mais.
- `PIR_PIN` — pino do sensor de presença (HC-SR501) no IO27.

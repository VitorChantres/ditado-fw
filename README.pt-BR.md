# ditado

**Ditado por voz offline para Windows, com privacidade em primeiro lugar.** Segure um atalho, fale e solte: o texto é digitado onde o cursor estiver. O áudio nunca vai para o disco nem para a rede.

[![CI](https://github.com/VitorChantres/ditado-fw/actions/workflows/ci.yml/badge.svg)](https://github.com/VitorChantres/ditado-fw/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![Windows](https://img.shields.io/badge/platform-Windows-0078D6)
[![Licença: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[English](README.md) · Português

![Demonstração: segurando AltGr+Espaço, falando, e o texto aparecendo no editor](docs/demo.gif)

## Por quê

O ditado nativo do Windows (`Win+H`) erra muito em português e depende do serviço de fala online da Microsoft. Os apps de ditado populares baseados no Whisper acertam bem mais, mas gravam o áudio em disco para histórico ou recuperação e só apagam depois, quando apagam.

O `ditado` mantém a precisão do Whisper e é rígido com a privacidade: **o áudio existe só na RAM, e só enquanto é transcrito.**

## Funcionalidades

- **Funciona em qualquer programa.** O texto é digitado na janela ativa, como um teclado.
- **Totalmente offline** depois de baixar o modelo uma vez. A opção `--offline` transforma isso em garantia.
- **Nenhum arquivo de áudio.** O microfone grava direto na memória, e o buffer é zerado depois do uso.
- **Nenhum log de texto.** O terminal mostra só durações e contagem de caracteres.
- **Área de transferência intocada.** Nada vai para o histórico do `Win+V`.
- **Atalho pensado para o dia a dia.** `Ctrl+Alt+Espaço`, ou `AltGr+Espaço` com uma mão só. O Espaço do atalho nunca chega à janela ativa.
- **Roda no processador de um notebook.** Não precisa de placa de vídeo. Leva cerca de 4 s para transcrever 18 s de fala num Intel Core de 11ª geração.

## Início rápido

```powershell
git clone https://github.com/VitorChantres/ditado-fw.git
cd ditado-fw
python -m venv .venv
.venv\Scripts\pip install .
.venv\Scripts\ditado
```

Na primeira execução, o modelo `small` (cerca de 480 MB) é baixado para `%USERPROFILE%\.cache\huggingface`. Espere aparecer `Ready.`, clique onde quer o texto, **segure `Ctrl+Alt+Espaço`, fale e solte.**

### Com uma mão: AltGr+Espaço

Em teclados com a tecla **AltGr**, como o ABNT2 brasileiro, o Windows trata o AltGr como Ctrl+Alt. Por isso, **segurar AltGr+Espaço funciona igual a Ctrl+Alt+Espaço**, sem precisar configurar nada.

### Comportamento do atalho

| Você faz | O que acontece |
|---|---|
| Segura o atalho, fala e solta | O texto é digitado com um espaço no final, para emendar o próximo trecho |
| Solta Ctrl ou Alt antes do Espaço | O mesmo: soltar qualquer tecla do atalho encerra a fala |
| Aperta outra tecla durante a fala | A fala é descartada e nada é digitado |
| Toca o atalho por menos de 0,4 s | É ignorado |
| Aperta Espaço sozinho | Vai para o programa normalmente |

### Opções

| Opção | Padrão | Descrição |
|---|---|---|
| `--model` | `small` | `tiny`, `base`, `small`, `medium`, `large-v3-turbo` |
| `--hotkey` | `ctrl+alt+space` | Modificadores (`ctrl`, `alt`, `shift`, `win`) mais uma tecla: uma letra ou um [nome de tecla do pynput](https://pynput.readthedocs.io/en/latest/keyboard.html#pynput.keyboard.Key). Exemplos: `ctrl+shift+d`, `f8`, `ctrl_r` |
| `--language` | `pt` | Idioma falado. Fixar o idioma evita que ele seja confundido em frases curtas. |
| `--beam-size` | `1` | `5` acerta um pouco mais em áudio difícil, mas é cerca de 1,7 vez mais lento |
| `--max-seconds` | `120` | Duração máxima de uma fala. O que passar disso é cortado. |
| `--threads` | `0` | Threads da CPU (`0` = automático) |
| `--offline` | desligado | Nunca usa a rede. Falha se o modelo ainda não estiver baixado. |

## Como funciona

```mermaid
flowchart LR
    KB([Teclado]) -->|hook de baixo nível| F[Filtro do atalho<br/>esconde a tecla gatilho]
    KB -->|outras teclas| CB[callbacks do pynput]
    F -->|iniciar / parar| Q[(fila de comandos)]
    CB -->|cancelar / parar| Q
    Q --> CT[Thread de controle]
    CT -->|abre| MIC[Microfone<br/>buffer na RAM]
    MIC -->|fala| AQ[(fila de áudio)]
    AQ --> W[Thread de transcrição<br/>faster-whisper int8]
    W -->|depois que Ctrl/Alt são soltos| OUT([Texto digitado<br/>na janela ativa])
    W -->|zera o buffer| X([Áudio descartado])
```

Cada thread tem uma única função, e elas só se comunicam por filas. Assim não há disputa por estado compartilhado:

| Thread | Função |
|---|---|
| Hook do teclado | Decide se a tecla gatilho é do atalho e a esconde da janela ativa. Só enfileira comandos. |
| Callbacks do pynput | Observam as outras teclas: cancelam se outra tecla for apertada e param quando um modificador é solto. |
| Controle | É o único ponto que muda o estado da gravação ou abre o microfone. |
| Transcrição | Transcreve, espera os modificadores serem soltos, digita e apaga o áudio. |

## Decisões técnicas

| Problema | Decisão | Motivo |
|---|---|---|
| Gravações em disco são um risco de privacidade | Capturar com `sounddevice` em arrays NumPy e passá-los direto ao `faster-whisper`. Zerar os buffers depois do uso. | Sem arquivo temporário, não há nada para vazar, recuperar ou esquecer de apagar. |
| Segurar o Espaço digitaria espaços no programa | Tratar a tecla gatilho num hook de baixo nível do Windows (`win32_event_filter`) e suprimi-la ali | O programa nunca vê o atalho, e o Espaço sozinho continua funcionando |
| O Windows remove sem aviso hooks que demoram a responder (`LowLevelHooksTimeout`) | O hook só enfileira comandos. Uma thread de controle separada abre o microfone. | Abrir um dispositivo de áudio pode levar centenas de ms, e o hook precisa retornar na hora |
| Digitar com Ctrl/Alt pressionados dispara atalhos (Ctrl+Alt+letra) | Antes de digitar, consultar o estado físico das teclas (`GetAsyncKeyState`) até todos os modificadores serem soltos | Usa o estado do sistema, e não eventos rastreados. Assim um evento perdido nunca deixa uma tecla "presa". |
| Colar exporia o texto no histórico da área de transferência | Digitar com eventos Unicode do `SendInput` (pynput) | Nada vai para o `Win+V` nem para a sincronização na nuvem |
| A própria digitação volta pelo hook do teclado | Ignorar eventos marcados com `LLKHF_INJECTED` | Evita autocancelamento e loops |
| Latência × precisão na CPU | Padrão `small`, `int8` e `beam_size=1` | Medido: `beam_size=5` foi cerca de 1,7 vez mais lento, com o mesmo resultado na fala de teste |
| Uso de rede | Carregar primeiro com `local_files_only=True` e desligar a telemetria do Hugging Face | Depois do primeiro download o app nunca precisa da rede. O `--offline` garante isso. |

## Privacidade

| Dado | Para onde vai |
|---|---|
| Áudio | Só para a RAM. É zerado e liberado depois da transcrição, nunca gravado em disco e nunca enviado. |
| Texto transcrito | Só para a janela ativa. Não vai para log, terminal nem área de transferência. |
| Rede | Usada uma vez, para baixar o modelo do Hugging Face. Use `--offline` para proibir depois disso. |

Ressalva: como em qualquer programa, se a RAM encher, o Windows pode mover memória para o `pagefile.sys`. Com falas curtas isso é improvável, e o resultado nunca é um arquivo de áudio que possa ser tocado.

## Desempenho

Medido num Intel Core de 11ª geração (8 threads, gráfico integrado Iris Xe, sem GPU dedicada), com `int8` e `beam_size=1`:

| Fala | `base` | `small` (padrão) |
|---|---|---|
| ~18 s | 1,9 s | 4,1 s |
| ~37 s | 3,3 s | 8,2 s |
| ~74 s | 4,7 s | 14,2 s |

A espera cresce junto com a fala, então **fale em blocos de até ~30 s** para uma resposta ágil. O `small` acerta bem mais que o `base` em português. O `medium` e o `large-v3-turbo` acertam ainda mais, mas ficam lentos demais para ditado só com CPU.

Para reproduzir os números na sua máquina:

```powershell
.venv\Scripts\python scripts\benchmark.py --synthetic
```

A opção `--synthetic` usa a voz em português do próprio Windows e apaga os áudios temporários no final. Você também pode passar seus próprios arquivos WAV (16 kHz, mono).

## Desenvolvimento

```powershell
.venv\Scripts\pip install -e ".[dev]"
.venv\Scripts\pytest            # 34 testes com hardware simulado: não precisa de microfone nem modelo
.venv\Scripts\ruff check .
.venv\Scripts\ruff format --check .
.venv\Scripts\pip-audit --skip-editable
```

A integração contínua roda tudo isso no `windows-latest` a cada push e pull request.

```
src/ditado/
├── cli.py        # argumentos, ponto de entrada
├── app.py        # threads, máquina de estados do atalho, transcrição
├── hotkey.py     # leitura do atalho, estado das teclas no Windows
├── recorder.py   # microfone -> RAM
└── model.py      # carga do modelo, modo offline
tests/            # simulações de teclado, microfone, modelo e digitação
scripts/benchmark.py
```

## Limitações

- **Só Windows.** Depende do hook de teclado de baixo nível do Win32 e do `GetAsyncKeyState`.
- Programas abertos **como administrador** não recebem o texto, a menos que o `ditado` também rode como administrador (proteção UIPI do Windows).
- Alguns jogos e sistemas anti-cheat bloqueiam a digitação simulada.
- O app usa o **microfone padrão**. Para trocar, vá em Configurações > Sistema > Som > Entrada.
- Se outro programa usar o mesmo atalho, os dois vão reagir. Troque com `--hotkey`.

## Feito com

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) (CTranslate2 + VAD Silero) · [sounddevice](https://github.com/spatialaudio/python-sounddevice) · [pynput](https://github.com/moses-palmer/pynput) · [NumPy](https://numpy.org)

## Licença

[MIT](LICENSE) © Vitor Chantres

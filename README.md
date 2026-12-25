# ViberOS

Pseudo-sistema operacional inspirado em terminais retrô de tela verde, estética de nostalgia digital e computadores clássicos.

O ViberOS combina uma interface TUI moderna construída com **Textual**, renderização Rich, um terminal próprio inspirado em Bash, aplicativos internos, jogos, música e comandos secretos.

---

## ViberOS 1.3.0 — Christmas Update

- Menu principal, Vibash e aplicativos continuam no mesmo runtime Textual. A Dynamic Island acompanha a reprodução e mostra conquistas em fila.
- Abra `settings` ou escolha `8` para trocar o tema, editar a preferência de gênero e controlar as animações. Viber Classic, Midnight, Cyberpunk, Terminal Retro e Crimson ficam disponíveis durante todo o ano.
- O VibeGotchi tem sete GIFs originais, três indicadores de cuidado e recuperação com remédio.

Veja o [changelog](CHANGELOG.md) para os detalhes da versão.

---

## 🖥️ Fluxo do sistema

```text
Boot Textual
    ↓
Primeiro acesso / Login Textual
    ↓
Boas-vindas
    ↓
Menu clássico do ViberOS
    ├─ Calendário
    ├─ Biblioteca de músicas
    ├─ Vibegotchi
    ├─ Vibe Invaders
    ├─ Conquistas
    ├─ Vibash
    ├─ Ajuda
    ├─ [8] Configurações
    └─ [9] Desligar
```

No primeiro acesso, o ViberOS solicita **idade, nome de usuário, preferência de gênero e senha** através de um wizard Textual. A senha é mascarada durante a digitação e armazenada localmente apenas em formato derivado por hash.

---

## 💻 Vibash

O **Vibash** é o shell do ViberOS, inspirado em comandos e convenções do Bash.

Ele mantém a proposta de terminal do projeto sem transformar a interface principal em apenas uma linha de comando.

Alguns comandos disponíveis:

- `ls`
- `cd`
- `mkdir`
- `rmdir`
- `touch`
- `rm`
- `cat`
- `echo`
- `pwd`
- `whoami` (o alias histórico `whoiam` também funciona)
- `hostname`
- `uname`
- `help`
- `man`
- `clear`
- `shutdown`
- `menu`
- `music status`
- `music next`
- `settings`
- `changelog`

O Vibash possui histórico com `↑` / `↓`, autocomplete básico com `Tab` e retorno ao menu com **Q quando a linha de comando está vazia**.

---

## 🎮 Aplicativos integrados

| Aplicativo | Descrição |
|---|---|
| `calendar` | Calendário do sistema |
| `music` | Biblioteca de músicas |
| `vibegotchi` | Mascote virtual do ViberOS |
| `vibe_invaders` | Arcade retrô com modos RETRO / VIBE e boss final |
| `achievements` | Central de conquistas |
| `vibash` | Shell inspirado em Bash |
| `settings` | Temas, perfil e animações |

Os aplicativos principais compartilham o mesmo `ViberOSApp`, evitando iniciar múltiplos loops Textual e preservando corretamente foco, navegação e retorno ao menu.

### Controles rápidos

| Tela | Controles |
|---|---|
| Calendário | `←/→` ou `A/D` muda o mês, `G` vai para uma data, `Q/Esc` volta |
| Biblioteca | `↑/↓` navega, `Enter` toca, `N` próxima, `M` mudo, `Q/Esc` volta |
| Vibegotchi | `↑/↓` navega, `Enter` confirma, `Q/Esc` volta; na criação `Esc` cancela |
| Vibe Invaders | `A/←` e `D/→` movem, `Espaço` atira, `Q/Esc` volta |
| Conquistas | `Q/Esc` volta |
| Vibash | `↑/↓` histórico, `Tab` autocomplete, `Ctrl+L` limpa, `Q` vazio ou `Esc` volta |

---

## 👾 Vibe Invaders

### RETRO
- Visual clássico
- Dificuldade mais acessível
- Estética minimalista original

### VIBE
- Visual alternativo
- Dificuldade maior
- Mecânicas adicionais durante o boss

O Vibe Invaders usa Textual como runtime de eventos/timers enquanto preserva renderables Rich onde eles continuam úteis.

---

## VibeGotchi

Saciedade, energia e humor vão de 0 a 100. O pet adoece quando os três indicadores chegam a zero. Para recuperá-lo, cuide dele até que todos estejam acima de zero e use **Medicar**. O desgaste ocorre durante a tela do pet, sem cobrança retroativa por tempo fora do jogo.

Saves antigos preservam nome, indicadores e contador de alimentação. Na primeira gravação no formato novo, o ViberOS guarda uma cópia em `save.json.1.2.bak`. A conquista histórica Transcendência continua visível para os perfis que já a obtiveram. A preferência de gênero altera apenas o título exibido para a conquista de cuidado perfeito.

O campo de jogo de Vibe Invaders ocupa 44 colunas e 24 linhas. A Dynamic Island reserva uma linha acima da interface.

---

## 🎵 Música

O ViberOS possui uma biblioteca própria de músicas e um sistema de reprodução automática.

A playlist pode:

- embaralhar as faixas;
- evitar repetição imediata;
- iniciar automaticamente uma nova música ao fim da anterior;
- aplicar fade-out/fade-in nas transições usando o event loop do Textual no runtime principal;
- pausar quando um app assume sua própria trilha;
- retomar a playlist do sistema ao retornar.

A maior parte da trilha atual foi criada especificamente para o projeto. A faixa principal temporária `ViberOS.mp3` ainda será substituída no futuro por uma composição autoral própria.

---

## 🥚 Segredos

Nem tudo aparece no menu ou na documentação de comandos.

Algumas experiências internas usam telas Textual próprias, incluindo vídeo ASCII, animações e sequências especiais. Elas retornam ao ViberOS sem abandonar o runtime principal.

Alguns segredos precisam ser descobertos. 👀

---

## 🏆 Conquistas

O sistema possui conquistas ligadas ao uso do ViberOS, Vibe Invaders, VibeGotchi, Calendário e segredos do sistema. A Dynamic Island mostra a música em uma cápsula centralizada. Quando há espaço livre abaixo, a moldura da conquista exibe título, descrição e raridade. Em espaço apertado, a própria cápsula mostra o aviso. O destaque animado das conquistas raras pode ser desativado nas configurações.

---

## ➗ Expressões matemáticas

O Vibash suporta cálculos simples, por exemplo:

- `5 + 5`
- `10 * 8`
- `(4 + 2) ** 2`
- `25 % 4`

Operadores suportados: `+`, `-`, `*`, `/`, `//`, `%`, `**` e `()`.

---

## 🔐 Dados locais e segurança

- O filesystem virtual é limitado à área própria do ViberOS.
- Senhas novas utilizam **PBKDF2-SHA256** com salt.
- Perfis antigos com senha em texto puro são migrados após um login válido.
- Arquivos JSON críticos usam gravação atômica e fallback em caso de corrupção.
- Logs não registram argumentos completos dos comandos.

---

## 🛠️ Execução e testes

Requer **Python 3.12 ou superior**. Instale as dependências:

```bash
pip install -r requirements.txt
```

Execute:

```bash
python main.py
```

Para testes:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Os testes cobrem dados persistidos, áudio, datas do evento, colisões do jogo e navegação Textual. O painel do VibeGotchi exibe os GIFs originais em até 32×9 células. No Windows, a imagem nativa é desenhada sobre os blocos coloridos quando o terminal anuncia suporte a Sixel. Se a imagem nativa não aparecer, os blocos continuam visíveis. Em outros ambientes, a imagem pode usar Sixel quando o terminal confirma suporte.

A camada de interface atual usa **Textual 8.2.8 + Rich 15.0.0**. O Rich renderiza conteúdo dentro dos widgets Textual.

Para chegar rapidamente ao boss durante testes:

```bash
VIBEROS_BOSS_WAVE=2 python main.py
```

No comportamento normal, o boss permanece na wave 10.

---

## 🎨 Estética

Tela verde. Linha de comando. Música retrô. ASCII. Interface minimalista.

Como se um computador esquecido no tempo ainda continuasse ligado em algum lugar.

---

## ⚠️ Aviso

Nem todos os comandos são documentados.
Alguns foram feitos para serem descobertos.

"""
Macro Recorder - record and replay mouse and keyboard actions on Windows.

Requirements: pynput (required); pystray + Pillow (optional, system tray icon).
Default global shortcuts: F8 = record / stop | F9 = play / pause | F10 = stop everything
(all configurable in Settings). Macros are saved automatically in
%APPDATA%/MacroRecorder/macros_library.json.
"""
import base64
import copy
import re
import io
import json
import math
import random
import os
import sys
import threading
import uuid

try:
    from ._version import __version__
except ImportError:       # executado como script (python app.py)
    __version__ = "0.0.0"

try:                      # ícone na bandeja do sistema (opcional)
    import pystray
    from PIL import Image as PILImage
except Exception:
    pystray = None
    PILImage = None
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from pynput import keyboard, mouse

# Coordenadas corretas em ecrãs com escala (DPI) no Windows
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

DEFAULT_HOTKEYS = {"rec": "key:Key.f8", "play": "key:Key.f9", "stop": "key:Key.f10"}

# ---------- Aparência ----------
BG = "#0B0D12"        # fundo da janela
PANEL = "#151922"     # painéis principais
PANEL2 = "#1B202B"    # caixas dentro dos painéis
SIDEBAR = "#0E1016"   # barra lateral
LINE = "#2A303C"      # linhas e contornos
HOVER = "#222836"     # rato por cima
WELL = "#10131A"      # campos e tabelas
TEXT = "#F2F4F8"
MUTED = "#8B93A5"
ACCENT = "#FF2638"    # vermelho de destaque
ACCENT_L = "#FF4A5A"
ACCENT_D = "#8E1420"
REC = ACCENT          # gravar
PLAY = "#22D17B"      # estado «Pronto»
PATH = "#FF6B78"      # trajeto do rato
CLICK = "#FFC857"     # cliques
FONT = "Segoe UI"
ORANGE = "#FFA24A"    # ações do rato no editor
GAP = 0.05            # tempo entre "premir" e "soltar" ao adicionar os dois de uma vez

# ======================================================================
#  Idiomas: English (predefinido), Português, Español
#  T("texto em português") devolve o texto no idioma escolhido.
# ======================================================================
LANG = "en"
LANG_NAMES = {"en": "English", "pt": "Português", "es": "Español"}
SETTINGS_FILE = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"),
                             "MacroRecorder", "settings.json")

_TABLE = [
    # (português, English, español)
    ("Rato e teclado", "Mouse and keyboard", "Ratón y teclado"),
    ("Só rato", "Mouse only", "Solo ratón"),
    ("Só teclado", "Keyboard only", "Solo teclado"),
    ("Clique do rato", "Mouse click", "Clic del ratón"),
    ("Tecla", "Key", "Tecla"),
    ("Mover rato", "Move mouse", "Mover ratón"),
    ("Scroll", "Scroll", "Desplazamiento"),
    ("Premir", "Press", "Pulsar"),
    ("Soltar", "Release", "Soltar"),
    ("Premir e soltar", "Press and release", "Pulsar y soltar"),
    ("Esquerdo", "Left", "Izquierdo"),
    ("Direito", "Right", "Derecho"),
    ("Meio", "Middle", "Central"),
    ("Lateral 1 (recuar)", "Side 1 (back)", "Lateral 1 (atrás)"),
    ("Lateral 2 (avançar)", "Side 2 (forward)", "Lateral 2 (adelante)"),
    ("esquerdo", "left", "izquierdo"),
    ("direito", "right", "derecho"),
    ("do meio", "middle", "central"),
    ("lateral 1", "side 1", "lateral 1"),
    ("lateral 2", "side 2", "lateral 2"),
    ("Executar uma vez", "Run once", "Ejecutar una vez"),
    ("Repetir enquanto premido", "Repeat while held", "Repetir mientras se mantiene pulsado"),
    ("Ligar / desligar (repete sem parar)", "Toggle on / off (repeats nonstop)",
     "Activar / desactivar (repite sin parar)"),
    ("Uma vez", "Once", "Una vez"),
    ("Enquanto premido", "While held", "Mientras pulsado"),
    ("Ligar/desligar", "Toggle", "Alternar"),
    ("Rato: botão esquerdo", "Mouse: left button", "Ratón: botón izquierdo"),
    ("Rato: botão direito", "Mouse: right button", "Ratón: botón derecho"),
    ("Rato: botão do meio", "Mouse: middle button", "Ratón: botón central"),
    ("Rato: lateral 1 (recuar)", "Mouse: side button 1 (back)", "Ratón: lateral 1 (atrás)"),
    ("Rato: lateral 2 (avançar)", "Mouse: side button 2 (forward)", "Ratón: lateral 2 (adelante)"),
    ("Rato esquerdo", "Left mouse", "Ratón izq."),
    ("Rato direito", "Right mouse", "Ratón der."),
    ("Rato meio", "Middle mouse", "Ratón central"),
    ("Lateral 1", "Side 1", "Lateral 1"),
    ("Lateral 2", "Side 2", "Lateral 2"),
    ("Rato: {x}", "Mouse: {x}", "Ratón: {x}"),
    ("Tecla {k}", "Key {k}", "Tecla {k}"),
    ("Tecla (código {n})", "Key (code {n})", "Tecla (código {n})"),
    ("Sem botão de ativação", "No activation button", "Sin botón de activación"),
    ("Indique a tecla (ou use o botão Capturar).", "Enter the key (or use the Capture button).",
     "Indique la tecla (o use el botón Capturar)."),
    ("Tecla desconhecida: «{txt}». Exemplos: a, enter, space, ctrl, shift, tab, esc, f5, up, down.",
     "Unknown key: «{txt}». Examples: a, enter, space, ctrl, shift, tab, esc, f5, up, down.",
     "Tecla desconocida: «{txt}». Ejemplos: a, enter, space, ctrl, shift, tab, esc, f5, up, down."),
    ("Rato", "Mouse", "Ratón"),
    ("Teclado", "Keyboard", "Teclado"),
    ("Mover", "Move", "Mover"),
    ("Clique {btn}", "{btn} click", "Clic {btn}"),
    # editor
    ("Ações gravadas", "Recorded actions", "Acciones grabadas"),
    ("{n} ações", "{n} actions", "{n} acciones"),
    (" ({h} movimentos ocultos)", " ({h} mouse moves hidden)", " ({h} movimientos ocultos)"),
    ("Mostrar movimentos do rato", "Show mouse movements", "Mostrar movimientos del ratón"),
    ("Tipo", "Type", "Tipo"),
    ("Ação", "Action", "Acción"),
    ("Atraso (s)", "Delay (s)", "Retardo (s)"),
    ("Atraso", "Delay", "Retardo"),
    ("Sem ações gravadas", "No recorded actions", "Sin acciones grabadas"),
    ("As ações gravadas irão aparecer aqui.", "Recorded actions will appear here.",
     "Las acciones grabadas aparecerán aquí."),
    ("Capturar", "Capture", "Capturar"),
    ("Capturar (3 s)", "Capture (3 s)", "Capturar (3 s)"),
    ("Vertical (+ sobe, − desce)", "Vertical (+ up, − down)", "Vertical (+ sube, − baja)"),
    ("Botão", "Button", "Botón"),
    ("Posição", "Position", "Posición"),
    ("Aplicar ao selecionado", "Apply to selected", "Aplicar a la selección"),
    ("Adicionar depois", "Add after", "Añadir después"),
    ("Duplicar", "Duplicate", "Duplicar"),
    ("Apagar", "Delete", "Borrar"),
    ("Subir", "Move up", "Subir"),
    ("Descer", "Move down", "Bajar"),
    ("«{what}» tem de ser um número.", "“{what}” must be a number.", "«{what}» debe ser un número."),
    ("«{what}» não pode ser menor que {minimum}.", "“{what}” cannot be less than {minimum}.",
     "«{what}» no puede ser menor que {minimum}."),
    ("Preencha X e Y, ou deixe os dois vazios para manter a posição.",
     "Fill in X and Y, or leave both empty to keep the position.",
     "Rellene X e Y, o deje ambos vacíos para mantener la posición."),
    ("Pare a gravação ou a reprodução antes de editar.",
     "Stop recording or playback before editing.",
     "Detenga la grabación o la reproducción antes de editar."),
    ("Editor de ações", "Action editor", "Editor de acciones"),
    ("Selecione primeiro uma linha na lista.", "Select a row in the list first.",
     "Seleccione primero una fila de la lista."),
    ("Ação alterada.", "Action updated.", "Acción modificada."),
    ("Ação adicionada.", "Action added.", "Acción añadida."),
    ("Ação duplicada.", "Action duplicated.", "Acción duplicada."),
    ("Ação apagada.", "Action deleted.", "Acción borrada."),
    ("Ação movida.", "Action moved.", "Acción movida."),
    ("Carregue agora na tecla que quer usar…", "Now press the key you want to use…",
     "Pulse ahora la tecla que quiere usar…"),
    ("Tecla capturada: {k}", "Key captured: {k}", "Tecla capturada: {k}"),
    ("Posição capturada: ({x}, {y})", "Position captured: ({x}, {y})",
     "Posición capturada: ({x}, {y})"),
    ("Ponha o rato no ponto pretendido… {n}", "Place the mouse at the desired point… {n}",
     "Coloque el ratón en el punto deseado… {n}"),
    # janela principal
    ("Pronto. Carregue em F8 para gravar.", "Ready. Press F8 to record.",
     "Listo. Pulse F8 para grabar."),
    ("Ecrã inteiro", "Full screen", "Pantalla completa"),
    ("Sair do ecrã inteiro", "Exit full screen", "Salir de pantalla completa"),
    ("Grave, edite e automatize ações do rato e teclado",
     "Record, edit and automate mouse and keyboard actions",
     "Graba, edita y automatiza acciones del ratón y el teclado"),
    ("Gravador", "Recorder", "Grabador"),
    ("Macros", "Macros", "Macros"),
    ("Definições", "Settings", "Configuración"),
    ("Ajuda", "Help", "Ayuda"),
    ("{n} eventos", "{n} events", "{n} eventos"),
    ("Gravar", "Record", "Grabar"),
    ("Reproduzir", "Play", "Reproducir"),
    ("Parar", "Stop", "Detener"),
    ("Parar gravação", "Stop recording", "Detener grabación"),
    ("Repetir sem parar", "Repeat nonstop", "Repetir sin parar"),
    ("Repetições", "Repetitions", "Repeticiones"),
    ("Velocidade", "Speed", "Velocidad"),
    ("Pausa entre repetições", "Pause between repetitions", "Pausa entre repeticiones"),
    ("Exportar", "Export", "Exportar"),
    ("Importar", "Import", "Importar"),
    ("Limpar", "Clear", "Limpiar"),
    ("Editor", "Editor", "Editor"),
    ("Fechar editor", "Close editor", "Cerrar editor"),
    ("A gravar", "Recording", "Grabando"),
    ("A reproduzir", "Playing", "Reproduciendo"),
    ("Pronto", "Ready", "Listo"),
    ("A gravar… mexa o rato", "Recording… move the mouse", "Grabando… mueva el ratón"),
    ("A gravar o teclado…", "Recording the keyboard…", "Grabando el teclado…"),
    ("{n} teclas", "{n} keys", "{n} teclas"),
    ("{n} teclas gravadas", "{n} keys recorded", "{n} teclas grabadas"),
    ("Macro só de teclado", "Keyboard-only macro", "Macro solo de teclado"),
    ("Ainda sem gravação", "No recording yet", "Aún sin grabación"),
    ("Escolha o que gravar e carregue em F8", "Choose what to record and press F8",
     "Elija qué grabar y pulse F8"),
    ("A gravar… carregue em F8 para parar.", "Recording… press F8 to stop.",
     "Grabando… pulse F8 para detener."),
    ("Gravação concluída em «{name}»: {n} eventos.", "Recording finished in “{name}”: {n} events.",
     "Grabación terminada en «{name}»: {n} eventos."),
    ("A reproduzir «{name}»… repetição {n}", "Playing “{name}”… repetition {n}",
     "Reproduciendo «{name}»… repetición {n}"),
    (" de {total}", " of {total}", " de {total}"),
    ("  (F10 para parar)", "  (F10 to stop)", "  (F10 para detener)"),
    ("«{name}» terminada.", "“{name}” finished.", "«{name}» terminada."),
    ("Erro na reprodução: {e}", "Playback error: {e}", "Error de reproducción: {e}"),
    ("Erro na interface: {e}", "Interface error: {e}", "Error en la interfaz: {e}"),
    # separador Macros
    ("As minhas macros", "My macros", "Mis macros"),
    ("Ativação", "Activation", "Activación"),
    ("Modo", "Mode", "Modo"),
    ("Nova", "New", "Nueva"),
    ("Detalhes da macro", "Macro details", "Detalles de la macro"),
    ("Nome", "Name", "Nombre"),
    ("Renomear", "Rename", "Renombrar"),
    ("Definir", "Set", "Definir"),
    ("Ativar os botões de ativação das macros", "Enable macro activation buttons",
     "Activar los botones de activación de las macros"),
    ("Em «Definir», prima a tecla, o botão do rato ou um botão lateral (Esc cancela). "
     "Os botões de ativação não funcionam enquanto grava nem enquanto escreve num campo desta janela.",
     "Click “Set”, then press the key, mouse button or a side button (Esc cancels). "
     "Activation buttons do not work while recording or while typing in a field of this window.",
     "En «Definir», pulse la tecla, el botón del ratón o un botón lateral (Esc cancela). "
     "Los botones de activación no funcionan mientras graba ni mientras escribe en un campo de esta ventana."),
    ("{n} macros", "{n} macros", "{n} macros"),
    ("Sem botão de ativação (defina-o no separador Macros)",
     "No activation button (set it in the Macros tab)",
     "Sin botón de activación (defínalo en la pestaña Macros)"),
    # definições / ajuda
    ("Idioma", "Language", "Idioma"),
    ("As macros ficam guardadas automaticamente em:", "Macros are saved automatically in:",
     "Las macros se guardan automáticamente en:"),
    ("Abrir a pasta das macros", "Open macros folder", "Abrir la carpeta de macros"),
    ("Janela", "Window", "Ventana"),
    ("Minimizar", "Minimize", "Minimizar"),
    ("Maximizar", "Maximize", "Maximizar"),
    ("Ecrã inteiro (F11)", "Full screen (F11)", "Pantalla completa (F11)"),
    ("Não foi possível abrir a pasta: {e}", "Could not open the folder: {e}",
     "No se pudo abrir la carpeta: {e}"),
    ("Idioma alterado.", "Language changed.", "Idioma cambiado."),
    ("Teclado como hardware / scancodes (jogos)", "Keyboard as hardware / scancodes (games)",
     "Teclado como hardware / scancodes (juegos)"),
    ("Os jogos 3D leem o rato e o teclado diretamente do sistema: ligue «Movimento do rato "
     "relativo» (ou use «Mover rato (relativo)») e deixe «Teclado como hardware» ligado. Em segundo "
     "plano os jogos ignoram o rato, por isso essas macros têm de usar o rato real. Jogos online "
     "com anti-cheat (como o Fortnite) podem ignorar entradas simuladas e as macros podem violar as "
     "regras do jogo: use por sua conta e risco.",
     "3D games read the mouse and keyboard directly from the system: turn on “Relative mouse "
     "movement” (or use “Move mouse (relative)”) and keep “Keyboard as hardware” on. In the "
     "background games ignore the mouse, so those macros must use the real mouse. Online games with "
     "anti-cheat (such as Fortnite) may ignore simulated input, and macros may break the game's "
     "rules: use at your own risk.",
     "Los juegos 3D leen el ratón y el teclado directamente del sistema: active «Movimiento del "
     "ratón relativo» (o use «Mover ratón (relativo)») y deje «Teclado como hardware» activado. En "
     "segundo plano los juegos ignoran el ratón, por lo que esas macros deben usar el ratón real. "
     "Los juegos en línea con anticheat (como Fortnite) pueden ignorar la entrada simulada y las "
     "macros pueden infringir las reglas del juego: úselo bajo su propia responsabilidad."),
    ("Mover rato (relativo)", "Move mouse (relative)", "Mover ratón (relativo)"),
    ("Deslocamento (px)", "Offset (px)", "Desplazamiento (px)"),
    ("Movimento do rato relativo (jogos e apps 3D)", "Relative mouse movement (games and 3D apps)",
     "Movimiento del ratón relativo (juegos y apps 3D)"),
    ("Jogos", "Games", "Juegos"),
    ("Os jogos 3D leem o movimento relativo do rato, não a posição do cursor. Ligue «Movimento do "
     "rato relativo» na macro, ou use a ação «Mover rato (relativo)». Jogos online com anti-cheat "
     "(como o Fortnite) podem ignorar entradas simuladas e as macros podem violar as regras do "
     "jogo: use por sua conta e risco.",
     "3D games read relative mouse movement, not the cursor position. Turn on “Relative mouse "
     "movement” for the macro, or use the “Move mouse (relative)” action. Online games with "
     "anti-cheat (such as Fortnite) may ignore simulated input, and macros may break the game's "
     "rules: use at your own risk.",
     "Los juegos 3D leen el movimiento relativo del ratón, no la posición del cursor. Active "
     "«Movimiento del ratón relativo» en la macro, o use la acción «Mover ratón (relativo)». Los "
     "juegos en línea con anticheat (como Fortnite) pueden ignorar la entrada simulada y las macros "
     "pueden infringir las reglas del juego: úselo bajo su propia responsabilidad."),
    ("Executar em segundo plano (não usa o rato nem o teclado reais)",
     "Run in the background (does not use the real mouse or keyboard)",
     "Ejecutar en segundo plano (no usa el ratón ni el teclado reales)"),
    ("Para usar o computador normalmente enquanto a macro corre. Funciona na maioria das "
     "aplicações do Windows; jogos e alguns programas podem ignorar este modo. Dica: ative-a com "
     "um botão do rato ou uma combinação (ex.: Ctrl+Shift+X) para não escrever nada na janela em "
     "que está a trabalhar.",
     "Lets you use the computer normally while the macro runs. Works with most Windows "
     "applications; games and some programs may ignore this mode. Tip: trigger it with a mouse "
     "button or a combination (e.g. Ctrl+Shift+X) so nothing is typed into the window you are "
     "working in.",
     "Para usar el ordenador con normalidad mientras la macro se ejecuta. Funciona con la mayoría "
     "de las aplicaciones de Windows; los juegos y algunos programas pueden ignorar este modo. "
     "Consejo: actívela con un botón del ratón o una combinación (p. ej., Ctrl+Shift+X) para no "
     "escribir nada en la ventana en la que está trabajando."),
    ("Defina primeiro a aplicação em que a macro deve correr.",
     "First set the application the macro should run in.",
     "Defina primero la aplicación en la que debe ejecutarse la macro."),
    ("A janela de «{app}» foi fechada.", "The window of “{app}” was closed.",
     "La ventana de «{app}» se cerró."),
    ("Segundo plano", "Background mode", "Segundo plano"),
    ("Ligando «Executar em segundo plano» numa macro (com a aplicação definida), ela envia os "
     "cliques e as teclas diretamente à janela dessa aplicação e podes continuar a usar o "
     "computador. Atalhos com Ctrl/Alt não funcionam neste modo, e jogos ou programas que ignoram "
     "mensagens do Windows não reagem.",
     "Turning on “Run in the background” for a macro (with the application set) sends the clicks "
     "and keys directly to that application's window, so you can keep using the computer. "
     "Shortcuts with Ctrl/Alt do not work in this mode, and games or programs that ignore Windows "
     "messages will not react.",
     "Al activar «Ejecutar en segundo plano» en una macro (con la aplicación definida), esta envía "
     "los clics y las teclas directamente a la ventana de esa aplicación y puede seguir usando el "
     "ordenador. Los atajos con Ctrl/Alt no funcionan en este modo, y los juegos o programas que "
     "ignoran los mensajes de Windows no reaccionarán."),
    ("Aplicação", "Application", "Aplicación"),
    ("Vazio = funciona em qualquer aplicação. Ex.: notepad.exe",
     "Empty = works in any application. E.g.: notepad.exe",
     "Vacío = funciona en cualquier aplicación. Ej.: notepad.exe"),
    ("Posições relativas à janela", "Positions relative to the window",
     "Posiciones relativas a la ventana"),
    ("Fixar agora (3 s)", "Pin now (3 s)", "Fijar ahora (3 s)"),
    ("Sem janela de referência", "No reference window", "Sin ventana de referencia"),
    ("Janela de referência: {app} ({x}, {y})", "Reference window: {app} ({x}, {y})",
     "Ventana de referencia: {app} ({x}, {y})"),
    ("Ponha em foco a janela pretendida… {n}", "Focus the desired window… {n}",
     "Ponga en primer plano la ventana deseada… {n}"),
    ("Aplicação capturada: {app}", "Application captured: {app}", "Aplicación capturada: {app}"),
    ("Não foi possível identificar a aplicação em foco.",
     "Could not identify the focused application.",
     "No se pudo identificar la aplicación en primer plano."),
    ("Essa janela é o próprio Macro Recorder. Escolha outra.",
     "That window is Macro Recorder itself. Choose another one.",
     "Esa ventana es el propio Macro Recorder. Elija otra."),
    ("Janela de referência fixada: {app} ({x}, {y}).", "Reference window pinned: {app} ({x}, {y}).",
     "Ventana de referencia fijada: {app} ({x}, {y})."),
    ("Janela de referência definida: {app} ({x}, {y}).", "Reference window set: {app} ({x}, {y}).",
     "Ventana de referencia definida: {app} ({x}, {y})."),
    ("Defina a janela de referência: grave de novo ou carregue em «Fixar agora».",
     "Set the reference window: record again or click “Pin now”.",
     "Defina la ventana de referencia: grabe de nuevo o pulse «Fijar ahora»."),
    ("Esta macro é relativa à janela, mas ainda não tem janela de referência. Grave de novo ou "
     "use «Fixar agora».",
     "This macro is relative to a window but has no reference window yet. Record again or use "
     "“Pin now”.",
     "Esta macro es relativa a la ventana, pero aún no tiene ventana de referencia. Grabe de nuevo "
     "o use «Fijar ahora»."),
    ("Não encontrei nenhuma janela de «{app}» aberta.", "I could not find an open window of “{app}”.",
     "No encontré ninguna ventana abierta de «{app}»."),
    ("Esperar", "Wait", "Esperar"),
    ("Escrever texto", "Type text", "Escribir texto"),
    ("Texto", "Text", "Texto"),
    ("Duração (s)", "Duration (s)", "Duración (s)"),
    ("Duração", "Duration", "Duración"),
    ("Escreva o texto a escrever.", "Enter the text to type.", "Escriba el texto a escribir."),
    ("Desfazer", "Undo", "Deshacer"),
    ("Refazer", "Redo", "Rehacer"),
    ("Desfeito.", "Undone.", "Deshecho."),
    ("Refeito.", "Redone.", "Rehecho."),
    ("Nada para desfazer.", "Nothing to undo.", "Nada que deshacer."),
    ("Nada para refazer.", "Nothing to redo.", "Nada que rehacer."),
    ("Atraso aplicado a {n} ações.", "Delay applied to {n} actions.", "Retardo aplicado a {n} acciones."),
    ("{n} ações duplicadas.", "{n} actions duplicated.", "{n} acciones duplicadas."),
    ("{n} ações apagadas.", "{n} actions deleted.", "{n} acciones borradas."),
    ("{n} ações movidas.", "{n} actions moved.", "{n} acciones movidas."),
    ("{n} ações selecionadas. «Aplicar» muda só o atraso.",
     "{n} actions selected. “Apply” changes only the delay.",
     "{n} acciones seleccionadas. «Aplicar» solo cambia el retardo."),
    ("Opções desta macro", "Options for this macro", "Opciones de esta macro"),
    ("Atraso aleatório", "Random delay", "Retardo aleatorio"),
    ("Pausar", "Pause", "Pausar"),
    ("Retomar", "Resume", "Reanudar"),
    ("Pausar / retomar", "Pause / resume", "Pausar / reanudar"),
    ("«{name}» retomada.", "“{name}” resumed.", "«{name}» reanudada."),
    ("«{name}» em pausa. Carregue em F9 para retomar.",
     "“{name}” paused. Press F9 to resume.", "«{name}» en pausa. Pulse F9 para reanudar."),
    ("Reproduzir / pausar a macro selecionada", "Play / pause the selected macro",
     "Reproducir / pausar la macro seleccionada"),
    ("F8  Gravar / parar gravação\nF9  Reproduzir / pausar a macro selecionada\nF10  Parar todas as macros",
     "F8  Record / stop recording\nF9  Play / pause the selected macro\nF10  Stop all macros",
     "F8  Grabar / detener grabación\nF9  Reproducir / pausar la macro seleccionada\nF10  Detener todas las macros"),
    ("Atalhos globais", "Global shortcuts", "Atajos globales"),
    ("Reproduzir a macro selecionada", "Play the selected macro", "Reproducir la macro seleccionada"),
    ("Repor predefinições", "Restore defaults", "Restaurar valores predeterminados"),
    ("Atalhos atualizados.", "Shortcuts updated.", "Atajos actualizados."),
    ("Prima a tecla, a combinação ou o botão do rato (também os laterais). Esc cancela.",
     "Press the key, the combination or the mouse button (side buttons too). Esc cancels.",
     "Pulse la tecla, la combinación o el botón del ratón (también los laterales). Esc cancela."),
    ("{label} já é um atalho global do programa. Escolha outro botão.",
     "{label} is already a global shortcut of the program. Choose another button.",
     "{label} ya es un atajo global del programa. Elija otro botón."),
    ("Os atalhos globais têm de ser teclas (ou combinações de teclas).",
     "Global shortcuts must be keys (or key combinations).",
     "Los atajos globales deben ser teclas (o combinaciones de teclas)."),
    ("{label} já está a ser usado por outro atalho.", "{label} is already used by another shortcut.",
     "{label} ya está siendo usado por otro atajo."),
    ("{label} já é o botão de ativação da macro «{name}».",
     "{label} is already the activation button of the macro “{name}”.",
     "{label} ya es el botón de activación de la macro «{name}»."),
    ("Em «Definir», prima a tecla, a combinação (ex.: Ctrl+Shift+X), o botão do rato ou um botão "
     "lateral (Esc cancela). Os botões de ativação não funcionam enquanto grava nem enquanto "
     "escreve num campo desta janela.",
     "Click “Set”, then press the key, the combination (e.g. Ctrl+Shift+X), the mouse button or a "
     "side button (Esc cancels). Activation buttons do not work while recording or while typing in "
     "a field of this window.",
     "En «Definir», pulse la tecla, la combinación (p. ej., Ctrl+Shift+X), el botón del ratón o un "
     "botón lateral (Esc cancela). Los botones de activación no funcionan mientras graba ni "
     "mientras escribe en un campo de esta ventana."),
    ("No separador Macros, escolha para cada macro uma tecla, uma combinação (ex.: Ctrl+Shift+X), "
     "um botão do rato ou um botão lateral. Os atalhos globais podem ser mudados em Definições.",
     "In the Macros tab, choose for each macro a key, a combination (e.g. Ctrl+Shift+X), a mouse "
     "button or a side button. Global shortcuts can be changed in Settings.",
     "En la pestaña Macros, elija para cada macro una tecla, una combinación (p. ej., Ctrl+Shift+X), "
     "un botón del ratón o un botón lateral. Los atajos globales se pueden cambiar en Configuración."),
    ("Sistema", "System", "Sistema"),
    ("Mostrar ícone na bandeja do sistema", "Show icon in the system tray",
     "Mostrar icono en la bandeja del sistema"),
    ("Fechar a janela minimiza para a bandeja", "Closing the window minimizes to the tray",
     "Cerrar la ventana la minimiza a la bandeja"),
    ("Iniciar com o Windows (minimizado)", "Start with Windows (minimized)",
     "Iniciar con Windows (minimizado)"),
    ("A correr como administrador: {s}", "Running as administrator: {s}",
     "Ejecutando como administrador: {s}"),
    ("Sim", "Yes", "Sí"),
    ("Não", "No", "No"),
    ("Reiniciar como administrador", "Restart as administrator", "Reiniciar como administrador"),
    ("Programas a correr como administrador só recebem as macros (e as teclas de ativação) se o "
     "Macro Recorder também correr como administrador.",
     "Programs running as administrator only receive macros (and activation keys) if "
     "Macro Recorder also runs as administrator.",
     "Los programas que se ejecutan como administrador solo reciben las macros (y las teclas de "
     "activación) si Macro Recorder también se ejecuta como administrador."),
    ("Ícone da bandeja indisponível (falta o módulo pystray).",
     "Tray icon unavailable (the pystray module is missing).",
     "Icono de bandeja no disponible (falta el módulo pystray)."),
    ("Mostrar / ocultar janela", "Show / hide window", "Mostrar / ocultar ventana"),
    ("Gravar / parar gravação", "Record / stop recording", "Grabar / detener grabación"),
    ("Parar todas as macros", "Stop all macros", "Detener todas las macros"),
    ("Sair", "Exit", "Salir"),
    ("A aplicação continua ativa na bandeja do sistema.",
     "The application keeps running in the system tray.",
     "La aplicación sigue activa en la bandeja del sistema."),
    ("Não foi possível reiniciar como administrador.", "Could not restart as administrator.",
     "No se pudo reiniciar como administrador."),
    ("Não foi possível alterar o arranque com o Windows: {e}",
     "Could not change startup with Windows: {e}",
     "No se pudo cambiar el inicio con Windows: {e}"),
    ("A aplicação já está aberta. Procure o ícone junto ao relógio.",
     "The application is already running. Look for the icon next to the clock.",
     "La aplicación ya está abierta. Busque el icono junto al reloj."),
    ("Atalhos globais (funcionam em qualquer janela)", "Global shortcuts (work in any window)",
     "Atajos globales (funcionan en cualquier ventana)"),
    ("F8  Gravar / parar gravação\nF9  Reproduzir a macro selecionada\nF10  Parar todas as macros",
     "F8  Record / stop recording\nF9  Play the selected macro\nF10  Stop all macros",
     "F8  Grabar / detener grabación\nF9  Reproducir la macro seleccionada\nF10  Detener todas las macros"),
    ("Botões de ativação", "Activation buttons", "Botones de activación"),
    ("No separador Macros, escolha uma tecla, um botão do rato ou um botão lateral para cada macro.",
     "In the Macros tab, choose a key, a mouse button or a side button for each macro.",
     "En la pestaña Macros, elija una tecla, un botón del ratón o un botón lateral para cada macro."),
    ("Modos de execução", "Run modes", "Modos de ejecución"),
    ("Uma vez: executa a macro uma vez.\nEnquanto premido: repete enquanto mantém o botão carregado.\n"
     "Ligar/desligar: repete sem parar até voltar a carregar.",
     "Once: runs the macro one time.\nWhile held: repeats as long as you hold the button.\n"
     "Toggle: repeats nonstop until you press it again.",
     "Una vez: ejecuta la macro una vez.\nMientras pulsado: repite mientras mantiene el botón pulsado.\n"
     "Alternar: repite sin parar hasta que vuelva a pulsarlo."),
    ("Notas", "Notes", "Notas"),
    ("O botão de ativação continua a chegar ao programa em foco. Os botões de ativação ficam inativos "
     "durante a gravação e enquanto escreve num campo desta janela.",
     "The activation button still reaches the focused program. Activation buttons are inactive "
     "while recording and while typing in a field of this window.",
     "El botón de activación sigue llegando al programa enfocado. Los botones de activación están "
     "inactivos durante la grabación y mientras escribe en un campo de esta ventana."),
    # estado / mensagens
    ("Ecrã inteiro. Carregue em Esc ou F11 para sair.", "Full screen. Press Esc or F11 to exit.",
     "Pantalla completa. Pulse Esc o F11 para salir."),
    ("Modo janela.", "Windowed mode.", "Modo ventana."),
    ("Janela estreita: painel de ações ocultado (volta ao alargar).",
     "Narrow window: actions panel hidden (it returns when widened).",
     "Ventana estrecha: panel de acciones oculto (vuelve al ensancharla)."),
    ("Não foi possível guardar a biblioteca: {e}", "Could not save the library: {e}",
     "No se pudo guardar la biblioteca: {e}"),
    ("Pare a gravação antes de trocar de macro.", "Stop recording before switching macros.",
     "Detenga la grabación antes de cambiar de macro."),
    ("Macro selecionada: {name}", "Selected macro: {name}", "Macro seleccionada: {name}"),
    ("Pare a gravação antes de criar outra macro.", "Stop recording before creating another macro.",
     "Detenga la grabación antes de crear otra macro."),
    ("«{name}» criada. Carregue em F8 para gravar.", "“{name}” created. Press F8 to record.",
     "«{name}» creada. Pulse F8 para grabar."),
    ("Pare a gravação antes de duplicar.", "Stop recording before duplicating.",
     "Detenga la grabación antes de duplicar."),
    (" (cópia)", " (copy)", " (copia)"),
    ("Macro duplicada (sem botão de ativação).", "Macro duplicated (without activation button).",
     "Macro duplicada (sin botón de activación)."),
    ("Pare a gravação antes de apagar.", "Stop recording before deleting.",
     "Detenga la grabación antes de borrar."),
    ("Apagar macro", "Delete macro", "Borrar macro"),
    ("Apagar a macro «{name}»?", "Delete the macro “{name}”?", "¿Borrar la macro «{name}»?"),
    ("«{name}» apagada.", "“{name}” deleted.", "«{name}» borrada."),
    ("Nome alterado.", "Name changed.", "Nombre cambiado."),
    ("Prima uma tecla ou botão do rato…", "Press a key or mouse button…",
     "Pulse una tecla o botón del ratón…"),
    ("Prima a tecla ou o botão do rato (também os laterais). Esc cancela.",
     "Press the key or mouse button (side buttons too). Esc cancels.",
     "Pulse la tecla o el botón del ratón (también los laterales). Esc cancela."),
    ("Definição cancelada.", "Setting cancelled.", "Definición cancelada."),
    ("F8, F9 e F10 estão reservadas ao programa. Escolha outro botão.",
     "F8, F9 and F10 are reserved by the program. Choose another button.",
     "F8, F9 y F10 están reservadas al programa. Elija otro botón."),
    ("{label} → «{name}».", "{label} → “{name}”.", "{label} → «{name}»."),
    (" (Retirado de «{taken}».)", " (Removed from “{taken}”.)", " (Retirado de «{taken}».)"),
    ("Botão de ativação removido.", "Activation button removed.", "Botón de activación eliminado."),
    ("Botões de ativação ligados.", "Activation buttons on.", "Botones de activación activados."),
    ("Botões de ativação desligados.", "Activation buttons off.", "Botones de activación desactivados."),
    # ficheiros
    ("Exportar macro", "Export macro", "Exportar macro"),
    ("Não há nada para exportar. Grave uma macro primeiro (F8).",
     "There is nothing to export. Record a macro first (F8).",
     "No hay nada que exportar. Grabe primero una macro (F8)."),
    ("minha_macro", "my_macro", "mi_macro"),
    ("Exportar macro como…", "Export macro as…", "Exportar macro como…"),
    ("Macro (*.json)", "Macro (*.json)", "Macro (*.json)"),
    ("Todos os ficheiros", "All files", "Todos los archivos"),
    ("Exportado: {p}", "Exported: {p}", "Exportado: {p}"),
    ("Macro exportada com sucesso:\n{p}", "Macro exported successfully:\n{p}",
     "Macro exportada con éxito:\n{p}"),
    ("Erro ao exportar", "Export error", "Error al exportar"),
    ("Pare a gravação antes de importar.", "Stop recording before importing.",
     "Detenga la grabación antes de importar."),
    ("Importar uma macro guardada…", "Import a saved macro…", "Importar una macro guardada…"),
    ("Este ficheiro não é uma macro válida.", "This file is not a valid macro.",
     "Este archivo no es una macro válida."),
    ("Importada como «{name}»: {n} eventos.", "Imported as “{name}”: {n} events.",
     "Importada como «{name}»: {n} eventos."),
    ("Erro ao importar", "Import error", "Error al importar"),
    ("Macro limpa.", "Macro cleared.", "Macro limpiada."),
]
_TR = {pt: {"en": en, "es": es} for pt, en, es in _TABLE}


_HK_MAP = {}     # {"F8": "Ctrl+F8", ...} quando o utilizador muda os atalhos
_HK_RE = re.compile(r"(?<![A-Za-z0-9])F(?:8|9|10)(?![0-9])")


def T(pt, **kw):
    """Traduz um texto (a chave é o texto em português) para o idioma atual."""
    s = pt if LANG == "pt" else _TR.get(pt, {}).get(LANG, pt)
    s = s.format(**kw) if kw else s
    if _HK_MAP:
        s = _HK_RE.sub(lambda m: _HK_MAP.get(m.group(), m.group()), s)
    return s


# Filled in (and refreshed on every language change) by _i18n_constants(); declared here so that
# static analysis tools know these module-level names exist.
MODES = TYPES = ACTIONS = BTN_LABELS = []
BTN_FROM_LABEL = BTN_TO_LABEL = BTN_TO_PT = {}
TRIG_MODES = TRIG_MODES_SHORT = MOUSE_TRIG_LABELS = MOUSE_TRIG_SHORT = {}


def _i18n_constants():
    """Listas e dicionários que aparecem no ecrã (recalculados quando o idioma muda)."""
    g = globals()
    g["MODES"] = [T("Rato e teclado"), T("Só rato"), T("Só teclado")]
    g["TYPES"] = [T("Clique do rato"), T("Tecla"), T("Mover rato"), T("Scroll"), T("Esperar"),
                  T("Escrever texto"), T("Mover rato (relativo)")]
    g["ACTIONS"] = [T("Premir"), T("Soltar"), T("Premir e soltar")]
    g["BTN_LABELS"] = [T("Esquerdo"), T("Direito"), T("Meio"), T("Lateral 1 (recuar)"),
                       T("Lateral 2 (avançar)")]
    names = ("left", "right", "middle", "x1", "x2")
    g["BTN_FROM_LABEL"] = dict(zip(g["BTN_LABELS"], names))
    g["BTN_TO_LABEL"] = {v: k for k, v in g["BTN_FROM_LABEL"].items()}
    g["BTN_TO_PT"] = dict(zip(names, (T("esquerdo"), T("direito"), T("do meio"),
                                      T("lateral 1"), T("lateral 2"))))
    g["TRIG_MODES"] = {"once": T("Executar uma vez"), "hold": T("Repetir enquanto premido"),
                       "toggle": T("Ligar / desligar (repete sem parar)")}
    g["TRIG_MODES_SHORT"] = {"once": T("Uma vez"), "hold": T("Enquanto premido"),
                             "toggle": T("Ligar/desligar")}
    g["MOUSE_TRIG_LABELS"] = dict(zip(names, (
        T("Rato: botão esquerdo"), T("Rato: botão direito"), T("Rato: botão do meio"),
        T("Rato: lateral 1 (recuar)"), T("Rato: lateral 2 (avançar)"))))
    g["MOUSE_TRIG_SHORT"] = dict(zip(names, (
        T("Rato esquerdo"), T("Rato direito"), T("Rato meio"), T("Lateral 1"), T("Lateral 2"))))


def _read_settings():
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def get_setting(key, default=None):
    return _read_settings().get(key, default)


def set_setting(key, value):
    d = _read_settings()
    d[key] = value
    try:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as fh:
            json.dump(d, fh)
    except OSError:
        pass


def load_language():
    code = get_setting("language")
    return code if code in LANG_NAMES else "en"


def set_language(code, save=True):
    global LANG
    LANG = code if code in LANG_NAMES else "en"
    _i18n_constants()
    if save:
        set_setting("language", LANG)


# ---------- Sistema: arranque com o Windows, administrador, instância única ----------
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "MacroRecorder"
_INSTANCE = None


def launch_command(extra=""):
    """Comando que volta a abrir esta aplicação (exe instalado ou script Python)."""
    if getattr(sys, "frozen", False):
        cmd = f'"{sys.executable}"'
    else:
        exe = sys.executable
        if exe.lower().endswith("python.exe"):
            exe = exe[:-10] + "pythonw.exe"          # sem janela de consola
        cmd = f'"{exe}" "{os.path.abspath(__file__)}"'
    return (cmd + " " + extra).strip()


def autostart_enabled():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
        return True
    except Exception:
        return False


def set_autostart(flag):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if flag:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, launch_command("--minimized"))
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except FileNotFoundError:
                pass


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


_U32 = None


def _u32():
    """user32 com os tipos declarados (None fora do Windows)."""
    global _U32
    if _U32 is None:
        import ctypes.wintypes as wt
        u = ctypes.windll.user32
        u.GetForegroundWindow.restype = wt.HWND
        u.WindowFromPoint.restype = wt.HWND
        u.GetAncestor.restype = wt.HWND
        u.GetAncestor.argtypes = [wt.HWND, wt.UINT]
        u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
        u.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
        u.IsWindowVisible.argtypes = [wt.HWND]
        u.IsIconic.argtypes = [wt.HWND]
        u.GetWindowTextLengthW.argtypes = [wt.HWND]
        u.IsWindow.argtypes = [wt.HWND]
        u.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
        u.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
        u.ChildWindowFromPointEx.restype = wt.HWND
        u.ChildWindowFromPointEx.argtypes = [wt.HWND, wt.POINT, wt.UINT]
        u.MapWindowPoints.argtypes = [wt.HWND, wt.HWND, ctypes.POINTER(wt.POINT), wt.UINT]
        u.VkKeyScanW.argtypes = [wt.WCHAR]
        u.MapVirtualKeyW.argtypes = [wt.UINT, wt.UINT]
        _U32 = (u, wt)
    return _U32


def window_info(hwnd):
    """(executável em minúsculas, (esq, topo, dir, baixo), pid) de uma janela, ou None."""
    if not hwnd:
        return None
    u, wt = _u32()
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = wt.HANDLE
    pid = wt.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = k.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    buf, size = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
    ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
    k.CloseHandle(h)
    if not ok:
        return None
    r = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    return os.path.basename(buf.value).lower(), (r.left, r.top, r.right, r.bottom), pid.value


def fg_window_info():
    try:
        return window_info(_u32()[0].GetForegroundWindow())
    except Exception:
        return None


def window_info_at(x, y):
    """Janela (de topo) que está debaixo do ponto (x, y) do ecrã."""
    try:
        u, wt = _u32()
        hwnd = u.WindowFromPoint(wt.POINT(int(x), int(y)))
        return window_info(u.GetAncestor(hwnd, 2) or hwnd)       # GA_ROOT
    except Exception:
        return None


def foreground_exe():
    info = fg_window_info()
    return info[0] if info else ""


def find_window_rect(exe):
    """Posição da janela principal de uma aplicação (a que está em foco, ou a maior visível)."""
    info = fg_window_info()
    if info and info[0] == exe:
        return info[1]
    try:
        u, wt = _u32()
        found = []

        def cb(hwnd, _lp):
            if u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd) and u.GetWindowTextLengthW(hwnd):
                i = window_info(hwnd)
                if i and i[0] == exe:
                    found.append(i[1])
            return True
        proto = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        u.EnumWindows(proto(cb), 0)
        if found:
            return max(found, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
    except Exception:
        pass
    return None


def _input_types():
    """Estruturas do SendInput (criadas uma só vez)."""
    if not hasattr(_input_types, "cls"):
        import ctypes.wintypes as wt

        class MOUSEINPUT(ctypes.Structure):
            _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                        ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                        ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

        class _U(ctypes.Union):
            _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]

        class INPUT(ctypes.Structure):
            _anonymous_ = ("u",)
            _fields_ = [("type", wt.DWORD), ("u", _U)]
        _input_types.cls = (MOUSEINPUT, KEYBDINPUT, _U, INPUT)
    return _input_types.cls


def send_rel_move(dx, dy):
    """Movimento RELATIVO real do rato (SendInput sem coordenadas absolutas): é o que os jogos 3D leem.
    Devolve False se não for possível (fora do Windows)."""
    try:
        MOUSEINPUT, _K, _U, INPUT = _input_types()
        inp = INPUT(type=0, u=_U(mi=MOUSEINPUT(int(dx), int(dy), 0, 0x0001, 0, 0)))   # MOUSEEVENTF_MOVE
        return ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) == 1
    except Exception:
        return False


def send_key_scan(vk, ext, up):
    """Tecla enviada como SCANCODE de hardware (é o que os jogos leem; os carateres Unicode não chegam lá)."""
    try:
        _M, KEYBDINPUT, _U, INPUT = _input_types()
        scan = ctypes.windll.user32.MapVirtualKeyW(int(vk), 0)          # MAPVK_VK_TO_VSC
        if not scan:
            return False
        flags = 0x0008 | (0x0001 if ext else 0) | (0x0002 if up else 0)  # SCANCODE | EXTENDEDKEY | KEYUP
        inp = INPUT(type=1, u=_U(ki=KEYBDINPUT(0, scan, flags, 0, 0)))
        return ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) == 1
    except Exception:
        return False


class Win32Api:
    """As chamadas ao Windows de que o modo «segundo plano» precisa (isoladas para se poderem testar)."""

    def find_hwnd(self, exe):
        """Janela principal de uma aplicação: a que está em foco ou, senão, a maior visível."""
        try:
            u, wt = _u32()
            fg = u.GetForegroundWindow()
            info = window_info(fg)
            if info and info[0] == exe:
                return fg
            found = []

            def cb(hwnd, _lp):
                if u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd) and u.GetWindowTextLengthW(hwnd):
                    i = window_info(hwnd)
                    if i and i[0] == exe:
                        found.append((hwnd, (i[1][2] - i[1][0]) * (i[1][3] - i[1][1])))
                return True
            u.EnumWindows(ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
            return max(found, key=lambda f: f[1])[0] if found else None
        except Exception:
            return None

    def is_window(self, hwnd):
        try:
            return bool(_u32()[0].IsWindow(hwnd))
        except Exception:
            return False

    def window_rect(self, hwnd):
        u, wt = _u32()
        r = wt.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))
        return (r.left, r.top, r.right, r.bottom)

    def client_origin(self, hwnd):
        """Posição, no ecrã, do canto superior esquerdo da área útil da janela."""
        u, wt = _u32()
        pt = wt.POINT(0, 0)
        u.ClientToScreen(hwnd, ctypes.byref(pt))
        return (pt.x, pt.y)

    def deepest_child(self, hwnd, cx, cy):
        """Controlo mais interior no ponto (cx, cy) da área útil; devolve (hwnd, x, y) nesse controlo."""
        u, wt = _u32()
        for _ in range(12):
            pt = wt.POINT(int(cx), int(cy))
            child = u.ChildWindowFromPointEx(hwnd, pt, 0x7)   # ignora invisíveis, desativados, transparentes
            if not child or child == hwnd:
                break
            u.MapWindowPoints(hwnd, child, ctypes.byref(pt), 1)
            hwnd, cx, cy = child, pt.x, pt.y
        return hwnd, cx, cy

    def focus_hwnd(self, hwnd):
        """Controlo que tem o foco do teclado dentro dessa janela (mesmo que ela não esteja em foco)."""
        try:
            u, wt = _u32()

            class GUITHREADINFO(ctypes.Structure):
                _fields_ = [("cbSize", wt.DWORD), ("flags", wt.DWORD), ("hwndActive", wt.HWND),
                            ("hwndFocus", wt.HWND), ("hwndCapture", wt.HWND),
                            ("hwndMenuOwner", wt.HWND), ("hwndMoveSize", wt.HWND),
                            ("hwndCaret", wt.HWND), ("rcCaret", wt.RECT)]
            info = GUITHREADINFO()
            info.cbSize = ctypes.sizeof(GUITHREADINFO)
            tid = u.GetWindowThreadProcessId(hwnd, None)
            if u.GetGUIThreadInfo(tid, ctypes.byref(info)) and info.hwndFocus:
                return info.hwndFocus
        except Exception:
            pass
        return hwnd

    def post(self, hwnd, msg, wparam, lparam):
        try:
            return bool(_u32()[0].PostMessageW(hwnd, msg, wparam, lparam))
        except Exception:
            return False

    def vk_for_char(self, ch):
        try:
            r = _u32()[0].VkKeyScanW(ch)
            return r & 0xFF if r != -1 else 0
        except Exception:
            return 0

    def scan(self, vk):
        try:
            return _u32()[0].MapVirtualKeyW(vk, 0)
        except Exception:
            return 0


# Mensagens do Windows usadas no modo «segundo plano»
WM_MOUSEMOVE, WM_KEYDOWN, WM_KEYUP, WM_CHAR = 0x200, 0x100, 0x101, 0x102
WM_MOUSEWHEEL, WM_MOUSEHWHEEL = 0x20A, 0x20E
BG_BUTTONS = {"left": (0x201, 0x202, 0x1, 0), "right": (0x204, 0x205, 0x2, 0),
              "middle": (0x207, 0x208, 0x10, 0), "x1": (0x20B, 0x20C, 0x20, 1),
              "x2": (0x20B, 0x20C, 0x40, 2)}            # (premir, soltar, MK_*, XBUTTON)
BG_KEYS = {"enter": (0x0D, 0, "\r"), "tab": (0x09, 0, "\t"), "space": (0x20, 0, " "),
           "backspace": (0x08, 0, "\b"), "esc": (0x1B, 0, None), "delete": (0x2E, 1, None),
           "insert": (0x2D, 1, None), "home": (0x24, 1, None), "end": (0x23, 1, None),
           "page_up": (0x21, 1, None), "page_down": (0x22, 1, None), "left": (0x25, 1, None),
           "up": (0x26, 1, None), "right": (0x27, 1, None), "down": (0x28, 1, None),
           "caps_lock": (0x14, 0, None), **{f"f{i}": (0x6F + i, 0, None) for i in range(1, 13)}}


HW_KEYS = {k: (v[0], v[1]) for k, v in BG_KEYS.items()}
HW_KEYS.update({"shift": (0xA0, 0), "shift_l": (0xA0, 0), "shift_r": (0xA1, 0),
                "ctrl": (0xA2, 0), "ctrl_l": (0xA2, 0), "ctrl_r": (0xA3, 1),
                "alt": (0xA4, 0), "alt_l": (0xA4, 0), "alt_r": (0xA5, 1), "alt_gr": (0xA5, 1),
                "cmd": (0x5B, 1), "cmd_l": (0x5B, 1), "cmd_r": (0x5C, 1), "menu": (0x5D, 1),
                "print_screen": (0x2C, 1), "num_lock": (0x90, 1), "scroll_lock": (0x91, 0),
                "pause": (0x13, 0)})


def char_vk(ch):
    """Código de tecla virtual de um carácter, segundo a disposição de teclado atual."""
    try:
        r = ctypes.windll.user32.VkKeyScanW(ch)
        if r != -1:
            return r & 0xFF
    except Exception:
        pass
    return ord(ch.upper()) if ch.isalnum() and ord(ch) < 128 else 0


def hw_key_info(stored):
    """(código virtual, tecla estendida) de uma tecla gravada, ou None se não for possível."""
    k = str_to_key(stored)
    if isinstance(k, keyboard.Key):
        return HW_KEYS.get(k.name)
    ch = k if isinstance(k, str) else getattr(k, "char", None)
    vk = char_vk(ch) if ch else (getattr(k, "vk", None) or 0)
    return (vk, 0) if vk else None


class BackgroundSender:
    """Envia as ações de uma macro diretamente a uma janela, sem usar o rato nem o teclado reais."""

    def __init__(self, api, exe, origin):
        self.api, self.exe, self.origin = api, exe, origin
        self.hwnd = None
        self.rect = self.cor = (0, 0)
        self.coff = (0, 0)           # espessura da moldura (janela -> área útil)
        self.buttons = {}            # botões do rato «premidos»: nome -> (hwnd, x, y)
        self.keys = set()            # teclas «premidas»: (vk, estendida)
        self.mods = set()

    def prepare(self, needs_mouse):
        """None se está tudo bem; senão "window" (janela não encontrada) ou "origin" (sem referência)."""
        self.hwnd = self.api.find_hwnd(self.exe)
        if not self.hwnd:
            return "window"
        if needs_mouse and not self.origin:
            return "origin"
        self.rect = self.api.window_rect(self.hwnd)
        self.cor = self.api.client_origin(self.hwnd)
        self.coff = (self.cor[0] - self.rect[0], self.cor[1] - self.rect[1])
        return None

    def alive(self):
        return self.api.is_window(self.hwnd)

    @staticmethod
    def xy(x, y):
        return ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)

    def _mk(self):
        return sum(BG_BUTTONS[b][2] for b in self.buttons)

    def _target(self, x, y):
        """Posição gravada (no ecrã) -> controlo e coordenadas locais, relativas à janela de referência."""
        cx = x - self.origin["x"] - self.coff[0]
        cy = y - self.origin["y"] - self.coff[1]
        return self.api.deepest_child(self.hwnd, cx, cy) + (cx, cy)

    def event(self, ev):
        t = ev["type"]
        if t in ("move", "click", "scroll"):
            if not self.origin:
                return
            h, px, py, cx, cy = self._target(ev["x"], ev["y"])
            lp = self.xy(px, py)
            if t == "move":
                self.api.post(h, WM_MOUSEMOVE, self._mk(), lp)
            elif t == "click":
                down, up, mk, xb = BG_BUTTONS.get(ev["button"], BG_BUTTONS["left"])
                name = ev["button"] if ev["button"] in BG_BUTTONS else "left"
                if ev["pressed"]:
                    self.api.post(h, WM_MOUSEMOVE, self._mk(), lp)
                    self.buttons[name] = (h, px, py)
                    self.api.post(h, down, self._mk() | (xb << 16), lp)
                else:
                    self.buttons.pop(name, None)
                    self.api.post(h, up, self._mk() | (xb << 16), lp)
            else:
                sx, sy = cx + self.cor[0], cy + self.cor[1]       # a roda usa coordenadas do ecrã
                for amount, msg in ((ev.get("dy", 0), WM_MOUSEWHEEL), (ev.get("dx", 0), WM_MOUSEHWHEEL)):
                    if amount:
                        self.api.post(h, msg, ((int(amount * 120) & 0xFFFF) << 16) | self._mk(),
                                      self.xy(sx, sy))
        elif t == "key":
            self._key(ev["key"], ev["pressed"])

    def _key(self, stored, pressed):
        k = str_to_key(stored)
        name = k.name if isinstance(k, keyboard.Key) else None
        mod = MOD_NAMES.get(name) if name else None
        if mod:                         # modificadores não podem ser simulados em segundo plano
            (self.mods.add if pressed else self.mods.discard)(mod)
            return
        char = None
        if name:
            if name not in BG_KEYS:
                return
            vk, ext, char = BG_KEYS[name]
        else:
            ch = k if isinstance(k, str) else getattr(k, "char", None)
            vk = self.api.vk_for_char(ch) if ch else (getattr(k, "vk", None) or 0)
            if not vk and ch and ch.isalnum():
                vk = ord(ch.upper())
            ext = 0
            char = ch if ch and ch.isprintable() else None
            if not vk:
                return
        scan = self.api.scan(vk)
        down = 1 | (scan << 16) | (ext << 24)
        target = self.api.focus_hwnd(self.hwnd)
        if pressed:
            self.api.post(target, WM_KEYDOWN, vk, down)
            if char and not (self.mods & {"ctrl", "alt", "cmd"}):
                self.api.post(target, WM_CHAR, ord(char), down)
            self.keys.add((vk, ext))
        else:
            self.api.post(target, WM_KEYUP, vk, down | (1 << 30) | (1 << 31))
            self.keys.discard((vk, ext))

    def char(self, ch):
        self.api.post(self.api.focus_hwnd(self.hwnd), WM_CHAR, ord("\r" if ch == "\n" else ch), 1)

    def finish(self):
        """Solta o que ficou «premido» (ao parar a macro a meio)."""
        for name, (h, px, py) in list(self.buttons.items()):
            self.api.post(h, BG_BUTTONS[name][1], 0, self.xy(px, py))
        self.buttons.clear()
        target = self.api.focus_hwnd(self.hwnd) if self.keys else None
        for vk, ext in list(self.keys):
            self.api.post(target, WM_KEYUP, vk, 1 | (ext << 24) | (1 << 30) | (1 << 31))
        self.keys.clear()


def acquire_single_instance():
    """True se esta é a única instância (evita dois programas a disparar as mesmas macros)."""
    global _INSTANCE
    try:
        _INSTANCE = ctypes.windll.kernel32.CreateMutexW(None, False, "MacroRecorder.SingleInstance")
        return ctypes.windll.kernel32.GetLastError() != 183      # ERROR_ALREADY_EXISTS
    except Exception:
        return True


def release_single_instance():
    global _INSTANCE
    try:
        if _INSTANCE:
            ctypes.windll.kernel32.CloseHandle(_INSTANCE)
    except Exception:
        pass
    _INSTANCE = None


# Constantes internas (nunca mudam com o idioma)
TYPE_KEYS = ("click", "key", "move", "scroll", "wait", "text", "rel")
ACTION_KEYS = ("press", "release", "both")
KEY_ALIASES = {"escape": "esc", "return": "enter", "control": "ctrl", "windows": "cmd",
               "win": "cmd", "espaço": "space", "espaco": "space", "espacio": "space",
               "apagar": "backspace", "borrar": "backspace", "pageup": "page_up",
               "pagedown": "page_down", "maiusculas": "shift", "mayusculas": "shift"}
set_language(load_language(), save=False)


def fmt(t):
    m = int(t // 60)
    return f"{m:02d}:{t - 60 * m:04.1f}"


def round_rect(c, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


def key_to_str(k):
    if isinstance(k, keyboard.KeyCode):
        return k.char if k.char else f"vk:{k.vk}"
    return f"Key.{k.name}"


def str_to_key(s):
    if s.startswith("Key."):
        return getattr(keyboard.Key, s[4:])
    if s.startswith("vk:"):
        return keyboard.KeyCode.from_vk(int(s[3:]))
    return s


def key_name(stored):
    return stored[4:] if stored.startswith("Key.") else stored


def key_label(stored):
    n = key_name(stored)
    return n.upper() if len(n) == 1 else n.replace("_", " ").capitalize()


def parse_key_text(txt):
    """Texto escrito pelo utilizador -> forma guardada na macro."""
    txt = txt.strip()
    if not txt:
        raise ValueError(T("Indique a tecla (ou use o botão Capturar)."))
    if len(txt) == 1:
        return txt
    low = txt.lower().replace(" ", "_")
    if low.startswith("vk:"):
        int(low[3:])
        return low
    low = KEY_ALIASES.get(low, low)
    if low.startswith("key."):
        low = low[4:]
    if not hasattr(keyboard.Key, low):
        raise ValueError(T("Tecla desconhecida: «{txt}». Exemplos: a, enter, space, ctrl, "
                           "shift, tab, esc, f5, up, down.", txt=txt))
    return f"Key.{low}"


def key_id(k):
    """Identificador normalizado de uma tecla (para comparar teclas sem depender de Shift)."""
    if isinstance(k, str):
        return k.lower() if len(k) == 1 else k
    if isinstance(k, keyboard.KeyCode):
        if k.char and k.char.isprintable():
            return k.char.lower()
        if k.vk is not None and (48 <= k.vk <= 57 or 65 <= k.vk <= 90):
            return chr(k.vk).lower()      # Ctrl+X envia um carácter de controlo: usa o código
        return f"vk:{k.vk}"
    return f"Key.{k.name}"


MOD_NAMES = {"ctrl": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl", "alt": "alt", "alt_l": "alt",
             "alt_r": "alt", "alt_gr": "alt", "shift": "shift", "shift_l": "shift",
             "shift_r": "shift", "cmd": "cmd", "cmd_l": "cmd", "cmd_r": "cmd"}
MOD_ORDER = ("ctrl", "alt", "shift", "cmd")
MOD_LABEL = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "cmd": "Win"}


def mod_of(k):
    """'ctrl' / 'alt' / 'shift' / 'cmd' se a tecla for um modificador, senão None."""
    if isinstance(k, keyboard.Key):
        return MOD_NAMES.get(k.name)
    return None


def tid_prefix(mods, exclude=None):
    parts = [m for m in MOD_ORDER if m in mods and m != exclude]
    return "+".join(parts) + "+" if parts else ""


def split_tid(tid):
    """'ctrl+shift+key:x' -> (['ctrl', 'shift'], 'key', 'x')."""
    head, _, ident = tid.partition(":")
    parts = head.split("+")
    return parts[:-1], parts[-1], ident


def trigger_label(tid):
    """Texto legível de um botão de ativação ('key:x', 'ctrl+key:x', 'mouse:x1', ...)."""
    if not tid:
        return T("Sem botão de ativação")
    mods, kind, ident = split_tid(tid)
    if mods:
        return " + ".join([MOD_LABEL[m] for m in mods] + [_main_label(kind, ident)])
    if kind == "mouse":
        return MOUSE_TRIG_LABELS.get(ident, T("Rato: {x}", x=ident))
    if ident.startswith("vk:"):
        return T("Tecla (código {n})", n=ident[3:])
    return T("Tecla {k}", k=key_label(ident))


def _main_label(kind, ident):
    if kind == "mouse":
        return MOUSE_TRIG_SHORT.get(ident, ident)
    return "#" + ident[3:] if ident.startswith("vk:") else key_label(ident)


def trigger_short(tid):
    if not tid:
        return "—"
    mods, kind, ident = split_tid(tid)
    if mods:
        return "+".join([MOD_LABEL[m] for m in mods] + [_main_label(kind, ident)])
    if kind == "mouse":
        return MOUSE_TRIG_SHORT.get(ident, ident)
    return T("Tecla {k}", k=ident if ident.startswith("vk:") else key_label(ident))


def hotkey_label(tid):
    """Etiqueta curta de um atalho global: F8, Ctrl+F9, ..."""
    mods, _kind, ident = split_tid(tid)
    return "+".join([MOD_LABEL[m] for m in mods] + [_main_label("key", ident)])


def valid_hotkey(tid):
    return isinstance(tid, str) and split_tid(tid)[1] == "key" and ":" in tid


def load_hotkeys():
    saved = get_setting("hotkeys", {})
    hk = dict(DEFAULT_HOTKEYS)
    if isinstance(saved, dict):
        for k in hk:
            if valid_hotkey(saved.get(k)):
                hk[k] = saved[k]
    if len(set(hk.values())) < 3:          # repetidos: volta às predefinições
        hk = dict(DEFAULT_HOTKEYS)
    return hk


def apply_hotkeys(hk):
    """Atualiza os textos «F8/F9/F10» do programa para os atalhos escolhidos."""
    _HK_MAP.clear()
    for default_key, action in (("F8", "rec"), ("F9", "play"), ("F10", "stop")):
        label = hotkey_label(hk[action])
        if label != default_key:
            _HK_MAP[default_key] = label


def app_dir():
    base = sys.executable if getattr(sys, "frozen", False) else __file__
    return os.path.dirname(os.path.abspath(base))


def data_dir():
    """Pasta onde ficam as macros do utilizador (sempre com permissão de escrita)."""
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "MacroRecorder")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        d = app_dir()
    return d


LIB_FILE = os.path.join(data_dir(), "macros_library.json")


def _clamp_num(v, default, lo, hi):
    try:
        return max(lo, min(hi, float(str(v).replace(",", "."))))
    except (TypeError, ValueError):
        return default


def clean_opts(d):
    """Opções de reprodução de uma macro (valores inválidos voltam ao predefinido)."""
    return {"speed": _clamp_num(d.get("speed"), 1.0, 0.05, 100),
            "gap": _clamp_num(d.get("gap"), 0.0, 0.0, 3600),
            "jitter": _clamp_num(d.get("jitter"), 0.0, 0.0, 100),
            "loops": int(_clamp_num(d.get("loops"), 1, 1, 10_000_000)),
            "infinite": bool(d.get("infinite", True)),
            "relmouse": bool(d.get("relmouse", False)),
            "hwkeys": bool(d.get("hwkeys", True))}


def clean_place(d):
    """Aplicação-alvo e janela de referência de uma macro."""
    o = d.get("origin")
    if not (isinstance(o, dict) and isinstance(o.get("app"), str)
            and isinstance(o.get("x"), (int, float)) and isinstance(o.get("y"), (int, float))):
        o = None
    return {"app": str(d.get("app") or "").strip().lower(),
            "relative": bool(d.get("relative", False)),
            "background": bool(d.get("background", False)),
            "origin": {"app": o["app"], "x": int(o["x"]), "y": int(o["y"])} if o else None}


def new_macro(name, events=None, trigger=None, mode="once"):
    return {"id": uuid.uuid4().hex[:8], "name": name, "events": events or [],
            "trigger": trigger, "mode": mode, **clean_opts({}), **clean_place({})}


def dur(e):
    """Tempo extra que um evento ocupa antes do seguinte (só o «esperar»)."""
    return float(e.get("secs", 0.0)) if e.get("type") == "wait" else 0.0


class Run:
    """Uma reprodução em curso (cada macro pode ter a sua, em simultâneo)."""

    def __init__(self, macro, source):
        self.id, self.name, self.source = macro["id"], macro["name"], source
        self.events = list(macro["events"])
        self.stop = threading.Event()
        self.idx = 0
        self.held_keys, self.held_btns = set(), set()
        self.off = (0, 0)       # deslocamento das posições (macros relativas à janela)
        self.rel = False        # movimento do rato relativo (jogos / apps 3D)
        self.hw = False         # teclas enviadas como scancodes de hardware
        self.held_hw = set()    # teclas de hardware premidas: (vk, estendida)
        self.last = None        # última posição (para calcular os deslocamentos)
        self.bg = None          # BackgroundSender, se a macro corre em segundo plano
        self.end_msg = None     # mensagem final, se a macro parou por um motivo especial
        self.paused = False
        self.t_pause = 0.0      # quando a pausa começou
        self.shift = 0.0        # tempo total em pausa (desloca o resto do calendário)


def describe(e):
    """(tipo, ação) de um evento, para mostrar na lista."""
    t = e["type"]
    if t == "click":
        arrow = "▼" if e["pressed"] else "▲"
        btn = BTN_TO_PT.get(e['button'], e['button'])
        return T("Rato"), f"{arrow} {T('Clique {btn}', btn=btn)}   ({e['x']}, {e['y']})"
    if t == "key":
        return T("Teclado"), f"{'▼' if e['pressed'] else '▲'} {key_label(e['key'])}"
    if t == "move":
        return T("Mover"), f"({e['x']}, {e['y']})"
    if t == "rel":
        return T("Mover"), f"Δ ({e.get('dx', 0)}, {e.get('dy', 0)})"
    if t == "wait":
        return T("Esperar"), f"{e.get('secs', 0):g} s"
    if t == "text":
        txt = e.get("text", "").replace("\n", "↵").replace("\t", "⇥")
        return T("Texto"), "“" + (txt if len(txt) <= 38 else txt[:37] + "…") + "”"
    return T("Scroll"), f"H {e['dx']}  V {e['dy']}   ({e['x']}, {e['y']})"


def default_dir():
    """Pasta inicial dos diálogos de abrir/guardar: Documentos, ou a pasta do utilizador."""
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    return docs if os.path.isdir(docs) else os.path.expanduser("~")


def dark_titlebar(root):
    """Barra de título escura no Windows 10/11."""
    try:
        root.update()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        val = ctypes.c_int(1)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val),
                                                       ctypes.sizeof(val))
    except Exception:
        pass


# ======================================================================
#  Componentes visuais reutilizáveis (tema Dark Premium vermelho)
# ======================================================================
def _rgb(c):
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def mix(c1, c2, t):
    """Mistura duas cores hexadecimais (t = 0 → c1, t = 1 → c2)."""
    t = max(0.0, min(1.0, t))
    a, b = _rgb(c1), _rgb(c2)
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _bg_of(w):
    try:
        return w.cget("bg")
    except Exception:
        return BG


def rr_gradient(c, x1, y1, x2, y2, r, top, bottom, tag):
    """Retângulo arredondado com gradiente vertical, desenhado linha a linha."""
    x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
    h = max(1, y2 - y1)
    for i in range(h + 1):
        d = min(i, h - i)
        inset = 0 if d >= r else r - (r * r - (r - d) ** 2) ** 0.5
        c.create_line(x1 + inset, y1 + i, x2 - inset, y1 + i,
                      fill=mix(top, bottom, i / h), tags=tag)


def draw_icon(c, name, cx, cy, s, color, tag="ic", w=1.7):
    """Ícones vetoriais simples, desenhados com primitivas do Canvas."""
    h = s / 2.0
    kw = dict(fill=color, width=w, capstyle="round", joinstyle="round", tags=tag)

    def line(*p):
        c.create_line(*p, **kw)

    def ring(r, x=cx, y=cy):
        c.create_oval(x - r, y - r, x + r, y + r, outline=color, width=w, tags=tag)

    def dot(r, x=cx, y=cy):
        c.create_oval(x - r, y - r, x + r, y + r, fill=color, outline=color, tags=tag)

    def poly(*p, filled=True):
        c.create_polygon(*p, fill=color if filled else "", outline=color, width=w,
                         joinstyle="round", tags=tag)

    if name == "record":
        ring(h)
        dot(h * .45)
    elif name == "play":
        poly(cx - h * .55, cy - h * .8, cx - h * .55, cy + h * .8, cx + h * .85, cy)
    elif name == "stop":
        c.create_rectangle(cx - h * .7, cy - h * .7, cx + h * .7, cy + h * .7,
                           fill=color, outline=color, tags=tag)
    elif name == "plus":
        line(cx - h * .8, cy, cx + h * .8, cy)
        line(cx, cy - h * .8, cx, cy + h * .8)
    elif name == "check":
        line(cx - h * .75, cy, cx - h * .2, cy + h * .55, cx + h * .8, cy - h * .55)
    elif name == "trash":
        line(cx - h * .8, cy - h * .55, cx + h * .8, cy - h * .55)
        line(cx - h * .3, cy - h * .55, cx - h * .3, cy - h * .85, cx + h * .3, cy - h * .85,
             cx + h * .3, cy - h * .55)
        line(cx - h * .6, cy - h * .55, cx - h * .5, cy + h * .85, cx + h * .5, cy + h * .85,
             cx + h * .6, cy - h * .55)
        line(cx - h * .15, cy - h * .2, cx - h * .15, cy + h * .5)
        line(cx + h * .15, cy - h * .2, cx + h * .15, cy + h * .5)
    elif name == "up":
        poly(cx - h * .8, cy + h * .55, cx + h * .8, cy + h * .55, cx, cy - h * .7)
    elif name == "down":
        poly(cx - h * .8, cy - h * .55, cx + h * .8, cy - h * .55, cx, cy + h * .7)
    elif name == "copy":
        c.create_rectangle(cx - h * .2, cy - h * .8, cx + h * .8, cy + h * .3,
                           outline=color, width=w, tags=tag)
        c.create_rectangle(cx - h * .8, cy - h * .3, cx + h * .2, cy + h * .8,
                           outline=color, width=w, tags=tag)
    elif name in ("export", "import"):
        if name == "export":
            line(cx, cy + h * .3, cx, cy - h * .85)
            line(cx - h * .45, cy - h * .4, cx, cy - h * .85, cx + h * .45, cy - h * .4)
        else:
            line(cx, cy - h * .85, cx, cy + h * .3)
            line(cx - h * .45, cy - h * .15, cx, cy + h * .3, cx + h * .45, cy - h * .15)
        line(cx - h * .8, cy + h * .1, cx - h * .8, cy + h * .85, cx + h * .8, cy + h * .85,
             cx + h * .8, cy + h * .1)
    elif name == "clear":
        line(cx + h * .85, cy - h * .85, cx - h * .05, cy + h * .05)
        poly(cx - h * .15, cy + h * .05, cx - h * .85, cy + h * .25, cx - h * .6, cy + h * .85,
             cx + h * .2, cy + h * .7, filled=False)
    elif name == "edit":
        line(cx + h * .75, cy - h * .75, cx - h * .55, cy + h * .55)
        line(cx - h * .85, cy + h * .85, cx - h * .55, cy + h * .55)
        line(cx - h * .1, cy + h * .9, cx + h * .85, cy + h * .9)
    elif name == "target":
        ring(h * .55)
        dot(h * .14)
        line(cx, cy - h, cx, cy - h * .7)
        line(cx, cy + h * .7, cx, cy + h)
        line(cx - h, cy, cx - h * .7, cy)
        line(cx + h * .7, cy, cx + h, cy)
    elif name == "gear":
        ring(h * .62)
        ring(h * .26)
        for i in range(8):
            a = i * math.pi / 4
            line(cx + math.cos(a) * h * .62, cy + math.sin(a) * h * .62,
                 cx + math.cos(a) * h, cy + math.sin(a) * h)
    elif name == "layers":
        line(cx, cy - h * .85, cx + h, cy - h * .3, cx, cy + h * .25, cx - h, cy - h * .3,
             cx, cy - h * .85)
        line(cx - h, cy + h * .05, cx, cy + h * .6, cx + h, cy + h * .05)
        line(cx - h, cy + h * .4, cx, cy + h * .95, cx + h, cy + h * .4)
    elif name in ("help", "info"):
        ring(h)
        c.create_text(cx, cy + 1, text="?" if name == "help" else "i", fill=color,
                      font=(FONT, max(8, int(s * .55)), "bold"), tags=tag)
    elif name == "mouse":
        round_rect(c, cx - h * .55, cy - h, cx + h * .55, cy + h, h * .5, fill="",
                   outline=color, width=w, tags=tag)
        line(cx, cy - h, cx, cy - h * .15)
    elif name == "keyboard":
        round_rect(c, cx - h, cy - h * .6, cx + h, cy + h * .6, h * .2, fill="",
                   outline=color, width=w, tags=tag)
        for fx in (-.55, 0, .55):
            dot(max(.8, h * .07), cx + fx * h, cy - h * .2)
        line(cx - h * .5, cy + h * .3, cx + h * .5, cy + h * .3)
    elif name == "clipboard":
        round_rect(c, cx - h * .7, cy - h * .8, cx + h * .7, cy + h, h * .2, fill="",
                   outline=color, width=w, tags=tag)
        line(cx - h * .3, cy - h * .8, cx - h * .3, cy - h * .98, cx + h * .3, cy - h * .98,
             cx + h * .3, cy - h * .8)
        line(cx - h * .35, cy, cx + h * .35, cy)
        line(cx - h * .35, cy + h * .45, cx + h * .35, cy + h * .45)
    elif name == "fullscreen":
        for sx in (-1, 1):
            for sy in (-1, 1):
                line(cx + sx * h, cy + sy * h * .35, cx + sx * h, cy + sy * h,
                     cx + sx * h * .35, cy + sy * h)
    elif name in ("undo", "redo"):
        sg = -1 if name == "undo" else 1      # undo aponta para a esquerda, redo para a direita
        line(cx - sg * h * .8, cy + h * .7, cx - sg * h * .8, cy - h * .1, cx - sg * h * .5,
             cy - h * .5, cx + sg * h * .1, cy - h * .5)
        line(cx - sg * h * .15, cy - h * .95, cx + sg * h * .35, cy - h * .5,
             cx - sg * h * .15, cy - h * .05)
    elif name == "cursor":
        poly(cx - h * .5, cy - h * .8, cx - h * .5, cy + h * .7, cx - h * .1, cy + h * .3,
             cx + h * .2, cy + h * .9, cx + h * .45, cy + h * .78, cx + h * .15, cy + h * .2,
             cx + h * .7, cy + h * .2, filled=False)


# Logótipo embutido (PNG em base64): o programa não precisa de ficheiros externos.
LOGO_ICON = (
    "iVBORw0KGgoAAAANSUhEUgAAAQAAAAEACAYAAABccqhmAAB5rklEQVR42u29ebwlVXUv/l17V53p3tsT8zw4ASoiOIOAirOCqI0Q"
    "BzAOSQzRGJOX5L0kwHsZzC8xw0tinmZwiIrSahxQQRQhigMRFRUUEQGZG5ruvuM5VXuv7++PvXdVndMN9MTY9e3PpS+3zz333Dq1"
    "1l7Dd30X0KJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYt"
    "WrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo"
    "0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aLF"
    "wwjSXoIWLTa1CwI4O9rH2ff8OAKAAaj3bEvSfKw0Pm/RosWDbOhnAeY8wBIw6cM8AKcuAXMWYB7sQ7iNAFrsFGC416V5Igug9/T4"
    "3YDpVwMrHwcs7+SD7oqOrJqh2WvKmF4m0rPG5iAHJDse6r1I6YWFUykUAEVLEVsUxNyC6NpZ5+6cJ+/6p8XFDTcCw0kj1Pq1UR7A"
    "CKF1AC0esQa/BjCr793YO3/Rxb6HoLt/N8937VH27mfZnstg9x9A9s9EdjVGBiLGZpCuBTOBGCNiCIBQ74mRhw494BxYKFB4QkNW"
    "YEQB74BRAc6OvLt7SXjXkHrLyPCWu+aXrv7/yvIX1wALaLy+6KwekHShdQAtHokGr5On6OHA1P/Mpw7arWMPXwV5XN9m++Uwj+ob"
    "u38mXJ6LdI2ItYDNCAuCMEYhcAqUCnVKlgRIoSfgFfSOKEl4L/BKKQk6L/QElUT4d8A5oVOy8CCURr1QSsfFJfJWhdngjKy/Q9w1"
    "N5TlVecsLt6+GWfA1gG0aNHAWYA5uw6bx074xwEzfzXTe8LeyJ+2QrKjuoondGgO6hMrugA61gLWAmLgBSAIkCAIFWBkQIU4koVA"
    "IEILQA3gAXgCTqEjTx16GFXAafi69wBAqhcdKVl6oiDEO2F4DI1TQKNxG4VRFfoRfTHn9ZZbh4vf2sji+n8rcd3VwHxyBGcDcs69"
    "pC2tA2jxSIecF095E4ytwom7YOa3F6YP383Yo5cJn5Zn9snLFAdPUQBHLDmPDdQlD2zITLYEo7POyJ2lkQVv7UahLADwYkQdVUvQ"
    "OSgIiCG7OTiwkGVdk+1prVlFZaaiEJFOLmaQQQSQkYJLHiyVWnrByJGFJz0BR1gqAIhRD4THhKhCQ1QhXgH1qsbTFyWw8e6iuOKn"
    "w+E3/xi4MToCE6MBtg6gxU4V2ks4fSt8utt91EG29+wZyEl9ynFTipWOCm90oyevG1F/PizLa9YTPx9C77gV/tYbgLvngPm/BJYA"
    "FFv7eg4Aeq8Glj0WmNk1z5dneb73HsgP61l5tAh27RjZq2PNNMBSREqShZIFCVIyA4IKqsKSoqWjjpSihPpgjBLahSK5EelS1QiN"
    "mzf40U/LpY++aX7+6hT97IhooHUALR7SJ33T6F8EdN/dXX70QHlSR/TZAh4gJqMnfjF0o8vXEd+6U4dXfQz45Rrg7i25+XXT7sCE"
    "/6k/NwDv49jtvRc4YNd+/7Bl1j5uKpODBmL2GYisyGEFMKUS3oOqgEKoBJ0jvEm5vog1kEwACMUYsXkGZgAGBbh4h/pz375h3Yd+"
    "CCzEaEBbB9DiEZPTPx6QUxpG/7fAiqd0pp+7HHhVpnhiTu154qcLcJdsUP32J+F+8s/A+nsw7sk+O88GcHaoGWBbwmjW5CA5G8Aa"
    "QO6p8LgaWP68LHvM/t3uM5dbe9Rymx3cMZml6ojCwgMQkIBAKNZALARWIMaG1x4SBqE1FGMFHSV7d8Nf8Y3R6M/PXFi4ioBsT4Gw"
    "dQAtHvTT/qyJ4ta7geWH2s7zlpnshR3I43OP9V70ivW+/Mp74b53PrC4GaM0jVObDxLjTs6KjgET/fzfBHZ5xqDzjF1s9xkrcvuY"
    "5bQrbaoxwGZGaI3YTMjcABKqkhAjEIFYEWY2nPgwwMwi5a7Ly6WzT5mb+5ypIxm2DqDFw8bwmzfsW4H8SGRPmTbmeTn1gB5kNhNc"
    "cb2Wl50ZC2ANgzeN739AiTNbGy3ESKH5Gvvn9LPDn9TtvegA03nacpjlFDEGsIZiRZiDpISUQwQwhpIZI7mARgSZBSSDmR4S/srR"
    "0h+dMD/7vm2NBFoH0OJBxcnAvvvAPmUP8LG7wRQZeOUl8Jd/JJBjJk/4h7TBb0HqIClnfymwcvWy3vOfYHun7Gbyx1kaQigm2D6F"
    "MAKIiGSZSMeIyUGKATIjkgkoOWRqkVJ8fXHhXScuzb6/4QTYOoAWD2V0HgfsvQrYf09gsBuyuxbhfjJh9HZNyKNVHlnDM0LUxJ4/"
    "yvHE50/P/PqBtvvsnkoXULEQQ0CMiBFIbmEyI9KJEYAIxQppQVULZBso819emDv9dcXi+VvbHWgdQIsHEjmAmR4wvQ/AFcC6Kxr5"
    "/HmAvQrgOTuwz/1wcARvAPZ5xarBm44wvROXqd3NQjJARCBihZmI5AbIoTACBpZx6kdQFTC9teTVa2YXXvIuDG8+eysIQ60DaPFA"
    "wADI4ocHMEr/ECfisKMZbg8XpBP7ScCKP57p/erT86lfWyHZqmCbkhnCCJgLCapCmr6RCI7Ae5eJnf4p+bdPXNzwO1vTHrTtvdni"
    "AYICKFG3+AQALgV46U48H38pwLMA8wlg6ceF+9FTc7PHXln+1A5NX4BMCAsqhOHkFxKiJEkRJVQJr4BXr11jDzlU9DNHer/uLMBs"
    "yXVtHUCLFg8RJ/BJYDQclVc+uWuftELsYeK1BMOYAxmmB4IfUFAZPtLUEemmxKwcmM7se93w4ktCZHGfDsC0l79Fiwcf54ThILMG"
    "uPPbc4t/tp7+BiPMqZ7qFeo1nPZe4TzDaCHBggjjhoSMvPMrxbzidcCUhFkJaR1AixYPEwig5wH2Lc5dftNo9MERaNQrvFd4Dzgf"
    "Rg4dgRICH07+MJ4IMaXqqO/Kx765N30kAKzZAvtuHUCLFg8hXBXKenLx4vz7Z4mfEuh4pXoiGTw9CaVCSYTwX+FIlKTPVPNdnD4D"
    "AFZvwc9rHUCLFg+xVACA+V/AHeud+3dSrPNKpwqvSk+lgiAJUuMfQkF4CVXWvrFPiU/X1gBatHi44ewYBXxjwX1kgbzFk11PpQfh"
    "gOrkd1Q6Kj2DmIkSMlQFve4DQExwJtI6gBYtHn5RgLwNC2sXBRf0jGTOqy9V6TVqjJFwFFEGalCQKaKMqNoB9v3A8uXLt4RNlbWX"
    "e8cjDYFEbw5M8Nd5L/Pnm6O9puGXNffyM1dPfN/ZmzlV0uey2Zfc4iEGISBXwnxxpZg3eZZCmPBVBgkzMjxG4ttHUgTwFphaVug0"
    "gA1n38eUYOsA7o93rkFlPec+/n1Lnk52AEvunPGfv4kj8PF/t0D04pFmZFsbnt/jspA1E751c0W4S+JjngO4+/hRKgA/vDT6xh5d"
    "ezNF9nBgAaVQJL5L0bYb75iA9KoZl9Dfkt+ndQA7+IYSgK8G+scDu+4GSK+Dwd0F5s4Abgmz3+BfA6uetOvgQO+lYEY7EuHIZvlw"
    "YbjxDbOjn6MWugQB/mc+9cR9emZfVTOSDDJyrrp7SoBexDs47wU6EinnnbhZKYuN1ozmZeSXBHrnCG6twP9gEaONoVakDDehAnCN"
    "yMNiQnrrkeunK92ArQzwNu/Yd/QhEk73hbU3YvoHBniZow4FsCSjp2HjQ4Lxgwxy5GJaB/DAh/4QAH+6cuofV9j8pMy5JQfsciWW"
    "XofCfxphA407aeX03+6ad16n0FmjmqmBKwrt/MTrmwD8PIb8agJDbPrITueTywv/2CVRJ14MxDpCSDFpdFSJzEPoBVJ4IwWlNyJk"
    "SEw7CBy7KGjEa9cOVWTRC0solgrRJUcuqWAJYPazsrjqD+fmPhaXV2yTyMTDIUWLDq//AqA/AnQDgCHg74pRkAE4swr2YLcsO9C5"
    "7oxqp0dmM3ne2dX7qaks61gyV9J0AdOh6XTIThc2t4aZALZjJLc0HQNmEJOLoc2gOTy7X52f/affAtbdxxy/AeCXID+aEnmZp1Ki"
    "VoiJb03TEaT/EmC5hVFj6wB2EM4DrAH8+TP9p++W2dd2vcIQqzaOyp9cWPgL4+nvPp7nRy7vdE8aODo636eqAphaGroff7AoPxNP"
    "JEVYU+VfMr38xQOvj107WpoXiI1uJk2LMoMgg4gR5JlIbkX6RgKMMcYaEyRlrIjABrEpa1GSTg2dhzhv3NApCifkvNGvPQ248MYQ"
    "sTzipsWSwR0H7PrHy1e965Cs9+KsPkkVpNhAuzVa0qpnRlrrQKtGjHfMlLbrRpp5gSEEShrQGQUt4YyPNRuNHzE/B4VYQWJW9eq7"
    "gP8vvpb7xKzKD7si8KBJBq9IqihjsoUgxBjA9WCXUu3nnNYB3P9YDfAUAI829h2DUru+dBsU0r2lKP/fe4CFvwZyAuWRnc6vLfNc"
    "7l05L6ClgTceslb5kQ8BQwI20jgVAHYnXu/KEQiKhDgvhYgqgIGwHgwVwoiBSjgdSCWVMCLhu8EgXq0kBSWEHjReaLwx6gxltJux"
    "j35ZZ/CkNcXiLY+0COCsOCV3KrD362aW//qhWeeUGZGVBrAAMyumC68GClGv8EooQU/QgCg9CYbuu6iSJDxCG85Dw+eg05BD0YFw"
    "kMjUAwG6JWBmEeYj5wDDs+8j3UpFX3Y7t2Kkqp4Nh0FovB0mnIAIsTTE0kIbATyAp78A/qLp3jF7CU7mqFw05PRdhb/+c6ofjVV/"
    "9/4uDlrl+SrOLxYwsDQCiOnODcu7f+SKNcljp3HOz3WmD+l5PX7elSNCjEdTwpYiQhhIdVPEAnHM/iYWyrBZVVAYiKHAQ9SR4i2N"
    "FTDfxWQzB3c7x6FY/KJ5BI3oxtNWnwisfPWy6Tc8Me+e3AOMhy4KpWPExF0/gXqrcdIuGjM8IYl6y7hARNIFr0oK0kjfKbb62SIM"
    "BptRTLE+M19Cqbgv55o6Oxy5jVQtABiNLUKmZ0Z9KhCkBewi9LbPALPYggiu5QHsoNMfgDyuk/3elLE9QEpLydarfvKcIE+dCcCn"
    "m/4bpyG7qNcSnsJS1ZTM73b6hTcA17NWcxEAeIzBq41zMyPQASLBnNMaGyPNtzfYd3QLsZnIxi1ShfNKkAKhiADWQLJcmFmotdCs"
    "L2awm+089fXALjEwlkeI8fMYYOUfL59541Oy6dcMYPoiNIbIgw4fOlQaJQ1JQ8KQMEoYT5jYYpPYqRWCEtpwFApEQVFACIFCJHTo"
    "wq6h6Bq0B3QMccXryvJH3ILuTuo03FEuzSr9PAHjk0OKHyHKCI5KQZqgJn7LmhBFmvtyMq0D2DGnv1401T1uF7EvdoUbGbI35/38"
    "teCHo925v5/Gbntaczq9d4QYH4a4zaIr/fXkRxqHuBjAnw70phSrN/hC41nTMGEJt5VIeHQM8ePXg9KM1PG7xk4Rq2iAcbwUYshM"
    "YHIjyHOR3IC+a8yBL8p6T2gcbQ97438psPJtMzNnHJn1XzOATAuYCaVroJkBMhNHbOEJekA9q2EbZUW9DdeN4UpqKryxLsKVSK2V"
    "EPo3TmrtATIEPxNt9z5t7+z47XfCjApyVAISDD9QfzX+nGj80NjCcdRfbul71zqAHXP641Gd7u90FTmdK3Kiu9H5C14F/Jjx9D8a"
    "g1dM55391WAkUDECNcZ051S//7fwlzZOBEMAvzWYOSGjPmGRHAnEROIHhBLEooJdxzc/WLzCgPHroTAg4U8qHtCEm5xaeQYqIaSx"
    "kFyAjgBmWsxuB3f6z3wEvD0iAPcCBqun+6c8tdM/dYqyXIRiIZ0MxoiIBWFBAhoMXEG4sFEshvyaqLfQWJypKu7RsdbGSMRngkJE"
    "Q52PAul4YOP10M82jXtLMISoAzUZf5z+g286oWjtGQAHc9WWPndbA9gRuX+vd8yupX9RWZQjUXY2qrqfge+ND9PTgd7eYt5sRiW9"
    "akgdBRTCrFN+8oIgkZUKQgSA3b2c7rw3gGio/oeDnqnwE58kvfVEFI2PPWKR5ABY56eMj2QqIcVDwmvQnw0a9Pm0QX+P3B4H4K9N"
    "ONAejsVAEYD7AP0/mum98qh8+pQBzFRYxAFrIAaiYQuPUsgQwJOBa9+onIhWjiCe/LEGwFSNZTD8cNILOdaSEyjAHtARyGW/Af6c"
    "W0juOjte991BC8Bq9V6zeu+aT2IB4yGjJfDHzSJiGwHcz6f/QTb/7Z5HDqcj47R7l/r/ehFwaTz9/enT/ZdOG/tUDkdDUTUkKB75"
    "xtLNXgv9DKrAPBT/Pt2ZeWwm8vyN6ooMYgiBiBmv6WkKPZuxXp0oSMpY45dTCBu20ADQGMpWf4fQV9SLeHVTJnvS+9B5NEP1XB6O"
    "xk8gf9d0/8XP7Ey/YZXYPQDGdilyAMZArAnqugAVqgpfkWpC1SWlUCENQCwMhhOfMdxKVz0EB+lNERBCCe8Su+F7Pg+Al2ylEtdK"
    "+CkB+lV0V0V+4UdFJ6AEug64+Uq4q+L9qa0DuL9z/17vmbtBX1aOyqGK2MIAdwIfqt8X2INs9mu9oYtHQ7hRLNmZg158CnBNQ8RR"
    "AOBxHbsa1OUFUKI2fQAipuKCBxvXaPGTC+5YDRxInQ0TYKxuMzFIiZjXxg9V8arOitntsEH3aY2T6OGU94OA+T9T3Wcf35l6wyrk"
    "exGAJXIjyIUmN8JMIFllyY3rAYQSXjLwZphNieE+WaVf6V81VWrHLxcFzEfAxhuh5wPAJVvYXUlFwOV5f4pi+i6IgQmq6CKUfQGK"
    "A9GBZAbmB+8AZhtbhNsU4P48/Q/OzG/3Su2W1DlLDtZTf34h8Ln4Brjze71jV9Icr+WogMBoHOKYo/KX4IeaPSQD+LOAwbTw1I1l"
    "oSbxROI9ZcjI80ixoMBIdVo1jL35GVPNINSmU0kqnmgpuBepW4QC6LQx2Z6m81wAH8bDqB2Yin7/s589/YXd6V/bTfKDAdKSHSvG"
    "WsAK1AhgJBD+qkKpJrNKOT21avklk/Mx3K/1eXUsBycAUwX/AoK+Aww8cPGvAtdyK2Y7qtkCyjJP5gSGgU4k0QmEv22IBqQLwdDI"
    "f8Vn3yKn3UYA23aTGQD8fJ4/abnXlw/LYuhBcVR7O/iBc4AN6doe1s/fOgByDXwSKKgG7N0NXvlB4IJ0QzAW/140GBzf8f6wQv3I"
    "QoxUVfsQ10vI9UUavgGM7YPUB2ikAikcMPFxOpE0oBEFMN7wIIVlqctFjn4HsELqgOJhYfx/0M+eelJ/2dv3kvxQgdJCMyuSWWFH"
    "iNwKjQgMSGHM7bURBQQCEKtiX/w6Fem8TdlYHRlovNDJLZiYoRNAP7QGz99am0vDRKUO9y6h1kf37ABxgCgYi4IkgEzFLKzT/GuN"
    "QKh1APdbkgnwsda+ZeC0r0RZgr3bwNu/BnwoGov/9HTn0F0cX+EXFkqlik9nrNLcDX7sQ4Fvb9CYDtwD5nW+9EYAtZWZGlQVp0Zg"
    "P+YEmtlvOjhSNipS1Qsk3eVMaQCT0cevESSNkqPMmANP7i57ajyNzMPB+N/awSEv7i57857IDzOEN2BmCGPDht3cgtYAxpAWvvp9"
    "KyegkfmQVHcQw31Pim98jVWDL/TfG/FUFX8ZCA3QIWTdnci/uLXV/0vi800b86iQ64umyn8iKAUnAGaQjgLf+waqjcHaOoD78fQ/"
    "r9t99K7GnOa8FhqmMLP1wBfeBdyC2Po7jPaN/dJPFcrCi0Ah9JB8LbDhe8Cn0g2RKKqf7HYPHgAvnHWulGj1lcmLqXpPqe5UOwip"
    "ss+YdEbL59i8WG37Got/WhUHta5mpUq4TonN9s27L2qeRg9143/99Ip3HmjypwvoKZqBkllje5amZxG27AikIxoyKo2/+5hBV/k/"
    "4apIgKxyb9btPwFgYwLG+jKnS6ldoGsE33wDRtdzKzb2AMDx8WnU6wGj8DqCE6pfYqpD6JSIOJELkqTYlv6Mtgawjaf/1X3769Ol"
    "WTUk5gFmC+DoRuDf4kPcPwJ77kbzK8WocKQYCOBB9WT/buhn3gb8IhX/CNhzADwh773aeF01IhZyGJvySJHa0AnSMOUA4d9MOnMk"
    "cgSYboEUCYQbVZthQePz9F/PRhBBiJYlZ4BnHwXkJnBcHnLtwGT8r+lhv1/prXjHAegeKyJDATs2zEBlluhYMZmBzwyZi0KosYau"
    "qAw6ldjZOGU1aW1AhGMEIGnM4IW836W2n9TpVgcGC7Sfj1ffYCtGrU14rEB42FJQApRU9W/EggSQQ+zSWpt9AVpga96jNgLYhtP/"
    "3G73UXs6nFGMRoVCYcjeLPBfpwDficM8fM5g5vUzYvbx1BHC/A08aRZIvRn4j0aRRwzgXwR0p8ScNleUahuhZFVVJikgTewKGITR"
    "MIMxRnD1hGNfrBRktBHCjof/ZMMhhNTAFOqLjvAJf54PHv9QpAUn4z+xj73f0lvx24+y/eOsSCFAbgFjgdwKugLJBLQCk4MQqq/p"
    "OqoVoUfB2PKLJ2tMsXyY6qtrAnUVfizdTo1XqQOxDkXu+iXsl7c2/D8r1oQ+hcGeQ+gBS2DhIxMwBYIKwAHahXRIfONF5eKPuJUC"
    "Mm0EsA2n/zXW/tZMqbssODfvADMCcTPwr/EeMe8E+rsBry9GI/VQiYQNBdCbh17598BXmsU/AfRPBoPndJ174qwvRxmMmUzuI08n"
    "NqmTE5AJi2Q9YdogCk3qjNXzg81fLDaVQheAoWdA1xMztZ+1z0WJH+Ah5ACS8Z8B7HdKZ/lvPMb2TjCgAzSzhLGQzBjpWorNQGNg"
    "OoY01LpEnsQ1w0c9gqkkPKRymBRuEvvImCMIXzKp7Bf9aBfoErzgzRjeuDX7+gDg8fFH7G7lcQWxZwks2aAnA1OlHcFp9cTIUHhu"
    "gw28NVFGiy31yAD4gW73wF2Ur1ssy8ILRIW9DcCPPwp8Ib3Jq/v9F3XVPWHk3FDFGCcCF4k+64GPXbpp8Y97eHOqL0uLMOYbTnKO"
    "xwFxTiCySKQ6k2tnUE8GBr5B3e8XjnMElON6MqyyV5Akw7ArQa9YJub58Vv1oWT8zwX2eMXy5W95fNZ7WR6CoswSmRXJM4NuTskz"
    "MBODXEij3lekKPVaV/orem+jxZcKg9KIoGRceKM5ilXn/SIKigeQQbBAfHbCZ2wRdqsGP/QIR7UxTgORBoHCu2uArofceJP2P7st"
    "71HrALYQZ8eb7miTvW256i5etVACGWE2Ah+Nu+0NAOwFvMmWTnwYuIcH6YHOBuDuH0WGZrP4935g31z9i9c7V0ol5RTcgEnmLxJ3"
    "QwdjNlXuiYoHMB4RsApKZZPwFY1pwfpDNZ2KwZcQYobqXU458j+AfSW+5oeC8b8c2OPtK5b92pOz/kldSi5knlGyTEyeCbqGJreQ"
    "zIjkhpIl5mPq7YcqWiAGq6Aa+GnyATRGS5pKgKxNXcY6AQZNeQ4D0AIdD9x1HTpf2drwPxYAFQAs9eghdeyip2CkhOgUJBuSHzkF"
    "s3en9HNrfk6bAmz56a/vw2CvXejfMPTeKcQImM8B674PnJtaf18c5E+eUXnuoupIBZZVnoZ8nrzoTODGyeLfMztTr+4qd18HLuQQ"
    "WzH/UjRfW7XUxB9ptpvCzSl1k5CJzVaPCzRK1GxECY0OYwwADCCkRgoRRl0xux+WTx2NcuETZ4dK9oNq/McBu751+cyZh9veK/tE"
    "J8qZGiPMM5ocSrEiVgS5wOSialRZU56ToVPHKL21E9BKPoFoGn59oeqmavjjGoVBADqA5AC++ZsY3rS1eXl6/HlYtsrI0lOXyNgV"
    "QqPnAxggVzEb19J/YFucTBsBbOXpf+xA37TC6x6l9yUBdIB8DvK5M4EbEb3vYzQ/o++1r6RjGicFZInk3eDHJsJBBZAtE/uaWXU0"
    "Vb0/tfVqI09pgZEU6Dem/NJksDRy/MYxn2yeE1HAZAoQ/hZRNlthQEZiJas0gA+m8T8aWPauZdO/doTtrx7A9CGwAlgjmmWUTIDM"
    "GnSMoGOAXFQNfSA5+bhk02tdEE39//THJ+MOzJ846DN57aTRBaglObURoncgKGA/v412ZgDI3nb4jBLYl8CIjUAvtAPhB0DHEeed"
    "BlzX0JLYKrQRwBbceAD0L4CVKylnLDivkYWVrQeH1wL/Lz7U/yuw93LKKfPOOR/eKCigQvY2AtdeBlycNP/SLMGlvelndcijNqof"
    "IRX/miF8bAXGwk/tCFJ1QCbKUo1iVX1m1dKTzQJgs42llTMJDqB2PJSRUnvkMWcB0wLM34eQ5f3yHhiAzwJmfmvF1BsPt1Ov6QsG"
    "AJmFSUmCxgbpQxoAmYAZqnZfnHNoknqrKID1oA/qliirpls0+MbYb2341QRgIy0AAXRGInfdzOwCoNyWkzn6ZPPyoTqbAjkdp3Tk"
    "KjJ3J+3fEV7O3sZr20YAW3CNBOCLBoPVy5w+akgd+jBJn98BXPxK4PI08/+MqZnTZsg9Hf1IAQniEKErvw78xDnAvMZIIc4ScF9r"
    "Xwv6nIAfO+tZ5/cVlVfqSb+QAkxo/nBS1L9xmzbprdXNnv7bZLU1ps3C9xiSow7lUc9D76jYvjQPtPET6P/2zNSvPsNOvXG5YEWQ"
    "QpEMEBGa3EAyC28BWgNaoxSqrxmOkewzmetrgwFYC3+kwmmDGdWslWCcONRMCBTUHiQviEtej6Wbt/ZkTuH/f2DVMlJPmIM6QEzQ"
    "GkjiH3B9oOspH3s9iquxlQSj1gFsVdcPehzQ21XxltKVmmSYRgDuDIMyAKBnAYPdlGcUrlADI41DOF8PzH4f+GjK09Kb/HfAHh2R"
    "l24oS2cgxjRKeFWu3+ACSJMGPFEHqCT/xm4mqQpdTd66b/S72WgNsnHyVf/PQGDqisn2EHke8ICyApPx55+Y7p/+lE7/jBVidgOM"
    "NTSZobESwn5rhRYimQFyoxLafQRUfU30qXVQGipJqCnRseBShffSqJFMHOLBEWyqzo9Y/Z+Lwh/b0Do1ALA/5p9TUA8egkOtlIDC"
    "nKJCcgszuwH277aXm9E6gHv3xkYAvnu6/9IZ4VEjcghALKS7CFz/Q+DLyZhf3u+/dFrdE0bqhyo0sT2nGdiZA77yzjj226RqHj+9"
    "/GW56j4ldWSiyaeWXiIC1Kd9+FMpAUpz/HeCCoxa1IKCSq1mzDHIpFwYKlJQNf4qlaKtDKEciJywOg2fPQDGH4eQsnOnB298enf6"
    "zF2Q7QkAhsjCoJRaC2ZWkIuY3MDkomK0YelkLe/V7Plv8rtPNPkrJ8hNNPcn+ynVxQjcf+kqeOsN0Au3sXUa/ZCu3khvGJZ9RPYf"
    "oaCfAvoQ+dBrUfx0zVbyC1oHsHVQAHY/wdsy51IwqB3AzgNr/hBYn9LxPcg3OedQxImtaHyyJMIbwSbzLz2vWWVxyrB0DXMHjARX"
    "AJiqEGij4Zsxxh8nzvpG+M9aJShJg9UjruNnWsVwa0QAseMc+AChzSUFWFjg8DcjPzQa5v1578SOO+yHB93XP6M7deZK5LsTIpaS"
    "hW6IWiuSGZHMQDIhrBAmWbQq4TXw/H0jzydrBxkV/mLxT2p2JBqcaJnUXuVYoWWcDQCdgmQCc+k7gDu3dCa/2W0SQD+H3v5Lghdu"
    "BEeIgjDpnTFAx0DW3kL/HgJy1XbWYloHcM9u2ArAywaDFy93PH5YuqGKGA/k68DZH9VTf3pxPjiySxw35/1QAetJOEAV0pslrv4S"
    "cJEAOKVm/vGLef6k3POYhdKNbLRtKzLWy7exxB2MX6ouQNUEkvEYsxrpjzfteJFLxibZqhZYI0pgPS5MDRr3KQWQEnRdytS+kOdu"
    "Y2i7NcYvAvD9/c6Jx/SXvXM3yfa3UMmEHSPMrWguQGaAzAK5kFa8mkTtbZbztEF31pS9B169epIeCtfM5YV1FFDxASTKpYjoxLB1"
    "sxegoDiAd4Gf2pZrdHZ8fC/Tk5eouxIogtowBRDjAF0G0zMm+/s3h86TOWc7o7HWAdz76S/7U860To0HtAgHRmc98Pk3AVen1t8B"
    "gjd1ne85wNVjmqAAZg78zEeABQ2hczUy+qjO4DW21AEBJzBipKaSpCq/bfy/oCb6VI9j3TIcaxyEAh6jAmjd6iIbrPX61q247wA9"
    "qWWoGYalGI3pt1KAXMxz7sd2YDJ+/UCn84rn91eevZd0HmMg1ogZGJiugekYmNwAuQAZSAkMpvAhsXcZjF5jxkBJTjDq/dNpxQHQ"
    "ei6ivha+rhOEKxmvnmzml4+1G1qg64GbvwN/yTaE/wJA3wrkzvNXNpKUcAuYeF00gwxE5OpbtPiHtD5uuyvcrZ1vitii49e63ect"
    "U/+8hbJc8oBRgVkEyhuADzZbf33w5DnvHQHrKzuUbI5c/An4yUZgLhJUf5ZNK07eWDqfkndTN/ZgJIb9cQdcqgkkRZ903EdF8OqW"
    "rEJbjcTVuMhGWZNX60m3NFJSFweTnHXdGw/BgJJU0CyCTsQ+/V+APWKAsUOjgKbxHzu94k/3NPlhUKWoWqMKQxohrSisqBh4BkFT"
    "jYF8VDmulnrUrbso7KmR5193ADwgJOnrKIhJJkAbQiisDHpcibGW54QOAGuBS94ddv5tVfh/Xnz8C9F93oh6VAEmunhkchJ9wM4R"
    "f/xmYG7NDmrFtg5gM6ikviFvz53LylhAtmRvAfz+XwXBTysAj+4NfmU5uKeDjgJbPDDoBezOg5eeCVzZlPwGgJd2pp/fJR87Uh0Z"
    "iBmvPyWST0qDqc1jp6b9YoLOK3WBL7ob1j1FJsnqyrAZSf/x3PP1/0Ap1WAQUwwRSE1FRu55uO08a0ffP4kd+dFO/1XPnVr5V/vA"
    "PhbOlSCFGiZyqKQEGfN42mtdxm9QfVWjfHeoATBI/sfOh4nEHprkMMOzMDzGBZWgsPMDYzprqXG62dXuoVZjMALP35bwP91zPfG/"
    "MYRaE5bDBnop4HvAgJDzV8N/moA5ZQdtcG4dwGZOfwPohVn29GXECxZ9WMkcmOOQWeATV4TZeBwGdJYRr5l3JV1s1aQUYJHEbeBH"
    "kGTiGpHj7p1stfMe8TmrXVLJ8E08iGHAYOjKehhXgtbsRFlKJRAJapZvNa8ulEjtHWcF0kcTSt1yjZoACsCR1dCJZxU9aA7ItNoX"
    "3w8Rl36s03npMVMzf70H5EB650iVpNVFqIAM1tzs7cffoqLwqsaYXVO7jxpmMaoIySPx/2uJb2X4EysEolBh2PYDTZPXoSBnWImw"
    "VSRhAugVwM0/hF68teF/ijg/heypDnzBfDj9bb1TEJmBbLgL2f8Q1GKhOwItE3AznvgUAI/J8l/vl767AVgEaAn05oA7rgTOS6H8"
    "Jbb73Fz9k+fVDwkxaT1TfOwNXwW+lG6GVOE9r9fbv0t5/kbnSwNjGrS91J2rjo80D2DI2AFo0vzqaUBAYrrbpPXEH9ygsKf6tiRV"
    "cUGtDiyN7UEcXzYRlhEQApphUDQ+7veAGQHmtpcVmJahfrDXO/bZvZl/2FWxL7UsKGKaLi615AQSDD65U4aoK+7qrFt8aOr6MUkq"
    "VJ7WJxHg+HWtC6BSPTZNBY5pcIRMzgR1HoYRbWofsIvAJb8L3LW1o7+JFNYTvG0j2XOQhTzsAoAD/ApIfwj547eg+Ml5gN1Rp38b"
    "AWwmDAXAj3a7B68ATlpQ7xiMX7uh9ffpdwA3x/oc9uuYNxr11gPa0GjRHLAL4Pn/DKxPuWCq8B5uu6/KvV9V0BeNMJGJA8BGR59j"
    "2n+mmgMQEynAcSaADcbaGLGF0ZwltSbDh1OGjbaMBcv4OSdkLqIijjAImognjaOOrMijXgK73azAtFjlfXn+xOO60/+wSrk/XFmA"
    "MNXeAtYVyUhP1EaeLzHvZ9rek1iPnFD2CWE94GN7swrHah6AQCBRDYGR3lsxARKZGM1lrNVURngnhsBngU11wbfknju30zl0KPLK"
    "9eBIQBP7GD6HTBWQ73wP+o8x9N+hHIzWAUykcgLwqcb86ozXlY4s4w5euwSMbgx6/wDgzwMePUW8eMFrYSCmniiHHQKjW4GPRQMZ"
    "G/wZEKfMlSXr3T1QifN7AsImUfqx814iN2C84B832sejTCshy6rnH5eFajykq+5+WnjRDIkbJJl0eoIhFFZBg0UItaBdAfPCeHpt"
    "s/GfAvi/7nQe+/z+8g/v4XE4ynIUJp016vKTGlMXbSoXJyWfROtVrUeZNaYuFe05ZA6ecVk6YwLBugga/a80GJPJw1Ljpp+qOxqe"
    "UZrTgRboKuTmq0P1n1tbnReAfY+3LVGXSWi2RPEXsR3IcD3MO/4WWLo/ui9tCjBeX9O/n57ebTn19HnvvQIGpO8A/fXApasD798K"
    "4K/p9l8/UK5YAFOLDwC8AQYL4GWnh8eKBGdhBfCX9HpPzZRHbvSh+JcUpg1Sn1+qGLRuC0p16CQKAJPST/PWrJQC0mpQghObwTVq"
    "i2s13q4TnLZJqav03Kx/rkBGBLtinnMckWEbwtEYFfm/6XYPPqm37GO7ez1CnVtA2NNX/QbSWMElaYFJVV6TiqrU3NenDXkvVu3N"
    "sEitXubBsTHoSsxbakm0JL8hY1eDlVpSM8vqw9h54NKtDf/T6f8hdB5bqn/dPLXIITYQk6AzwNQCeM6ZcN9J99COvu/bCKBxLQTg"
    "CaJnLPe6b6GuQFz57EGsAz6QbOn3gJll1p4257yvedqJNktZB3wSjQ2w6ZTcD51TrNcOQB/be4yWbWTirjINrf+qWohY7I6bbGu+"
    "fs3ijzd7tT1YhfDQeCISPopL1lTYcZprI09Gc+2F1nvxTCEoBDj8D5E/fmtZgclA/hT9fU7qLfvInl6P8kW5oBAbw31NZc8Q4mv6"
    "aKw4C0w/qsZ+fYoEarovOP47NXX+m/MPcdw3PGu17q92D03+RU3ITm9HvHoimIV8fmvD/+R/lln9g4JYQbD0UHGAz4EpD1z2KfAv"
    "7o/Qv40ANnP6/z6wfBfizaPC+RizK4DO3cANFwOfTTfv93u9F3e8f/R6dUusx35JoLMIufuHYLUBNkUBfwGs7ApeMeecs1Gpv+L3"
    "Y1Nxz5htiq0k/tI5jErcg9WNLpuo1abTvFK+aYhYKZPkRW0I8YekBRfhcYLGhntUjHQlnQWmVoLPA3Dllt70DPPO+ofAbqctm/7w"
    "7p7PLFy5IMbYBrXWiDZ5CxQRiWu36jO40jpMyzyqRZzSYPCx0vdrrtBGw+HVkUOInoTV1TAypoNaj0cTJo4MCSzQK4HbfoRyq8L/"
    "qu2J7GklzWnr4IcWYkJiI1kXmJtFduYFKEeo5ePQRgD34+l/ard/6opSH1uoHynEeNBbwMwCn4jbfgSA7AJ5i7oyro8LTl8BzYB8"
    "EfzKHwI3NAd/CMgJ/enn5eSBI/pRteYziXtILe4h9VBPFJuvtarrIp1Uo7+aWlrVFNs9/RkrikUOfNguE5tsVZSgdfuPClFFIMr4"
    "6u4mSiFy4AVb2vI6Kxr/04H+G2dWvX931eeWRbEAGMu6IcraKCXuNZCqXefZGGuOn1N9LfOV+P9Ixc2a0ac15a++HtWWvYbTQ1NO"
    "gbXkWiBlpYGttIdJeyK2hHz9fwF3bC35J+SM9k/uVt9zUF+EEXLtgd0N4O+difIHqUV6v934re2H0/9FQHdPwa+VpaOvWnrSWQfM"
    "fg/4QDrJv5xlR015HrPkfeIHVLfTCNQ749jvmrEKP7gSOKVwPu3/NinZrMZ9pVL/ixRgqRhowqr4zCROMa5N35xTDye6Z+rf1zd6"
    "agsy7MQzGuSuRRtRQDo5UxoRUohm5VwB0BRkmUGe/kng4PvSCiQgZwPcH+h9eHqXf9tL5RWjolxQEVv19COXvjms0+xMxJVKjaGe"
    "lNLUm3JVWM85sFkTCK+5LoRiQs2nGROM1dkkvDOQWLMJpYkGJ5MQzAu3KvxPRv1B23mxg754DrpkQ9vPLYNMKeTj7wLeFwul9+vk"
    "5U7vAJLX/t+dzsuWq3/yUP1Qg3GoBfKN4EVvA65Jrb+DxL4uV99zoKur8VQCvVngJx8GvpIGf1Lv/yPAAR3Kc2a9lknyO4X+1YBP"
    "iCUqdm/dazJCMUKqVqQ3Kgkhx07+muTjq/AXY5GCb0hZaC1hJXHgpG6ZISnPalVNjxq6GqMDcWCRASv2QH48ABx/D/dSg7woF07v"
    "8s97q5y21Mj5m2Kl2ijeEc3RPYzVO5Jz8Fqf9EoZk/euHCA5FvBXEcbEooNxgXVJMQkVEMawrFYDDK/EQroFcMf3tPwqQqt3S05/"
    "WQ3wrcAgo/7ZgiryoMPoe+CUAFfdCL6d4XGK+1l5qY0AYpi+J+2ZcA4KKgVUgSyCWBtPdAD+fZjedYp41QbvvIfYmvknFBGzEfj8"
    "+cBiGvxJvf8jezOvmiJ2BTkSSDjrA5dEqmEfGdv32fi02gcm6firCluV0cd4IGwfihUDidtpWH9E51DnxPV66/HPG63E+LeDoIyF"
    "To1/FwA6wIujA9B7MH4jgP5s2S5/u7fXMzaOhguesNXYbT2IVG3i8Wzy+ZNIZ6O3X1f3o8NDw6mNPx+kfl5FIhZumh41XnOVZmlw"
    "0vGySOxBpOkM0a5IpsClfwTctqXKP5Hzr8eYzjtGxJML+KWo6phZyNxt4Bl/Adx59gMku7ZTFwFTa+XCrPesZcJnLSqHhFgNxeHe"
    "LHDNl4GLUsHmSqOvGBD73gkuEGKrXrpItkguXAecm4p/qNW4s+Wd/FWLiyOiMdLPUMMKq55jJSG1+9jY7tUIRiUQ1EN1WmUiWGUQ"
    "tBRBoMunwJc1xTAVzbSeFqjWTNcyolJV/8elMEwyDQ1UJJgh6AxwTBwOumOCFZiM3/94etWf7F7i7bPDYtFYY9LyDGkyHWLnO53Y"
    "WtUlObaTo55glIZ6Ud3N8E0jZhJCYXM+otH/b2ooo/H5uLh6o0UQO5SUVLGYhfs8AFyyBdN5Z8Vq/l8Cjymp/2NdqAcZB+EMpLsB"
    "+ut/BHx3R7P92gjgHpAGMB5t7Vs7qh0PeA2xHjuALAJr3gvMA5DjgGx3yzNGWk5OiPmM7JTgf/828OO0ADJNd32t339KV3nkovcj"
    "I8ZEko9KbO+bZskvWQ5rqSnUM/3UpqhHY87dVRRfEafqBFoapnVWUq+8QtQKqM++RpBc58x+QgGHjR4AIfCghnhDRl1gz8fAHDd5"
    "P6Ve/w+nlv/Orp7nrB8uLXmBKFWa48nVuLE2W41NgRLZZImJNkjNaYlnlGrjuPE3tp+HmYdqbqL5e21W9kvqNSuTyotRv7EzAu/8"
    "CfRr0QHc5+kft/1wRuyfrqeuKAFXQnwXGMyB//w/gA8+kMa/U0cAFTcf3UcvI1++6H2hxhgFqZR8gTp/bdT7F8B/o9t9Th94xgbq"
    "EHXrD2EDDGQO+Ez8kgXgU+//AOmutoXrKblgBDYW3Ktuc6XvxTr5bxJ4BErG0z9QX2LRLm6wSTe5A7RD6W8Ev7No8V8HwPzRkuoS"
    "YpEvxASo5K5ANjREkzJOelUChULGFmA14wDEMzjUMWbAE0NAVfmsTAD3/f6qM/fy+p7Z0dJSGidwqaIef890LUwzFI/nrCCkAxJr"
    "JGlZarV8r9HK8+F/uzAsggBoPcLbLGoyLkvgWILVnJOQRg8gvDYraJCNBBKFP+dFvvEu4pYtIf8kw3437CuH5OpFcDEDOIBMe+Ab"
    "/xf6O9xOea82AtgKpPz88K5547T6lY4sFRAXi39zkIui6IcBgP2y7LWW3rpQY4ILHyTQmYOs+2lwAFXv3wD+XcBUTr5kg3cqkw3l"
    "2PhScmxll7ChSkOlEvRKJQDPQEqqWnXV3oGwRcqAskB+5arO6B+9YEggb7T0moXBikGccmTWqjb16VrZo4yx4Ux1qhILoHewzz4L"
    "WCGAfjcIdbhv9padsjvxdxuHw2HYOkxJr8OjrtzXBcqGKrFgTKO/Vi+qtQyJWs3Xh9HA7jzKXxhj1JObGDalFlGthoPGfncZ4wVs"
    "Iq5cU7Wj4RDz1PMb4f+9HjarAf1dYM8M+p4l0OeAz8C+B6+5DvraG4Hh2ZgMQ1oHcH9V/gWA/jWw60ritYuudA40PoyQyojkXWDi"
    "/ev7gL36Ii9bX5bOA9bVxSbNIPk8eOHvxY0/zd7/qzr953ZUHzsMLUOT5L1lvACJNF0qjSM0hMd12Oobkt616Gc6vwlPZItksRb6"
    "1bcs4A4V+a8pkcyBXmtxTyiIMo7HJuUbTOTXk0HxpPpgXeAQcZBhCdn3cNijzwLMU4DyO73pY/cF/nV+NPRORKUWN5jYStyULKur"
    "9hVltylQikRnrgt6HoCjuCmgfyfd+++w2d9nnr208xdUbRKeFGMin/RxuNhXJGO5125xGr0yQKcA116H8qItCf8fH2sje4v9Cw85"
    "cAQuKdAVoLgVfOP/BX55XtgS9YDvXtxZIwAjAJ/f6b92hu6AEcIKby9QAXsbwau+Ejb4GgF4TL97Uqcs9xiSI6a+eajVySKgd4Af"
    "n+z9A+DeMCfDB2VXQdL2b9b3a15bCkvrFT9CH2MBJUSbua6ykRcTPoy8d+fpv/8xuO8CkKHyvL6kbbXN9l8gAdUtP4593nQGuokK"
    "rjSHgirv1QXMCpgXnAPot7OZZxyA7NOjwg0c1DGuuR6TMZWamdc8ebFJdQIxHZEx59fogrgOOH2buguegfJt+6t9Qak0ijjtiObK"
    "r/Ck0dg5Xi1Ic4cVqWuSD9CQbYXmQfrr278J3MT70ORPof+fwp5UkqdvhC4AsBa064A3/TXwrQc679/ZHYAA0NOB3q4Wp4+8asqT"
    "fdCdMRuAc98Tln0KADOj5rWLpWNNHKlGyXtD4LrPAF/DRO//X4A9emJeOOu9k7H7B5Ue3ya3mYSRNMbJPhPuTOMJ8QzilR612Ef9"
    "BFSlyl3wn1sDFATwc8UXHHhbB+wKtBof8mO6t9xETUg3ufXHq+LNSCCx4wlgCnj6v+b5E/Yw8rH5UbGqUD8UwsToBM1x5FS9VGCs"
    "FKmNfQW6mQ3mDR4kBHDLyOkFuu9diOLUC3q9fY3w2QvwJSKldrwIyGqjLisGsTSE1WSiN8xKBCANa9mqcCaYBS+Ip7+9r9D/bcCe"
    "Bvy7DaD3QVV6sB74k3cD5z6Yxr9TOoB0qv9Gv/+iaeCIkfqhB0zI55lvBDZeA6xJxb+vIjum5/UZc+pHCth4ggoA5oBZBD+zJqzL"
    "Guv9P7M7eHEO7l1QR9UCrzhyVukAVeF0ogKPyXJLJTsjEyurySp8j0pe+SJ04Qa4zwLAFUD2MizePiK/OAWTKZK0TnP3bXzOBg+g"
    "yTwYq8eBY4GwVELmRBQtHuXAY5+KzvkLrjxwnn5JJfAkUG/Wqow4qnoJmotJpHnCR9FSQeM1AhSTQn83IKYX6X/w3zQn/QGwcT+X"
    "v3JAWeGhRSLxpGf3IFzVO5HIF0zj2BIpviEY02rXb92hqYhDEGQwuRfM3ghz8X2E/5JC/z1E/qYADiyAhR4wsx54/18Cf/5AMP3a"
    "LsCmUACylzFvtUUpLq7wdqE71F8AvvQbwLW/Hqv5j7bZ6ZkvsxIYAWJ9lIkikC2BS78Az504NBUAVmSd1xSjspk3V4l+sxpomoVn"
    "1ry5xIZr9rWVzaJdNS7DDtEpgO++Ffgpa/6B3E5+YneR0z1p7FgA1Bx0rTvgDdkbNORIJh0oav2CtKwC3kL6KN1MAS5awIQ6nAkF"
    "ABCWzTjDpCCeShEjIjK21oihdB/HJHw9uSsq4jrU6XXqr/oOhi9/fRBokRkxzx+yaBTyxsJ38WObEyRReqvOQtqfaDke9QTadKrc"
    "UDtgr4B8680YXXtvW3/Pi7p9f2zMr0PltDlw4wBYvgB85j3AbzYq/nwwjWGnigCS9tpXe71nriCfu+hc0PGP02YjCO+oFX/1P7vd"
    "A2dEX7GBviBgfDUoAwXYWQ9+423AD9KNkKKLz3Q6j7PE0XPeRbEQVoz06hRlo7KU1Huk3sibVnix2cNHovmiKuo5iGZhc89n45eq"
    "G+srGH1dxfxUYLplRYyrMvI4VItIeW3ux2FjCRmAsZVk4wtLTR3JqAdHplIRQ7WUTBrV+0ack543im40+/wNLVJVjRN6ooTLyOkN"
    "6q+5JBo/AfOxfn8vL3jKPNUJRLTRux+TNqutTTiR5KSZi/HOf70jIDoINRDMUi8EoPcU/kfCj38HcKgnz94AzveA5YvgNz8PvEEA"
    "92BU/Hd6B1ARf4x5W7dw3YLqI6dLBewtgD/7PPDVxGg73JuTu+SqJaBM4XjqORMiG0Prryn6KQBwSNY/qa+ccUSJimXXEJBKve3Y"
    "i2reqIm44xJllxyj87JRuPMkHdHZCN14HVzVhowGaM8Bhir81LQYUyIML7i61ZXOXJkgNlX5erMy3uikj/HmGVtjMSWoNA7jXgMa"
    "xm121dRNveegIgTG7nzcS1Ar/4xpo9B3qNNL6q79LocvfStw/Y+BjgB6mDPPBv0eDlogTjg2hT8a7xmav6pOpDZotASb4ixSb0rK"
    "F8CFX4BfvJfwXwDgOGA6F/Ov68m+gv0l6FU/Ak69Bpj7kx2w0KN1ANuQ+wPghzqdx04rXj7nXAGI8XHQrAuYBeDT/w7Mpfu3Z7B6"
    "Q1CoMI2zkBboLAJ3/gQ4v2F0aZFoNp3Zl897n+gskdlbV/9T6T+IAoR0WGHgKDFflSrnryrZSCSBen+tAipgZyP49dcC105UpAkA"
    "t3r3qUzsIoEspDuSDMKE32v8rGyy7cYNXyYyYzQNRRiUCtGUzUhc4HDxkjJ3OKA1eN2w9KIh6hFdRAqSBKF45zvqB4UWN1zJ4cvP"
    "AK4jYB8f/Bl6xAtL7yOVYnMsxrE+BuuuAxtGkBhaY7UZqX8T0EC7BfijX0V5tQDYnBGfF437cNi/HhJPV6BbgNddA5z4ZeCmsx5C"
    "xr+z1QBEAL1K7Bk975dtiFJeoUEk2QJk8UbwvHhG+Iuy7JkWOGqD+pFB4wALAqH5XeBXzwF+yYpRGOYKvjQYHG6pR270rpBqv2VV"
    "ra89ABisXxr99vTvRFxjFdtfUlNkUz2NIR+GATBH86lGRdrFn6Ahkimvup7db03BPncjdN4CtqlBKJvk+HWdXRvDsmai/r/pqVmZ"
    "jaDJo2P9/dX8PVMttjbMuhYiqcUnEhyg74D9gu7WH8GddEpYsmoRGb0fAFYYyPELVG9QKyekJQzx99FxrkNt+E3uf1N4OVUFGtuY"
    "dQBiA/xFCIOIm0h0rY4V/TcDbyL0dAcuEthwLfCKrwC/WB2iMv9QMoqdIgKIs+r6Xkztvqs1rx/60hEwLmjpqwYBhkveCFyp1dhv"
    "57TM+44G3nejLCayCPD2QH2tev+J+vsom7+q43TgVF0atpEk+FFJc2qUs4awMd8OpF4/q6m4ukVWFwXTHhwBuwX0jp9hdCEAHL/p"
    "zWUAqBN8YoVkwthA5KTJbnJuj7uI+nGEVCIZMtYVCHZjxGxaOtRI5w9BOBGq7hNrhapFpmxQckV8BnRL+ruvgnvlScAPvxZoxpXc"
    "2qF2cLQlDnT0Q1aqfrUD0ybZqhGzGGwmCU99goll69FF2BFYboB8Ob7vm9xjawD/CuAoAmcNwQWBGd4OvPIrwE9WA3bNQ8z4dxoH"
    "cHa0vWM6OHW56r6l6ihKXaMkZB7kTcB/pOj3PcCqAeXlc+q8aeT+Yf8MuwuQX3wTuDgaviJSf1cD/WngxLnSx4J6ZKVzMteUGNDH"
    "wD7q8iRqrwvLRatedCV0EfkKDkAJYQZkQ+IrvxPHUSfHR2NqgquVnyN4exfoRRZBrIKHaUSJOoKoYoJ0QkqjaBjaZRbGmCCFFQ2p"
    "EsqsNhWMry0Hmp9KI6qWzfQZ6oId1YId0A9vgJ76cuDyrwHZc2KEk7CrzU8UeomaDEjawZIEjxpmnhR/Y3PB1DpMTYdWpQpiaheo"
    "AHoF5Jpz4a5InI+mHf1vQA8DVhF49xyQeUixFnrK54DvPlSNf2dxABXxZzcjZxSlU60LRVSgOwf84mLgS6n4d4IZnDigP7CgDjUO"
    "/oSKOwiInQO/8H5gY1oPdl6k/r6rO3h2x/HQJeeGY1N+Uq/xbVSftRrBbczEI1bPwy5bhJ11SSI7HH3GRf57SWIe/rPN4lMT58TO"
    "xElYuMNQvrArTCagZoDYuhQR9QGabUATbwxNhj/Wzky7yuxY27BZ3mBDm7jRQRCpNAwF9WY9W12m6lfQXCQDtbwRfvVz4b/aNP7G"
    "jsXpXHHcnDpF2NwbqdNSzzpMlPVkTB8JYoCJzkfVnm0IhII9ERkBl6wBllgvegUAOSv8j90L+LMSOLwERjeAr/sUcMlD2fh3Cgcw"
    "RvwRHrHk3dBBTBkMzlvQDoHPvx/YmK7HLpmcNqKvjNKhUv2180BxE/CpZhiYNrvslXVeZTytq3dIbBLiRkWfFGQyrKiOfHgJslha"
    "RR0UpdIDdBBxHKPg9hW48Yfw97WKSgDIAvTcnrFqYuGP1aneEAEei1EQF5Q244IgSWAmnzxEAipRhR+NaKIyNkpj8zbTs9E0hmws"
    "ACNhsYohcQvca4+Fv4ATJ39aRvLS7tQzDPyjC3DJhJVdsvl4omo9mmZqkgiHk3WQ6LKY2pxWREpA74T/0mT4vzoW9Y4Dfs8Ar3DA"
    "+luBN34NuPg4IHsoG//OEgEoAOxr7Vutd1LEdlhUtslGQHFHfE8F8P+Z50/M6J81Sz/yYSd7Ov2VIt0l4MfvBb6dZL8SB+CvgV07"
    "kBetd6U38QBhpdhbE4iDMIepZtIRi3+UWs++Kc1FiEQJrjSBCA/hVMiFv/I/73sTrQrAL2P07dzYn/YgXY16IvUrGzfmFNJzLNOf"
    "FL2TTb5uGq02QZXUj7ELjQTxOxuWnUhVcQhBu+aksVR7E92vHg3/mTRaPFFsAwCsMvZFSrVBGUyACWLNRFVDbGQujHVkxtavNL5H"
    "DAxELUTD2m+99QfwlzfSPqTT/Sjg1TPAHxHYcDvw5u8AlxwHZJdOvO7WATw4pz8+N8iPnCKOmy/LkQAm9rnVAN0h5Hv/FpZ4GAB4"
    "gjGvs/TTi9TSRwZZ7M2zQ5Ul8ItXA4XWYaARAM/pTT2vo37/ofqRjN9hsZo/ybtvDNxIEqogVKRyDnXBTyYFO0wB+rXwawDImnsZ"
    "Y4u6dvb3gAWXZ1/cxXaMD/NFQEPyQsY95hhRplbFZRURmEYxsOLJJbGsCbdR6R7KZk7aWCBlcAzGgt1b4N/6LJQf3Zzxp3rL6UAv"
    "J07YqJ6EGA9s2pycKPRxrBDYaPDBxNdtxlxgHM7iIGRM3zmnXvxBxKLfHsDjM+D3F4DrbgHO+CHwjdWAfTgY/84QAQgAHor89YOy"
    "HHhqyYaqvgVlDvx4erN+C1g2pTh51ntPiE29Yh+rwIvA8Jdx7r95XxHAbiY7WV2JtFw7PYKNZnS1sTfk/MYDZmxNF5rCnnHjL8an"
    "8hRUA3YXwZ98GP6/JCwzvde+cgpZf1liDSUfCkwe+DUiBmKymAtPKOCLbBrmN4yfE6doNP4knZtMK3pWU+ffpjl6Ex0GcwI5tXcL"
    "y996GsoP3IPxI9Zb8Oasf4R6PWyJfmgmHGD6IWZCWbFZ6DPNuctGHCSbpAJKA2JE/fLE5VAAUwROvwP40XeBU34CfOehnvPvNA4g"
    "TuX5DwB7Llesni+dY5TxRpzpXgTW/gT4VArjX287J2TAo0fkyNanJxB2tXcXgO++o0H9TZN//zEY7JUDz93gvAvTZWltRbXYekLm"
    "imPadmk3X9XyE1STcWyKeoaogBlgSvA/1wBLOl6Q2ixOCXNDcpyb/S5ELp+RrBMdCZobB1PV36BJbZSxc9U0TnkzmQjUrYVKODs9"
    "VqiwgNjUBKglt2gF7FP7azH6H0+B+6dYXN3sCbpbtNFVkGOd93kI/4NrNcmRSdOUJzjXdZWfY1+oXJ5Uo0ExO8sXwLnrIZc0OysA"
    "JAdeNgusvQH43bmoHP1wMv6HowNI72qOexnDTK0/ADhyaua0GeU+JXWkkDgUIpoD+Szwxbjt1wDAXnl+OlQliD6MKcaSgGwIp3/V"
    "g47tRTwZ+ct73u9W0I8Eaa5F6rm75sLOJNvNMBvghWN77ZJqTiWAgVopJ9YB7BAYrYV8bnP96Pt4r9V5/dRKMWIA2rgJOwYbE9l+"
    "4v01i4Hjb4NpfohUjxeE0CboH8SCX9X/q2WPTehHal91sBblHz8R+le8j0UYx8frn6t54RI9bDR6GxxAo8Sf9vpUSQkJQ5G0hXmc"
    "x1BHDqH6EaeZkvjH905D8fPItEy++4gSwBD4fwDujpfBP9wOSvMwM37uAey+HJjGvYe9AkCPAvJdIa8ZeUcHiIOgCIU0swD424GP"
    "pLT3C53OY3vg8fPeFQjheaoqqQc688DdPwH+c+IUUAJY4f2JQ+fqXjMxRrQZW1UVyTy+WmARBnp9I+evJbJ1fFNPDP9L6PfeB/cD"
    "ArKls+TpNd+g7vMWsqETePQcb4DVOb2tsmKZKJBNFNiiWZtK+UOaBl7VCWpCrVTDUKLQlZ5Td9L9f4+D+9OG8fNeojp+Ep1HGeAp"
    "I2phQSONoeUx1aFNqvtarf7aTOGzGQqklIFdERkKv4p6+IcAVsZHfgZRNBYPIXrvI84BJILsE4BDZoCZjWFNF++r9feezuCEKfVP"
    "GXk31Lp/rh7srge+/2/AN9JjH2c6p/XULyvAIrbh6EMKoAbIF4FvnwP8IvHt0814HrqPzkSOmfVhtqBZsBtrAVafN+MCaNQhrFqN"
    "DuNTfwqgRNDl9wD7oBDyhVi32OL3L3ECXojR9SK4cJXY3MfV5JsPs5hIPti0PtB0yQ0DknFH0cj9Q84tQWAzTgf6GXDqdrj3Pgbl"
    "7yd67729rymqe2zWeZ6FX6bgaNP9fTIuNx5PdSuAiZPHMnHy14NatQpR2NQE48lyo/pvxOhDEejzirATcYRNJRRaB7AjT/1Eznkp"
    "cMJyYMXPgeu2tPV3gDFvy4rClqA2mHX0gLkL+MQF4Q3EO4H+DPXVs85pFAeBg0hqAXoA6+vin2nejIcPBq/sAcsLaJE2Cae9ew1B"
    "rbiCSw1jmhoMn8ZXjoYN3kGSuQ6fJ4KQATICC2shn50oRG5VCrUOPC+3trIcA4oN5CAxEGMgxkLiSqwgw2En6gL1tE6TNZ96+ZXT"
    "EJCSxUUCwsQwpFupmLqN7n0Ho/jNWCfULViEQQBYBnn+kEG32DUoRUGMVSqmY6g5wBjAWIgxCEIFDbZfTF9Q/y4NMpIR6Y5Ebvwa"
    "/PeiA4hDjtgIbEY8qXUAO9z4IQB/C/jNVcAulwHf5n143HSify4fHLnM++fNezdysU0UT/TOHLDux43i32rbPc46//h59cNYnU8G"
    "KAL0FoDbvz8++ZecjJ0y5qQ5X1IDEaU5046wOVgavSVJ7T3xSYYsfu4AuqgZ4BofPnbrFWQGdgj57zegvPrexCjuyzFe6JcuIszP"
    "e5Bu4uwRFBMZgjFsb0TH9fry8Y/QS4DUKYDUxh/W3Uhd7gv/RreMmL6N7iOPrY2f92X86ff9Dwz2EsEz5+gLAQyrbUVpjCjoiGTR"
    "eY3RfImJSYeGsInULZjUCOwIsiHwjb8MrE9zafgxo0dSsfwh6QDYMP6/hH3PDLDsP4BPnLVl21cFAA6FvqGv2h8BziEtyQiS30Pg"
    "a38MXJ9+/92UrynVySjSXNMsuUC0A2Qj4Mt/11j/lJzM+fngiTn1iFlXFkmIop5DD0abQv24WJqNf48ClRwrALpau25MrqsEmUFk"
    "FOoQui3vXRxNtL8PzHnKp1dIZgl4C0zk+mgYiImq/WGlmakkQGrlD2kuAKzbbLB1xh/bcsYth52+je6Tj8bojWyqgG/hvXpIPz/a"
    "C/cswKJJLLDh9YpsZtlJUiCWyg81jL/ay0hU2z8b5KUluq8260qPtG7ZQ84BpC2zAvDfpXtuH7Liz4G/iMa3JaeE/wAGey4Xs3pB"
    "XaVKG41TFgGubRT//hXYuyvykvVUp5Xqj1QL4ZYAvSsW29dMpMKPzrMTM1cMCvqynkSrDE3DrEElTqlKYQr5HUAP0lcKf4EC3FT8"
    "SUKWJUgH5PPA+l/CTkYiW4XUNbjd+4+LMUsGkpvQFm1QlMaXFI6FAmhsx6tahhQBjYnTfnV0EPZqWhFkIm6lmOm74L74hxi9wQRV"
    "nK3Zf8fQ/jMvKVUlVuibA0nNLgW1IaNQBY1sDirF75kgQZvg4ihgZ0S964ewX9+e6/1Qx0NKDyAu1NBzAHxUOp9YZLnL26EvaOyc"
    "4xY4NP+UDl+zjNx7Hf2CxHYhIaqC3izx4y/Ukt/6o6x/Uld193XgAhAk4aJgphLobQSv+TBwCVBNgImJC4EGgpdsdI6p9y91y7Ax"
    "Vx/g6t4//TizL82vSzr1/ZgwB+DDAE/fQb70Jox+sT0bZBInQLB45Y2c/s4MzHEL8EshbxZFnBVohs2hty5B4rfxbsXcQIRhnrDK"
    "o1n11I0JTD83A5m+27nLPoWl134y8Be2+HdI4f+7gCkreNYG73wHImasx1/rF0gl5ikw49P+DVLQuINDU9qEUAvpzJHfPxPDX25j"
    "utVGAFt78sfBlPxL0v20ozv0L6GvFEDP3rJKqwDQ1UBnpfBXlnyhMZePQx+kIcwc8OmP1JLfdoWYU5dYS377KvcOdM8F4IJLG6q/"
    "iYl2cdY/qqP+yYu+HAnEcGzlRVD2aGr31Su3a5kqbTSnfD3Bpmnirjml1wuB6ec3V4zfWsR2lg5hPrXMZKKJ/RtOdgLjzUET5cpR"
    "L8YUG8eDK3FtRldRVQzSk4jrQ6bv9u6yL2Hx5HcCG3QrHVga/nlVb/opRv3BJXWE9MPqAiCj+lJDB5AyltZIXbaUsWHkelIw0haQ"
    "A1IAl2Jc8q11APeX8f/vcOPnX5PBmoL6vIuhJ/4cmN1S/bRq6q87eM5A5MhF1SUXW2yxSJQNgYVbgE/Gm8J/OcuebIVPn6MfAbBN"
    "zTwvNAuAux0YI9ykQZR9rXm5ddpxoGuKWWo0Wj+xZIONrkZz2KfhINjYBMRGFYAG0iVwx63ILtgR4egl8XrerMXnvci6DNJBRQbi"
    "GPnHSF3tN6EOIDZk0wbp38OuP5pq2WkI+42gnIGZnvX++x/j4iveBNy5LdFLuua7i30hvM8Zh3+08dEo5Um6sTNA0uurFBhjWgLU"
    "ZVlT0RZETOhYZAop18F9vfnetynA/Wj8hwKdf7eDDzv1J/0A5fEfAm7YyqUJBIADc3OGHY2yEljygE2TfAYYDIGvvw24KvHMD5D8"
    "VVZ9twgnfNaY+1cQvUXwqk8A35GJ8P84oDdt7cs3lIWmIaLYXhzrCzXSgKRUK5tu5sEmApbaCFYV1ClIBpGv/QaXbtkRCyTrQubw"
    "xhtk+qvLxJ6ygb6QRlGt2SqTBvOvWhKacv3I3kGj+GfC8esGYpfNqv/pt+hP/l3grvM2I6O1haeUPw7IOuDxc97RjO1XCs5KqtIL"
    "GQy5sWVVpCnwE78kGB9rTvIgUCPSc8prvxbFP1Y/QsP/Bz0CaBr/ud0V/7En5TXXcfTOs4BLvwZkW2r8ySjO7XYfNaP+RQvOjXxs"
    "5yXDKwHcBnws2dxZwPS0wckbfKmIj3W1AdKE8P+z327w7VP4/39600835GGL6kdBiALqIyGlwWQRhBYfShBeiNTm8xUvYDwaGFf+"
    "rd1AJoIh5TPYDGltO9usssHgEz2bIQNMzQWIN4fUM/ymmTsnTZ100geFIMlAZFFBZ0CZmae79hItXvZqDG/c1g04qYj7R/nUoSCe"
    "NFQWcZtPFa2keckk8WOjFLOIjHc1WDspGZ8CIEBNY9A9wgzBy94DLHDLOk9tBLCtBb9jgd7/7S7/4F6lP+UHOvzw6cDfcetPCgGA"
    "I6w9dap0K+4i5zUW9Fw4cXuzwA2XAp9LBZ3v9fvPy1Uft0hdTKu7WDuBbBFYur6x8bcZiu5j7MnGl1kJjqIQBdBYMqF1z0gSjTeQ"
    "zKSeCYgyXGniMH4N43v4SAW7hNx2BzqXBHXyHXYaqQB8dzH/1dd3Vv6iL+6AgihqARDE9li9B6B57hogGn/FFgyywBQ/EJka0f/y"
    "m7p44mlRwVe2nScvALBvp3u8Ld3Ag/OmcXCNeUSiOser4t5mWpTNwuGkwKnE92sWY+2/RyzMg2X8AHAo0Pm/nekP7Or8a67Rpe9f"
    "DP/bjc023Irn0rOA6ZWK142c86lwHQ2QBrBzwBf+CViH2BXYReVU57SxLLMKxxVhUvC7fxIn/86pVLzDyu8u8ML1rlRTGXEa/Kkj"
    "gFJC9T4WBJke4yvzqoWwJ1OAWtsO2oPJHPjVt2Dhjh15GiVOwB8AGwuRT62wuTVRALXRxw802gYZuG4DpozbVJN9HuI7Yvoj9bd9"
    "l4snvjpsKtoe40dyeH3y+YveoZnom8kKCxoknzhnbZpFQNYJmshEO1DSpAI6BbDuxyi/+Uhu/z1oDqDpkD/WW/4PK1RO/YUfrvsB"
    "3JvfDazH1vWGEe9RntibeukMeciIOmKDzYcwPVfeCnwiPt6f1+vt3wOev9E7J1Hzr6HJpwLIEvAF1JN/TLn+yZ3OcTn9Yxe9Gybu"
    "v1ZOoGrbQQmqVGIiaC6raNJ+a6NvRgeJtSiSi+GQ5tP3x2mUilu3GrdGMzsyIpmFwIpBLORXZXQxIdwPKUk4/YVxaaYYiBg/gO2V"
    "9Hd9D8XJLwF+uL3GX81b9Pv7WM+nzfvS2cBYhGz2QxrKBE3BkclFH42x5SoJCOKmXUjuwR/+Rlj3Luc8gvP/B8MBJOPXy6dm/myZ"
    "4q1rXcGb4P7ot4Dv3dco6L2cEGZ30TfDFWmApzrNJYh+Xv5W4FtJxPNwsa/qg7sU4EjDWvBK9FPD6T/381j9P3tit8Q+Jn+lc86U"
    "kXYaNfygUlNSGVV9ascijXXb9WhwIvro+OhxKh5SgC6B629E8dXmabijkDgBRy/Nfo/GfHeZtV0BvcQ2poSNuLRCZkj6eKYyMmtM"
    "CKcEviOm5+jX/5TFyS+Cu7wh373NODtFiuw924TNPyNTDRo1tf0bVX2pBUeNmMYuoMbkooxrHZo6QmAuwILwkkd6++9BqQHEENZf"
    "PjPzu/s4+d2FssAGuE/+CvD/tsX4U1X5i1n29Gmvxy54P1KIZR3mkYRsDCKeDoBdDXRWEqetLwu6WKRzrLj3aoD+ELj4T+OiTWno"
    "/r0HWNVVPn+dK3xIMViF9kn/T+MvStRsvnTyAxhr/2nD4DEmG0YQ1CkYS+CidwCzO6L6fy+HgJ8nPrWbtUcvuIJgFQGEaR4aEeHE"
    "VGBVF9AOpEPqwrUcvfo4uG9uTr57228ZYAp8QeldCuJlnO7TGFKqSEuYmPJPAiX1fiPG+kW6/nGuwRaku13dpY/09t8DHgGkcPDb"
    "g8GbDvT23RiWGLG8+Ur4dxGQs7eM6TeGVJR7tM1O63ntlIDzCIlstMHOArD+Z8Bn08aft2f9I41zR6wP676bgz8VceeucPo3TwAD"
    "QI61/WdDud8idZgKjHGt+NhGWjZO9Qk1H9RcAzYeh03+Zphg80s0kzTkHYoU4fxo6e41S+RdVky3ovIGszFpz2fa6W3jyWEE2hFk"
    "oJY/88WrnwV36Y4y/obq0nRGfdYGVS8Ti0qao7/Nar9pTPVJI0owMJVMWLOWEaMK5jDdgvrz83eC9t8DGgFUJ/Wg+4KDxb4HS6Oy"
    "oO/dDvcHvwvctP82rExKvP9/AHZZRnPirJbeRTKPp8ALNQPyEXDRH4Y5/kwAt7flqYXzeQEUEjsF8TSmBuGPu34MfHEz4T93sebl"
    "6kuJwz22eX7XK7dThS0ZvhkX+cCmW3I59jwCgppB+hnk2m9g9O0Yrt8vN2NjuOnmGyAXzYg9bSN9QdBqFR7Lprp6Au2IGKOw17I8"
    "/ZkYXXRPOn7bWJ8wAPyLu1NPU+JRBXVoI/uPTZYi0BAmGa/mS2QwJomw1ApMG9vSnoI0i9wjzEby2+8NvBAjrQPYcWH/hwb5k59s"
    "O/9mFsv+SH3nbui5zwc+uh2FIgPAH5MPXjlDHrieukDAhkUahEKkBHg7+PFU/HsPsKpDnnyXet8sFGpdL8iXgK+/NxSAjEzIfndF"
    "TlivZRTiaO7LrQXnkiKQjinUNOTB4kN1fA6l8ViCgPYBq9DPxF709lbSt6jVthZ67kEmf41RClKenHj9TPOAgT5nRQTG9K5H8Zaj"
    "yuHHd6TxN6O7XdB5jlGXGciiATLEE77ZAjQyrvHb7P+n/wjH9xyycYzEFiZLAdZ7/+Wdof33gKQASTTzrD72Ptb2/mV6ye0z9Kob"
    "obd+G/73ZfvaLAog28PI6wtf0oPiovF7EaWgt0he+4Ww7tsIwOfnvRfnwP6L5NBFclBZn8qiAOeAT0+E3AYAThjMvCQXHjAkl6Qa"
    "L5Y0JhvH4MMaT4+k/y9Vdb+pkK9jN9f46G+EtcBoPgp/PAC5qAqALxRzXyvz7NqOsT2haMiLozRY6gwImBuDXKR/fTk680nl4r/u"
    "aONvFnc7wLPnvWdaMpxckImaPUZMRVWuL2ng9DOoAFYpQWNTcSz6JT2DsPF5CN79/Z2k/Xe/RwCJ6LMaWP7abObf9ix51KzXWQsu"
    "Wwv+2W8CN23ryZZSiq9mvWf1qM9cVDdiFIdQEKWAljQbgc99FJj9SPg9uYo4bcm7Kh8vUQ/+EOgOgVu+BVwwkf+FMVSRly95hzIe"
    "DjWDLxQCm3wAoJ5FHZP7jjl/VBuW8ZO/eoxmwCCD+f6FcFfI/Rj+N45/xvdi/nRx5+9izbvWhSnHWt8vHpmZEXSB/vV+9AdP1uG9"
    "Kvhu78Hx+c7Mo4U4fMi0a0Ea0XsQIREGzQFgU50/EwVLZNKW0/QikCjN2hXJ59VfeWbY+Cw7Q/h/f0YAAkD2B3p/tGz6b/ajfdGw"
    "9HO5cGYW/pvvhv5bSr22MTwkAOyfyRmZuqwEfFVxD4esnSeG19eDP+4L6Dwmox67Tn2hUfarUZRTAewS8F/nNpY/pBvhX4A9LHj0"
    "ehfC//HNPYj78tgg9kz2/etuQON25MSpDwRNQO1CjIP93PuBcktkv3eczwau4+gTLjdLfcDmYFLbBYzQGsMOpH8Dy/91uA7/chvb"
    "tlvc/jtYzLHUcqWHliYNGKdKf3PNWC3iYcLAUuAvxMlFYGLuz0pULU47CyScELPCR/z03wPiAJLh/NvywdsPRHaGXxotKjUr1Jc/"
    "h/7xBcBozdYTfsZOhw8C+yyDvHTOu9KnBZ6MuTzZXQSuOBO4Io7x4tGZOcmTM0vh4JfmqK4Po5+4M1J/m+E/AXlqb+o54v1eQ2oh"
    "E7l76j+JbLrWK7UJI+tPBVSAqhVXYZw9GNOH3EPm16L49AMZiqZ6x/OXlr43zMzlg27WtVDNpGIF6rTK4FZXnPNEt/jn96XguyOc"
    "UR947kg9Jok/qY9vmjccEiMRIhKGAE1sBhlh2vEHK0QWQ19bdQNgl8DyJnUX7yztv/vNAaTi2UeXdV/4JNP5vc7QuZLqc2r/NuAj"
    "LwUu5jYOhjRPh6f0p04eUHcvGck8qaAXNnLIxmDMKTS1OfnKdfRV8a15egvQXQSuvwL4ykTFnQJwlZGTnSvTjWkmi3eNegAUJs39"
    "x1WAWm0BHu8EpNRBmoQh7UJ6OeSKN4SpxQeaiWYA+HVafpy5FQapD3aMuOVZNnUL9L2HcunsLVHw3d7D4z3AKks+a6TeZ0nQM57g"
    "hmC1nETM5ExCMmymNAAhFRADGCvGBA9RKQXDAt2C/vrPw/1gIv1rHcDWns4G0P/TxUFHZ92/nFlyuxSuLCHs3k2961vwf8btl1FW"
    "ANlK8FcK55hO/1jQow/SWRtvBD6Xev9fzXpHC3DkRupIYvjfUIXRPIT/F3wMWH9eDLmbkUamOH6j965OhdNcf9ruA7io7Z+Uh1PX"
    "fLL95xudgVCuSr9UWAA6FW7pLz5IoagCwDfmZz+9BHOzMbYnIn4m70zfIvzgY/zc1ij4bhOS+Mcx3WVPNcT+BEc23FfjbT/UVOWk"
    "RmxDBsjoBMSIMVZEMokKx6k7YESMNcYYI0agXcIsEZf/OzD3SJ/+u98cQCLz7AP0T5ya+fO9R3iSL/wiIegoOuug//o24BfYjv5q"
    "LP7xUts9duD9U4feDYPybiDilcEWO7PAxb8L/ExjkXNfwSkK7ZSAT4W/ZJQCmBHg7wI+22z9VJFGd+YFXfW7L1FHabov8sqqcd+4"
    "aRiN+YNalLIxltac/GOcWA2bgdOKTOkIZHbtpjTkBwSx7mHeBqydV5zfyzIzEJm+yY0+dPDShjdtqYLv9iC1/1ZAjgfVxAgt1iIb"
    "i1WrkeTYBowfpukUwglfG3/cRhTJPzQCpir03XQXN+pXbQqwLfePAHzfsqk3HVjaV/rCL6mBGEFnHlx7BfhPDcbftt4cBICDMnNG"
    "R31WBuHNSlq7BGQhiH5+NH6L/xdg1YB82d3qPGK00FD+UYTq/8++CnwD44s2GW5EfelCrP7XdYOk4BsmDolNBD4klKfjrj82+QaC"
    "ycfH1WF+AHS6It96I4qfPliDKGtidHOjH36s0+vKbeCnDyrm30JU28ruT6ckBvC/BXQHmXnBknqG/QRCE+W+InefAqiJvP6JFeVR"
    "jUjGloGbEBkwA5gJNKwlE1pIVoAbfobysgfD6T4iHEAKl/+0nz3tSZK/Iy+9UYSdVz1lvo76obfGHXzbelOnn/Hvvd5+UyIvnveu"
    "1FT8Q6X9150Hfv4V4KIkJPqUfOoEEgcskKNG8Ti1AWlDBHDBRcDCZPh/Lnr7GfC4u7wruenUYNojw3Sym2rQmdXaybo9OL7imxMp"
    "gQMwBYMO5QKg0u17wHFKDO/vGNof/2Rh4Z/+uZw7A0B59jYWbbc2iiSAF+dTjzMwj3OqRVNwNXH8gwDJmNRXrAcQtiFUInFi0cZ2"
    "oG04DJO2lkC6S+TVpwPXCQIzsnUAW/mm/W9ATwX2ePnU9B+u8jhIvR+RKpaab6Te/V34f97e0z+F5E9T++q+6q5DovANzT8XTgW7"
    "EHv/MS3EctVXz6tPS0HGKlcCmCXArQ3h/yY/6wld8wIhd10Cq+p/45RnbP/V1XyJI70iopDq5G+u+apHf8P3JkcikDwXM7sujCFX"
    "un0PAggAr8XG9UcUc2f+FTCHBy4aEQA4oNM/PvecUsCZsUFeJOJOzflHY/1XYyVZxQMwKRowYk1IFEw9FcgOIPP0/wXA64PkdB9M"
    "ZDviDSPQfeMuU29/lMMLUZaFgMarakfZXwdd8wbg+tdvx+kff44eBnSWC06dL0uWjZ160bDsElDcGib/IID7NLqPstQT7mI4waMT"
    "SJ0AGqA3An7ydeC/J6r/CgDLIScuaglOJIZaP09l0L6aCCREgj6gayRHY4ra8R5OwysK8X1gYICLXo3i2ocKEYU1m/aBCosVAGaA"
    "EwpXji0frR2ATMwBIEmSNVV/UpdAokxRtWkmdgoBgRgxXKL6O+H+K6Y/Ox3M9t4gAvCDKzovfDI6b80Lb0kNGzCAbCO4+CP493E7"
    "Cyvnxcrs+7rd4wbQo+bUD9MOv9gBUAJdB3zvI8B3U+//8ExeJaIrC6BIVN8ULXjAG8AsAl84H1icCP/5EeAAq/7oDd6VMr5chDq2"
    "QUiqImAV4pNsSoGzkQ40r17NXiemgpn954MZ/m+uKPhAGX+67v+IwZ7W+aMWvXem1u0Ma72NVEtJxleTMxb4EmU5FQWTI4gbD9Oq"
    "cIEYESLLekOLW78G/9+xxqStA9gK4zeAHjKDXZ7a6b91xUh39aVzVIoHfUZ056HfWA18P95M23xxU/FvX2avzZyzvi7+VZN8Nmz9"
    "+ewVoSOI1UBnIHzVBvVEvRqsWrTJEDGUa+PK78nw/0jTfYFRv8siWTSq/RWJJ20QGp/rn8z+GxXrMcMfYxJSgG4GWXcnyi8/yOH/"
    "g4Z03Y/t957dAfYu6QsDI5uM7QoqYxeRTSTK0lBG2HZECsixlV+1c9DMWLtIueKcwP4U2ckKgNudAhCQv8sGb9lvKM/RolgiYDyr"
    "qjbuBj4ttaPx23Ey6L8Ce09598KN3rsQzktlzALkC+CGa+vw31+K7KiM/oi5uEQiVf99/T2DJeC/Pwx8TzYT/s/AnLiorinVrXUV"
    "v7nBJ66VrusDkWgkSZ8+CQPGQmFFREqKwDoN6fRgLj0N/qadZQz1njAtOE5Uw3quWtgjrPxtnFqp918P+TTm/6XedYiwryBMaRtj"
    "4m6Q8H3eYYMbXYTtvEd3ugggkSX+vpcd+yTtvr1Taubr+VgK0Zkn7/4x9EJuZ2slnQxPN92TuvR7LkFHHiKN6rnmQcjx678PXMvo"
    "1A6ycmKh7Izim8q6Ny+RCCQbgS9eDRSfmAj/P4zuQUZw9Hpqibp2gObKr/H/H48C9B5THokVgXoJdQkgh6CA/Vw8/c1OaPdiAL8a"
    "6PREnrmonjZt8mzk+VLJgEfjT8Yek/9ayDT2/GMBsNphZkIqISKgtdkCdelWt/TNZvGzdQBbVpDjs4CZY/PBmcs99nCqBZTwQRtH"
    "u0A+hHznjcAN29nPFgB6HJCttOa1iyQdJFb+GfT2QSlDtJFEP/WdQN/AnHQHVdmYG0m7pDSwBYc3xYr7VfHNPzsW5p5g7HNJrhyC"
    "hWkw/jgW2I85REpcr8UGWWU87A/3IRsTgwipSzeHue1mDC8EgON3wlMovUdvzKcOgeohpfrCSFBcqYp6DFX/DECOapVP1fO3aTQ4"
    "aQOIiBgTDd+kXQYS/1ZmeWcevPavgJ/KA1vofHinAKlC/fGp3kv3h30hSzeiajASQlONdiP0y9sbWsXin78w6z29L3zaBvqRQIyP"
    "M/ceQoLdOeDGbwIXpNf2Hds9rgQPW0eOUv+edVU7LtrEty4GrpzI/ZQAVlo5ecl7bF6wA5t8HRUhiON7akVCAlBr60vTQSigy4DO"
    "QMx/vZG4fScO/wUADsry53QUg3liIY+sw7BybJzoE00bIcePnP8kCBqHhm3KGaShE9TQAu96lTmnl10KDB8AwZVHRgSQCn8nAMsP"
    "7/bO6HtOKenDVujIrADMvKC4Cfqt7Q2tEi30IGtemZM5AS+NM9iDqgK7Hvhi1PzPAGA3Ma8ZkabctFgIAdgLRb0LrwDKyD2vwv9z"
    "0T0wFz5zPWvyT9PoZcIh1L9gtU6jfoVUytj3cEz6uwAwDQtLno8du/Xn4QYFgCmYFzivie8fjB+oiD9ZqN6LjW2/VPGvthfXXYBQ"
    "aU1SLfU6oCjZJlI4h7vLpYuxk2NrUwAhgF9f1nvRXk6OhvejoIJTNWRoYPIC5uYvwP1sexxAdDb+74FlUwYvn/elx+QorsAMCbc2"
    "zv0DcB8A9lT1L7yD3pkGU9DVRUNbAMN1wIXN8P/4eC2e2DUvNNRVw7r6r9rk9m/G+CcEPZpOgs2VFZyQprBgLxO57XbkX6mDgp0v"
    "/BeAfwXsbpVHjLxzWczZjQiy2AsM47siViC2Pu2l7gbEzYZBwyxsD0gTBJUmYBzAMiafI9d+yxffAXY++u+2pgBiAD0cmDpcem/u"
    "jfxUSS7EPQ3pFKQVkznqDf8MrDfbl1sZAv6YvPfivvePWa+6SIldhvDzNCd6S8BPPhY0/40A+k2TP88Be81SFwxg604BU7uwPw9c"
    "/j+BKyL1k83ce1r50o3q4FENx2w29N9cFJCCzYYTMASUYdhe6hueooBfBpN3Yb5+ChZ32vA/iX8+pz/9rFyxV0FdyowxaapPGpz+"
    "8dM+vq9SU4QpacNP9cW4YaF5I1KNmHyR/MHvBlUq2Zm7LmZrPDUB/J+pqZfu6nAMvS6BdX89jbhaCAqRGxFOXrN9hwOwDDilcB4a"
    "JLibo7XsAaYELvg2sJR+lxmYU9ZT4SDwdZ8+tOQEmgMyCsU/p5uQf3oHWPJZ671LoiHUidB/08/TmoyJVVP1R9LWFjTWfxDADARK"
    "fnJnDv9TmrdS8uO7hEAMjYhkkb9vwurxaPykMaEmEI0/rPoWC9i4vNzY1AeMhQET3vhwhRUwmnmPjeXosu0ohO90DkBMsLv8MOm8"
    "ftqx50lVqZq1oQ1jSGstTNZduxlb2RrLNwLoJ9E5pKc8YaNqUUBMSYELsllApP7eEkU8BXCfBA7O4I9dT1/acfZeWthhR8DwNuBL"
    "zdDv+EgxPwJ8bq66iwbJ8E0owM0gQCbiAG5SKZDGFrpg/PE5JUYi3Q7klqtRXLqzhv/xvvKnA70psceNVBn5+oBArEjYPhQr/sYI"
    "BUojUCNCMSaIgJm4MNwY0AjEGsCa1CMEYzcgVgtlXrW8rSh3WvrvVjuAdPp/qNd7ynKRZznoSKvqCuuISwDJM2gnH+6IqvARmXnN"
    "DHVZAS3juC+cCAqIOqA7C1z+a8Dlifr7RJiTp6krDFjYyGKNdFw6EfVAbx74wX8CV06E/0oAU0Zesqg6xjPHZqr+2sjt6y01NRGF"
    "zQGhie/PYvV/BiYTyS56G7D2ARaheMhEG+m+OnWw/LCOmMepuiKXOMAf+ndSz/WnAz0YthiJJ35t6IhfgxgS4iniKEIKPMR4GnGF"
    "FZ0Hr/tPjL4fIxBtHcAW4nDbfdkyz1Ve1cGEoy30XoNIM2HEi8AJy+25KQzg/wqYWgW+pqDTrAqf0xovYQGRO4Dz0JD9WgWcPKSy"
    "C0gGjOnGOZIOkLuA/7wCKBP5J+WAf4epPVR4zJ3wTuO3yeaLoGzONoxvpEkMtUowZKwtaFERWKQvlkq5X5Z+3sNzVi10PHSKXgIA"
    "e0vnmV1F35Auq05+qRh9IrXBN+83pJM//nsM9VWFHhXlDx4ipJAEXKmQeXVXvB/YuLOp/2xTETAZyHHA9K6QE1h6cuwcaY5rEk6A"
    "YvtuaEPAP7s7ODoXPmbBcTHO7KsDUAYtvWwErLsa+Hx8Kf7CPD/CKJ68zutSGLWFnyjgmXlg3XVR+POq+o03APyxpnieJXabBRbi"
    "xiBtFvpSNyH8Haf/GlepIhIA4kHxExODDeP3FuhOi9xwE5e+UX/bDnXqzcCjEw3fI3QeH0onHgFg2sgxvnCASfv64uQfGZkTpir+"
    "hcAzbvUzUnGEKdKYtE7PPTaDKQJBBu3Ol6NL7kfH+4jrAggA/lq///ge5HEOLKvRHpMW4lR9mXDjq1u+meh5q7Cn5690wWwJmELc"
    "wxVPda4E5WbgS38ZmIa5AOWjYFYrdTAbVF/E1AYHBTAAMAK+9U/AzyYqvwQgu2fZG6bV2+U0ywRAdHPVcakAfFr3TSZOwdgGGhNF"
    "QYPsWGBGptkBH3vXDqKrAGOJi18LrN9B1X85q2ZcpufaPV6ChfjxkCK6pPfg94HlPfDwJedUo5yvFTDEk1DEQ56hp8+oD4KU/8PA"
    "K9SxqteKCT4gRGA+yC5oYHuJKdSvv2rkLtve+3NncwA4yNrDO4plABZTbAUlK01sgBLoWLSQ/RAFQrf2RpbACe9vpPaWFN8uxRaW"
    "zDIgM6B0wo3cFfAjjdPTrgd3XYRctgymBCgu7ArwhHBa4C0xswj9WNOpxZ+nrwOmFnN7m1X7xb1sXnol1HsHhq2YFpXoiPNASfEF"
    "IT4DLKhh4AemEJjCG6MFoA5KaNgSFmWBfSlQFVtmgNys/rOxELnNOAswVwOyBvCxnpHvDTx+BKyaA24pgBuC33voIbX/ntvrPaFP"
    "v19JjigGnkJLSmZAyYxN3F3AiJGUFxihAUlfxqGwQLdkKh9CDMUCMFbgCZSeKEYGboNzPzwdxc93ZvrvveWJ91iR/9H0ir852OGd"
    "zrv5mIQBUf1WqqKMpbWmexv8j/99dt0r/gy46axtEwKZrL81peG5maq57ETeXFYD5ryGMu9RwK4d4OmLwD4bgWvmgO+tC0o+D1kk"
    "+u1/T82cfUg+OGtYOLqYqlvQiZGhtzLyRoYkS0BUjFE19F6wVEIXlLLoDRYJeioNRLqG7BtKH3FpkKF0MkiXZKkqK9cVxYefsTT3"
    "Jzv71OWWRgCp/Wf6NIeSGkOxuggQUjJbhcEi0Bkx+zyu2z0Eo9FNZ4dq+1bfHxOeSXkv3iE9XpGWQdzzRN49eX3ec0H0flvLvTWO"
    "8SzAPB6QUwC/JmxAxyuAo/qQV8yDUxuAy4bAuTfUhv9Qd4oKAHc5veQqM/xlLlwsRZ2q9yORcr705VLpyjkvxRzcqOigLAVaADpn"
    "UNxu4IYCf1OB0UigfUD2zzDYz6M7UHQ78f6eIvJ+iTwHdAXt1Mjn17Th/xY6gNQHPw4YdD32dKSvhiuqLYuVwEIMzYzPDLt7drJj"
    "MRpdvK1FJ96L8XEzbyAnjHtrw7uH4mnAEN6b14QQXwFgN2D6JTAnGcjLCRQF8Pk74c+PZKjNFQEfqqEnAeDFo4VLMMIl9/kNW7B9"
    "8Dv3+YhauL0N/7e8BoCjptGzDtMMgnfVmpbQorFk6M8KjNAJRkJwv6z77N/rLDxaClxz1rbrAe50b1Iy+tXViHG4Y89E9uzl4KsX"
    "wcOWwOs3Qv/5XODSZoRwzsOQUMRxykWqDwColaDOvocI6h4iK9nM19Lzyur7canJI64GkAY1fmcau/6u7nLZjPcH08gQRkySVQoR"
    "gFEaeAdxBEpv/GhRMfy+W3r/SXML/8C4froNu7bY6AEArwH2OxDZKX3BrwDIlfzSzfD//u/ANenNezVg1zwMTvwWD+MI4Ip5DN20"
    "zBmThW3KaUdL2MxABZ0jhgS9N3ROMRRweEDWPeHPpv1/y/zwssYJ1aKR00+e9K8Ddj8C5iW5ZKcOwSeNgOvmifd+COXH7wjtPJwV"
    "6xXnALpmJ51jb/EAOIBUdr8UWFgSf4O1naOUGkp9JojbeOjIEaUXlh4sVFGqoFRIMUO74nl26i3FtK47Z7746VnbJw3+sI+2zgq7"
    "EQQhIqquw6nAHofDHL8c5jQDHC+CYo76+VuBc/4eLukq4DzAXrWVxcMWLbY5BUg5mgD6rcHy3z+s1//znBiJAVRYUNU5YuiFzpOl"
    "VylKw5GneEIcw/SuWavFT86dXX/WPwA3NyIB7iwGvwbA5Dbk/wXstwfMc6ZgTjGQ5yvQWYRetgD+y7nQz14JbGimB6e0YX6LB9MB"
    "fDTPjzpuesVndrH5KhX1qloopfTQ0kFHTo1XoFTBsCCcB5a8QEFTForiqsXZC7/olv7zo8Bt6caOP5+PkKJM84SHiVRk1AWtznHA"
    "YcuRvSgTeanCPjMH7CL8DUvEp28BPvKnKL/fnvYtHlIOIBmrAOZ7Myvee1C3f6ohh1HqWj38yCmWvBjnwVKJshSMSupSKRg66lIB"
    "MxyS83eXo5uuWpz/+uXAT78ArG8+/8SLekg7hLjmTGIOD0wU7xL+AjjwIORHT4kcb8FjADkkI7BecMdG4FO3UT9+Fty3EXcZtKd9"
    "i4ekA0i5+7/lgycdPTX1r7ubbF8IvAO9V468sPBE6YiRF4w8dVgKlobqFkvBYkGOPGUkIpZhTKcQa9ett+XX/wLzP75iPTZOGlh6"
    "bWeHDz4IXQTheCkkYbNtpHcC/acAB+yK/AgHfVoJPFVhj1wJMzAimKW/dRH6xbXgJz8Jf9mlwHx72rd4WDiAZirw+cHMrz6+2/3D"
    "aWMyr1jyQucB58ChI4aOKErxQ0cZlmThhENHKQGlhdgusqmuwbIuZIWI5AX19jn1P77V64+vHC1e/bGyvPkXGHcI6YVGdp+sia97"
    "dcMQz67/vlcncXbDsaypT3AAwCWAHB976fcWhZwFTD8BOGA32znYEE/MaY8owUMK8MApyoxAsRbAEvjTEriohFx4CYrLPhTz+mT0"
    "QLWQpD3tWzy0HUA6EQXIzh8Mfuex3f5rp0R8SQxLaKlA6ShFIRw56tDTeEJKhmEMEjA5JctEel0j/ZzSzwTdXDgI6l6Qode7F8Bb"
    "l4hfzKq/5ubC3fCTkbvhBxjNfhW4+4E0lNVA51hg5hDke6+y+T6Fd4d1xByyBOwnMAcpuLsRWTmAoEfBEoh19EuL0CsW4C++E/5L"
    "fwP84EZg2Bp9i0eCAwAiMehQoPM/B4NfeVzefdWMMctADEvAUViWxMgTjqD3YryBQCiZFckskFlBNwenrCAT0OaCzFDyTNDNgUEG"
    "M2NhpyiUglhYUr3TKe8uyDvm6G+dhb9O1d26VOri0HDWiSwYY4YbnVuaEymGxrgFY9xaM+/dLHQR4MqVQO5msgO8zzuqnYPIzoza"
    "5cu6nUFW6sApdsl9uXJKzF4O2FvV79URu/+SyLRXv5Iw0xomSuEZ9OWsACWoSl5fgpeP6C+9BfLNX0X546ZxJ6NvGWgtHgkOoHIC"
    "BPC3veyZh3QGp+xh88O6JpNSdaFQXSLoEJdnZsYaQ3SMmE4m6GTU3AoyC81FYDOia8V0Moo1gm4mpiMUmwk7AtOzQBcKG6Zrg9F5"
    "sATUecLHSTCvpZaeUBpRAl5FHIRBSpxiCGZU5iByUeYGHADSMaSQgFLhSYygGJFwIj6u/DYWkK4Anuo8eKuKXAXodxeNXvZT7y9/"
    "W6OgGdMlu6Y96Vs8Qh1AMx3gm4BVx033n7e37RwzELu7UAjQCahirDVknovpWJGOJbuZaEcAa0SyjJJlwo6lya2ga8V2DSUzwjzO"
    "G2eGYkgNe72DyIuAKlQKSJCBZUylOIWUgEQ14EqIE9Qk4qEavJN6pfegamxD+iAhbj3YzRHV6MglQG/2wFUl+N05+MtvhP/Bm4A7"
    "J+sjCJ0B7iQchxY7uQNIxbCK2bcaWHVEr3foHnl+8K5WDl4Os/8A+UxX0M3FdAyRGdHMQDMD2BymY4SZhelYSNeK9CxNbkStBEk/"
    "K4SNG3bSop0g8uRIqoYtxJI2bxGqAgUZlYMZNxVTqAxTMhSKGA/JqMgtKBkAT48SKBx4l4Nct0T/oxL87wK48gqUv/gDbLZLYda0"
    "oX2LndkBNIyh2bs3p05ht6PQPfQA0zlid5s9YRpm754x011BRwQmB4xRsUaQWSK3xvQtTccAmRFmImKhsOHJfdgCoiGaVg0OIJz+"
    "AIVk3E0mgLiwq0DCaQ4rhLEgLIASCicoHTFXUm8tyRuWBD9ydD+7U3nVHXC/fAtwx2Z+R4PI6GsNvkXrAO7FEZixdVjI3gnscWCv"
    "d8CeeX7IjMh+Ayt7DJDt2QFXDsTs0hezoitmOqPpWkFmxOQGRgwVEk9+aJTZVoRFXaoQr/XWFxIORCGAN+IBlM779V5wl6esn9fy"
    "ZyL2hkLdDXcYd/28c7e8C7ijWaFvXpC4MCT+Wo8YpmKLFvefA7inGsHE1+0JwPRTgF0OzLI9VuT5rsvE7jUl3LtPO9Oz2bLcyjQk"
    "6+VELxN2jUoeVjsEc1TSaVnMOdX5wsisJ9ZbwUbnyvUb6G9fys3dxtv1a8uFu/4HsP7mWigD93SyXxL6/9oae4sWOxgMHHnDJNO6"
    "bU5KtufnM8h8ZwTseYA9azMiFC1atHgAIo7kEKJTmPwQ1ru0NvthaqM20bAtgexrDQNn/fytkbdo8SCkAPfna2tD9BYtWrRo0aJF"
    "ixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYt"
    "WrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo"
    "0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFixYtWrRo0aJFi50Y/z9HyshbtzqIGAAAAABJ"
    "RU5ErkJggg=="
)
LOGO_IMAGES = {
    48: (
        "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"
        "RK5CYII="
    ),
    96: (
        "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"
        "ZvJH4/H/AJlmxl80i6VVAAAAAElFTkSuQmCC"
    ),
    192: (
        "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"
        "iqGMAAAAAElFTkSuQmCC"
    ),
}

_LOGO_CACHE = {}


def logo_photo(width=None):
    """PhotoImage da logo (cache). width=None → ícone quadrado da janela."""
    key = width or "icon"
    if key not in _LOGO_CACHE:
        if width is None:
            data = LOGO_ICON
        else:
            best = min(LOGO_IMAGES, key=lambda k: abs(k - width))
            data = LOGO_IMAGES[best]
        _LOGO_CACHE[key] = tk.PhotoImage(data=data)
    return _LOGO_CACHE[key]


def draw_logo(c, x, y, s, tag="logo"):
    """Logótipo da aplicação, com largura s (px), a partir do canto (x, y)."""
    try:
        c.create_image(x, y, image=logo_photo(s), anchor="nw", tags=tag)
        return
    except Exception:
        pass
    _draw_logo_vector(c, x, y, s * .6, tag)


def _draw_logo_vector(c, x, y, s, tag="logo"):
    """Logótipo de reserva: M itálico vermelho com rasto."""
    pts = [(0, 1), (.10, 0), (.30, 0), (.5, .55), (.70, 0), (.90, 0), (1, 1), (.80, 1),
           (.74, .36), (.55, .82), (.45, .82), (.26, .36), (.20, 1)]
    flat = []
    for px, py in pts:
        flat += [x + (px + (1 - py) * .22) * s, y + py * s * .9]
    c.create_arc(x - .18 * s, y - .12 * s, x + 1.45 * s, y + 1.12 * s, start=15, extent=62,
                 style="arc", outline=ACCENT_D, width=2, tags=tag)
    c.create_arc(x - .35 * s, y - .12 * s, x + 1.3 * s, y + 1.12 * s, start=195, extent=62,
                 style="arc", outline=ACCENT_D, width=2, tags=tag)
    c.create_polygon(flat, fill=ACCENT, outline=ACCENT_L, width=1, tags=tag)


def draw_curves(c, w, h, kind, base=BG, tag="deco"):
    """Curvas vermelhas abstratas, muito discretas, com um leve brilho."""
    if kind == "tr":      # canto superior direito (zona do cabeçalho)
        curves = [[(w * .48, 104), (w * .64, 84), (w * .80, 54), (w * .92, 30), (w + 10, 8)],
                  [(w * .60, 112), (w * .76, 86), (w * .90, 66), (w + 10, 38)],
                  [(w * .72, 104), (w * .86, 88), (w + 10, 70)]]
    else:                 # canto inferior esquerdo (barra lateral)
        curves = [[(-10, h - 24), (w * .28, h - 70), (w * .62, h - 140), (w + 10, h - 230)],
                  [(-10, h - 96), (w * .30, h - 140), (w * .66, h - 210), (w + 10, h - 320)],
                  [(-10, h - 150), (w * .35, h - 200), (w + 10, h - 380)]]
    for pts in curves:
        flat = [v for p in pts for v in p]
        for wd, t in ((7, .07), (4, .16), (1.4, .8)):
            c.create_line(*flat, smooth=True, fill=mix(base, ACCENT, t), width=wd, tags=tag)


class GButton(tk.Canvas):
    """Botão com cantos arredondados, gradiente, hover animado e ícone.
    Aceita os mesmos argumentos que os ttk.Button usados antes (text, style, command)."""

    def __init__(self, parent, text="", style="Ghost.TButton", command=None, icon=None,
                 height=38, size=10):
        super().__init__(parent, height=height, bg=_bg_of(parent), highlightthickness=0,
                         bd=0, cursor="hand2")
        self.text, self.command, self.icon = text, command, icon
        self.primary = style == "Accent.TButton"
        self.enabled = True
        self.hover = self.pressed = False
        self._gh = height
        self._gt, self._gtarget, self._gjob = 0.0, 0.0, None
        self._gfont = tkfont.Font(font=(FONT, size, "bold" if self.primary else "normal"))
        self._fit()
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Configure>", lambda e: self._draw())

    def _fit(self):
        extra = (22 if self.icon else 0) + (32 if self.text else 22)
        tk.Canvas.configure(self, width=self._gfont.measure(self.text) + extra)
        self._draw()

    def config(self, cnf=None, **kw):
        if "text" in kw:
            self.text = kw.pop("text")
            self._fit()
        if "state" in kw:
            self.state(["disabled"] if kw.pop("state") == "disabled" else ["!disabled"])
        if kw or cnf:
            tk.Canvas.configure(self, cnf, **kw)

    configure = config

    def state(self, spec=None):
        if spec is None:
            return () if self.enabled else ("disabled",)
        for s in spec:
            if s == "disabled":
                self.enabled = False
            elif s == "!disabled":
                self.enabled = True
        tk.Canvas.configure(self, cursor="hand2" if self.enabled else "arrow")
        self._draw()

    def _set_hover(self, v):
        self.hover = v
        self._gtarget = 1.0 if (v and self.enabled) else 0.0
        self._animate()

    def _animate(self):
        try:
            if self._gjob:
                self.after_cancel(self._gjob)
                self._gjob = None
            d = self._gtarget - self._gt
            if abs(d) < 0.06:
                self._gt = self._gtarget
            else:
                self._gt += d * 0.38
                self._gjob = self.after(16, self._animate)
            self._draw()
        except tk.TclError:
            pass

    def _press(self, _e):
        if self.enabled:
            self.pressed = True
            self._draw()

    def _release(self, e):
        was, self.pressed = self.pressed, False
        self._draw()
        if (was and self.enabled and self.command
                and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height()):
            self.command()

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            w = int(float(self.cget("width")))
        if h < 10:
            h = self._gh
        t = self._gt
        if not self.enabled:
            top, bot, edge, fg = "#1A1E27", "#151922", LINE, "#5B6272"
        elif self.primary:
            top, bot = mix("#E8202F", "#FF4658", t), mix("#AE111E", "#D81A2B", t)
            edge, fg = mix("#FF5A68", "#FF9AA3", t), "#FFFFFF"
            if self.pressed:
                top, bot = mix(top, "#000000", .25), mix(bot, "#000000", .25)
        else:
            top, bot = mix("#1F2530", "#2B3242", t), mix("#151922", "#1E2331", t)
            edge, fg = mix(LINE, ACCENT, t * .65), TEXT
            if self.pressed:
                top, bot = mix(top, "#000000", .3), mix(bot, "#000000", .3)
        rr_gradient(self, 1, 1, w - 1, h - 1, 9, top, bot, "g")
        round_rect(self, 1, 1, w - 1, h - 1, 9, fill="", outline=edge, tags="g")
        text, icon = self.text, self.icon
        avail = w - 14
        tw = self._gfont.measure(text)
        if icon and text and 16 + 8 + tw > avail:
            icon = None                      # sem espaço: fica só o texto
        if text and tw > avail:
            while text and self._gfont.measure(text + "…") > avail:
                text = text[:-1]
            text = text + "…" if text else ""
            tw = self._gfont.measure(text)
        iw = 16 if icon else 0
        gap = 8 if (icon and text) else 0
        x0 = (w - (iw + gap + tw)) / 2 + (1 if self.pressed else 0)
        cy = h / 2 + (1 if self.pressed else 0)
        if icon:
            draw_icon(self, icon, x0 + iw / 2, cy, 15, fg, tag="g", w=1.6)
        if text:
            self.create_text(x0 + iw + gap, cy, text=text, anchor="w", fill=fg,
                             font=self._gfont, tags="g")


class RoundButton(tk.Canvas):
    """Botão circular grande: kind = rec | play | stop (mesma API de antes)."""

    def __init__(self, parent, kind, color, command, size=88):
        super().__init__(parent, width=size, height=size, bg=_bg_of(parent),
                         highlightthickness=0, bd=0)
        self.kind, self.color, self.command, self.size = kind, color, command, size
        self.enabled, self.active, self.hover = True, False, False
        self.glyph = "play"          # no botão «play»: "play" ou "pause"
        self._pbg = _bg_of(parent)
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._click)
        self.draw()

    def _set_hover(self, v):
        self.hover = v
        self.draw()

    def _click(self, e):
        if self.enabled and 0 <= e.x <= self.size and 0 <= e.y <= self.size:
            self.command()

    def set(self, enabled=None, active=None, glyph=None):
        if enabled is not None:
            self.enabled = enabled
        if active is not None:
            self.active = active
        if glyph is not None:
            self.glyph = glyph
        self.config(cursor="hand2" if self.enabled else "arrow")
        self.draw()

    def draw(self):
        self.delete("all")
        s, c = self.size, self.size / 2
        rec = self.kind == "rec"
        if not self.enabled:
            ring, fill, icon = "#323845", "#151922", "#454B58"
        elif rec:
            ring = ACCENT_L if self.hover else ACCENT
            fill = "#B0121F" if self.active else ("#4A0E16" if self.hover else "#3A0C12")
            icon = "#FFFFFF" if self.active else "#FF2D40"
        else:
            ring = "#9AA1B0" if self.hover else "#6B7280"
            fill = "#272D3A" if self.hover else "#1E232D"
            icon = "#C4C9D4" if self.hover else "#9AA1B0"
            if self.active:
                ring, icon = ACCENT_L, "#FFFFFF"
        if self.enabled and (rec or self.active):      # brilho vermelho subtil
            for pad, wd, t in ((2, 7, .10), (4, 4, .20)):
                self.create_oval(pad, pad, s - pad, s - pad, outline=mix(self._pbg, ACCENT, t),
                                 width=wd)
        p = 8
        self.create_oval(p, p, s - p, s - p, fill=fill, outline=ring, width=3)
        self.create_oval(p + 5, p + 5, s - p - 5, s - p - 5, outline=mix(fill, "#FFFFFF", .07))
        if rec and not self.active:
            r = s * .17
            self.create_oval(c - r, c - r, c + r, c + r, fill=icon, outline=icon)
        elif self.kind == "play" and self.glyph == "pause":
            h = s * .15
            for dx in (-h * .55, h * .55):
                self.create_rectangle(c + dx - h * .32, c - h, c + dx + h * .32, c + h,
                                      fill=icon, outline=icon)
        elif self.kind == "play":
            h = s * .17
            self.create_polygon(c - h * .7, c - h, c - h * .7, c + h, c + h * 1.15, c,
                                fill=icon, outline=icon, joinstyle="round")
        else:      # stop, ou gravação em curso (quadrado)
            h = s * .15
            self.create_rectangle(c - h, c - h, c + h, c + h, fill=icon, outline=icon)


class StatePill(tk.Canvas):
    """Estado da aplicação: Pronto / A gravar / A reproduzir."""

    def __init__(self, parent, width=128):
        super().__init__(parent, width=width, height=34, bg=_bg_of(parent),
                         highlightthickness=0, bd=0)
        self.pw = width
        self.set(T("Pronto"), PLAY)

    def set(self, text, color):
        self.delete("all")
        round_rect(self, 1, 1, self.pw - 1, 33, 10, fill=mix(PANEL2, color, .10),
                   outline=mix(PANEL2, color, .55))
        self.create_oval(11, 12, 23, 24, fill=mix(PANEL2, color, .35), outline="")
        self.create_oval(14, 15, 20, 21, fill=color, outline=color)
        self.create_text(30, 17, text=text, anchor="w", fill=TEXT, font=(FONT, 10))


class Card(tk.Canvas):
    """Painel de cantos arredondados. Os widgets filhos vão para `card.inner`."""

    def __init__(self, parent, fill=PANEL, border=LINE, radius=12, pad=14):
        super().__init__(parent, bg=_bg_of(parent), highlightthickness=0, bd=0)
        self.fill, self.border, self.radius, self.pad = fill, border, radius, pad
        self.inner = tk.Frame(self, bg=fill)
        self._win = self.create_window(pad, pad, window=self.inner, anchor="nw")
        self._req = (0, 0)
        self.bind("<Configure>", self._on_cfg)
        self.after(1, self._poll)

    def _on_cfg(self, e):
        self.delete("bg")
        round_rect(self, 1, 1, max(4, e.width - 1), max(4, e.height - 1), self.radius,
                   fill=self.fill, outline=self.border, tags="bg")
        self.tag_lower("bg")
        self.itemconfigure(self._win, width=max(1, e.width - 2 * self.pad))

    def _poll(self):
        """Ajusta o tamanho pedido ao conteúdo (também quando este muda)."""
        try:
            req = (self.inner.winfo_reqwidth() + 2 * self.pad,
                   self.inner.winfo_reqheight() + 2 * self.pad)
            if req != self._req:
                self._req = req
                tk.Canvas.configure(self, width=req[0], height=req[1])
            self.after(200, self._poll)
        except tk.TclError:
            pass


class ScrollCard(tk.Frame):
    """Painel arredondado que ocupa o espaço que lhe derem e, se o conteúdo não couber,
    mostra scroll vertical e/ou horizontal. Os widgets filhos vão para `card.inner`."""

    def __init__(self, parent, fill=PANEL, border=LINE, radius=14, pad=16):
        super().__init__(parent, bg=_bg_of(parent), width=60, height=60)
        self.fill, self.border, self.radius, self.pad = fill, border, radius, pad
        self._last = None
        self._vis = {"v": False, "h": False}
        self.bgc = tk.Canvas(self, bg=_bg_of(parent), highlightthickness=0, bd=0)
        self.bgc.place(x=0, y=0, relwidth=1, relheight=1)
        self.bgc.bind("<Configure>", self._draw_bg)
        self.view = tk.Canvas(self, bg=fill, highlightthickness=0, bd=0,
                              yscrollincrement=24, xscrollincrement=24)
        self.view.place(x=pad, y=pad, relwidth=1, relheight=1, width=-2 * pad, height=-2 * pad)
        self.inner = tk.Frame(self.view, bg=fill)
        self._win = self.view.create_window(0, 0, window=self.inner, anchor="nw")
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.view.yview,
                                 style="Dark.Vertical.TScrollbar")
        self.hsb = ttk.Scrollbar(self, orient="horizontal", command=self.view.xview,
                                 style="Dark.Horizontal.TScrollbar")
        self.view.configure(yscrollcommand=self.vsb.set, xscrollcommand=self.hsb.set)
        self.view.bind("<Configure>", lambda e: self._sync())
        self.inner.bind("<Configure>", lambda e: self._sync())
        self.after(1, self._poll)

    def _draw_bg(self, e):
        c = self.bgc
        c.delete("bg")
        round_rect(c, 1, 1, max(4, e.width - 1), max(4, e.height - 1), self.radius,
                   fill=self.fill, outline=self.border, tags="bg")
        c.tag_lower("bg")

    def _sync(self):
        try:
            vw, vh = self.view.winfo_width(), self.view.winfo_height()
            if vw < 5 or vh < 5:
                return
            rw, rh = self.inner.winfo_reqwidth(), self.inner.winfo_reqheight()
            w, h = max(vw, rw), max(vh, rh)
            if (w, h) != self._last:
                self._last = (w, h)
                self.view.itemconfigure(self._win, width=w, height=h)
                self.view.configure(scrollregion=(0, 0, w, h))
            for key, need, bar, kw in (
                    ("v", rh > vh, self.vsb, dict(relx=1.0, x=-3, y=self.pad, width=10,
                                                  relheight=1.0, height=-2 * self.pad,
                                                  anchor="ne")),
                    ("h", rw > vw, self.hsb, dict(rely=1.0, y=-3, x=self.pad, height=10,
                                                  relwidth=1.0, width=-2 * self.pad,
                                                  anchor="sw"))):
                if need != self._vis[key]:
                    self._vis[key] = need
                    if need:
                        bar.place(**kw)
                    else:
                        bar.place_forget()
                        (self.view.yview_moveto if key == "v" else self.view.xview_moveto)(0)
        except tk.TclError:
            pass

    def _poll(self):
        try:
            self._sync()
            self.after(150, self._poll)
        except tk.TclError:
            pass

    def scroll(self, event):
        """Roda do rato: vertical; com Shift, horizontal."""
        step = -1 if event.delta > 0 else 1
        if event.state & 0x1:
            if self._vis["h"]:
                self.view.xview_scroll(step * 2, "units")
        elif self._vis["v"]:
            self.view.yview_scroll(step * 2, "units")


def autowrap(label, container, margin=0):
    """Faz o texto de um Label quebrar linhas conforme a largura disponível."""
    def _fit(e):
        label.config(wraplength=max(120, e.width - margin))
    container.bind("<Configure>", _fit)


SB_W = 196


class Sidebar(tk.Canvas):
    """Barra lateral fixa: logótipo e navegação."""
    ITEMS = (("rec", "Gravador", "record"), ("macros", "Macros", "layers"),
             ("settings", "Definições", "gear"), ("help", "Ajuda", "help"))

    def __init__(self, parent, on_select):
        super().__init__(parent, width=SB_W, bg=SIDEBAR, highlightthickness=0, bd=0)
        self.on_select, self.sel, self.hov = on_select, "rec", None
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: self._set_hover(None))
        self.bind("<Button-1>", self._click)

    def select(self, key):
        self.sel = key
        self.draw()

    def _hit(self, y):
        for i, (key, _t, _i) in enumerate(self.ITEMS):
            y0 = 100 + i * 56
            if y0 <= y <= y0 + 44:
                return key
        return None

    def _motion(self, e):
        self._set_hover(self._hit(e.y))

    def _set_hover(self, key):
        if key != self.hov:
            self.hov = key
            self.configure(cursor="hand2" if key else "arrow")
            self.draw()

    def _click(self, e):
        key = self._hit(e.y)
        if key:
            self.on_select(key)

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            w = SB_W
        if h < 10:
            h = 600
        draw_curves(self, w, h, "bl", base=SIDEBAR)
        self.create_line(w - 1, 0, w - 1, h, fill=LINE)
        draw_logo(self, 12, 24, 48)
        self.create_text(68, 40, text="Macro Recorder", anchor="w", fill=TEXT,
                         font=(FONT, 11, "bold italic"))
        for i, (key, text, icon) in enumerate(self.ITEMS):
            y0 = 100 + i * 56
            if key == self.sel:
                rr_gradient(self, 10, y0, w - 12, y0 + 44, 9, "#E8202F", "#A8101C", "it")
                round_rect(self, 10, y0, w - 12, y0 + 44, 9, fill="", outline="#FF5A68", tags="it")
                fg = "#FFFFFF"
            elif key == self.hov:
                round_rect(self, 10, y0, w - 12, y0 + 44, 9, fill=HOVER, outline=LINE, tags="it")
                fg = TEXT
            else:
                fg = "#C4C9D4"
            draw_icon(self, icon, 36, y0 + 22, 18, fg, tag="it", w=1.7)
            self.create_text(62, y0 + 22, text=T(text), anchor="w", fill=fg, font=(FONT, 11),
                             tags="it")


class TabBar(tk.Canvas):
    """Separadores Gravador / Macros por cima do painel principal."""
    TABS = (("rec", "Gravador", "record"), ("macros", "Macros", "layers"))
    TW = 150

    def __init__(self, parent, on_select):
        super().__init__(parent, width=10, height=46, bg=_bg_of(parent), highlightthickness=0,
                         bd=0)
        self.on_select, self.sel = on_select, None
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", self._click)

    def select(self, key):
        self.sel = key
        self.draw()

    def _click(self, e):
        i = e.x // (self.TW + 6)
        if 0 <= i < len(self.TABS) and e.x % (self.TW + 6) <= self.TW:
            self.on_select(self.TABS[i][0])

    def draw(self):
        self.delete("all")
        for i, (key, text, icon) in enumerate(self.TABS):
            x0 = i * (self.TW + 6)
            if key == self.sel:
                rr_gradient(self, x0 + 1, 5, x0 + self.TW, 46, 10, "#E8202F", "#A8101C", "t")
                round_rect(self, x0 + 1, 5, x0 + self.TW, 46, 10, fill="", outline="#FF5A68",
                           tags="t")
                fg = "#FFFFFF"
            else:
                round_rect(self, x0 + 1, 5, x0 + self.TW, 46, 10, fill="#10131A", outline=LINE,
                           tags="t")
                fg = MUTED
            draw_icon(self, icon, x0 + 30, 26, 16, fg, tag="t", w=1.7)
            self.create_text(x0 + 52, 26, text=T(text), anchor="w", fill=fg,
                             font=(FONT, 11, "bold" if key == self.sel else "normal"), tags="t")


class EventEditor(tk.Frame):
    """Painel lateral: ver e editar todas as ações gravadas, sem gravar de novo."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.show_moves = tk.BooleanVar(value=False)
        self.v_type = tk.StringVar(value=TYPES[0])
        self.v_action = tk.StringVar(value=ACTIONS[2])
        self.v_button = tk.StringVar(value=BTN_LABELS[0])
        self.v_key = tk.StringVar()
        self.v_x, self.v_y = tk.StringVar(), tk.StringVar()
        self.v_dx, self.v_dy = tk.StringVar(value="0"), tk.StringVar(value="-1")
        self.v_delay = tk.StringVar(value="0.05")
        self.v_secs = tk.StringVar(value="1.0")
        self.v_rx = tk.StringVar(value="0")
        self.v_ry = tk.StringVar(value="0")
        self.v_text = tk.StringVar()
        self.buttons = []
        self.rows = {}
        self._build()
        self._type_changed()

    # ---------- construção ----------
    def _build(self):
        self.card = ScrollCard(self, fill=PANEL, radius=14, pad=16)
        self.card.pack(fill="both", expand=True)
        body = self.card.inner

        head = tk.Frame(body, bg=PANEL)
        head.pack(fill="x")
        ic = tk.Canvas(head, width=34, height=34, bg=PANEL, highlightthickness=0, bd=0)
        ic.pack(side="left")
        draw_icon(ic, "clipboard", 17, 18, 24, ACCENT_L, w=2)
        tk.Label(head, text=T("Ações gravadas"), bg=PANEL, fg=TEXT,
                 font=(FONT, 16, "bold")).pack(side="left", padx=(8, 0))
        self.info = tk.StringVar(value=T("{n} ações", n=0))
        tk.Label(head, textvariable=self.info, bg=PANEL2, fg=MUTED, font=(FONT, 10),
                 padx=12, pady=4, highlightthickness=1, highlightbackground=LINE
                 ).pack(side="right")

        ttk.Checkbutton(body, text=T("Mostrar movimentos do rato"), variable=self.show_moves,
                        style="Dark.TCheckbutton",
                        command=lambda: self.refresh(self._sel_index())
                        ).pack(anchor="w", pady=(10, 8))

        box = tk.Frame(body, bg=WELL, highlightthickness=1, highlightbackground=LINE)
        box.pack(fill="both", expand=True)
        cols = ("n", "tipo", "acao", "atraso")
        self.tree = ttk.Treeview(box, columns=cols, show="headings", selectmode="extended",
                                 style="Dark.Treeview", height=5)
        for c, txt, w, mw, anc in (("n", "#", 44, 36, "e"), ("tipo", T("Tipo"), 76, 60, "w"),
                                   ("acao", T("Ação"), 250, 150, "w"),
                                   ("atraso", T("Atraso (s)"), 84, 74, "e")):
            self.tree.heading(c, text=txt, anchor=anc)
            self.tree.column(c, width=w, minwidth=mw, anchor=anc, stretch=(c == "acao"))
        sb = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview,
                           style="Dark.Vertical.TScrollbar")
        hb = ttk.Scrollbar(box, orient="horizontal", command=self.tree.xview,
                           style="Dark.Horizontal.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set, xscrollcommand=hb.set)
        hb.pack(side="bottom", fill="x")
        sb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        for tag, color in (("click", ORANGE), ("key", PLAY), ("move", PATH), ("scroll", MUTED),
                           ("text", PLAY), ("wait", CLICK)):
            self.tree.tag_configure(tag, foreground=color)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        # Estado vazio (aparece por cima da tabela quando não há ações)
        self.empty = tk.Frame(box, bg=WELL)
        cv = tk.Canvas(self.empty, width=40, height=40, bg=WELL, highlightthickness=0, bd=0)
        cv.pack()
        draw_icon(cv, "cursor", 20, 20, 30, MUTED, w=1.6)
        tk.Label(self.empty, text=T("Sem ações gravadas"), bg=WELL, fg="#C9CEDA",
                 font=(FONT, 12)).pack(pady=(6, 2))
        tk.Label(self.empty, text=T("As ações gravadas irão aparecer aqui."), bg=WELL, fg=MUTED,
                 font=(FONT, 9)).pack()
        self.empty.place(relx=0.5, rely=0.58, anchor="center")

        # ----- formulário -----
        formc = Card(body, fill=PANEL2, radius=10, pad=12)
        formc.pack(fill="x", pady=(12, 0))
        form = formc.inner
        form.columnconfigure(1, weight=1)

        def row(name, r, label, make):
            lab = tk.Label(form, text=label, bg=PANEL2, fg=TEXT, font=(FONT, 10))
            lab.grid(row=r, column=0, sticky="w", pady=4)
            w = make()
            w.grid(row=r, column=1, sticky="ew", pady=4, padx=(14, 0))
            self.rows[name] = (lab, w)

        def combo(var, values, on_select=None):
            cb = ttk.Combobox(form, textvariable=var, values=values, state="readonly",
                              style="Dark.TCombobox")
            cb.bind("<<ComboboxSelected>>", lambda e: (e.widget.selection_clear(),
                                                       on_select() if on_select else None))
            return cb

        def spin(parent, var, lo, hi, step, width):
            return ttk.Spinbox(parent, from_=lo, to=hi, increment=step, textvariable=var,
                               width=width, style="Dark.TSpinbox")

        def key_row():
            f = tk.Frame(form, bg=PANEL2)
            ttk.Entry(f, textvariable=self.v_key, width=14, style="Dark.TEntry"
                      ).pack(side="left", fill="x", expand=True)
            b = GButton(f, text=T("Capturar"), style="Small.TButton", icon="keyboard",
                        command=self.capture_key, height=32, size=9)
            b.pack(side="left", padx=(8, 0))
            self.buttons.append(b)
            return f

        def pos_row():
            f = tk.Frame(form, bg=PANEL2)
            tk.Label(f, text="X", bg=PANEL2, fg=MUTED, font=(FONT, 10)).pack(side="left")
            spin(f, self.v_x, -99999, 99999, 1, 6).pack(side="left", padx=(6, 12))
            tk.Label(f, text="Y", bg=PANEL2, fg=MUTED, font=(FONT, 10)).pack(side="left")
            spin(f, self.v_y, -99999, 99999, 1, 6).pack(side="left", padx=(6, 12))
            b = GButton(f, text=T("Capturar (3 s)"), style="Small.TButton", icon="target",
                        command=self.capture_pos, height=32, size=9)
            b.pack(side="left")
            self.buttons.append(b)
            return f

        def scroll_row():
            f = tk.Frame(form, bg=PANEL2)
            tk.Label(f, text="Horizontal", bg=PANEL2, fg=MUTED, font=(FONT, 9)).pack(side="left")
            ttk.Entry(f, textvariable=self.v_dx, width=5, style="Dark.TEntry"
                      ).pack(side="left", padx=(4, 10))
            tk.Label(f, text=T("Vertical (+ sobe, − desce)"), bg=PANEL2, fg=MUTED,
                     font=(FONT, 9)).pack(side="left")
            ttk.Entry(f, textvariable=self.v_dy, width=5, style="Dark.TEntry"
                      ).pack(side="left", padx=(4, 0))
            return f

        row("type", 0, T("Tipo"), lambda: combo(self.v_type, TYPES, self._type_changed))
        row("action", 1, T("Ação"), lambda: combo(self.v_action, ACTIONS))
        row("button", 2, T("Botão"), lambda: combo(self.v_button, BTN_LABELS))
        row("key", 3, T("Tecla"), key_row)
        row("pos", 4, T("Posição"), pos_row)
        row("scroll", 5, T("Scroll"), scroll_row)
        def rel_row():
            f = tk.Frame(form, bg=PANEL2)
            tk.Label(f, text="X", bg=PANEL2, fg=MUTED, font=(FONT, 10)).pack(side="left")
            spin(f, self.v_rx, -9999, 9999, 1, 7).pack(side="left", padx=(6, 12))
            tk.Label(f, text="Y", bg=PANEL2, fg=MUTED, font=(FONT, 10)).pack(side="left")
            spin(f, self.v_ry, -9999, 9999, 1, 7).pack(side="left", padx=(6, 0))
            return f

        row("rel", 6, T("Deslocamento (px)"), rel_row)
        row("secs", 6, T("Duração (s)"), lambda: spin(form, self.v_secs, 0, 3600, 0.1, 10))
        row("text", 6, T("Texto"),
            lambda: ttk.Entry(form, textvariable=self.v_text, style="Dark.TEntry"))
        row("delay", 7, T("Atraso (s)"), lambda: spin(form, self.v_delay, 0, 3600, 0.01, 10))

        # ----- botões -----
        bar = tk.Frame(body, bg=PANEL)
        bar.pack(fill="x", pady=(14, 0))
        for i in range(2):
            bar.columnconfigure(i, weight=1, uniform="a")
        self._btn(bar, T("Aplicar ao selecionado"), self.apply, 0, 0, accent=True, icon="check")
        self._btn(bar, T("Adicionar depois"), self.add, 0, 1, icon="plus")
        bar2 = tk.Frame(body, bg=PANEL)
        bar2.pack(fill="x", pady=(8, 0))
        for i in range(4):
            bar2.columnconfigure(i, weight=1, uniform="b")
        self._btn(bar2, T("Duplicar"), self.duplicate, 0, 0, icon="copy")
        self._btn(bar2, T("Apagar"), self.delete, 0, 1, icon="trash")
        self._btn(bar2, T("Subir"), lambda: self.move(-1), 0, 2, icon="up")
        self._btn(bar2, T("Descer"), lambda: self.move(1), 0, 3, icon="down")
        bar3 = tk.Frame(body, bg=PANEL)
        bar3.pack(fill="x", pady=(8, 0))
        for i in range(2):
            bar3.columnconfigure(i, weight=1, uniform="c")
        self._btn(bar3, T("Desfazer"), self.undo, 0, 0, icon="undo")
        self._btn(bar3, T("Refazer"), self.redo, 0, 1, icon="redo")
        self.tree.bind("<Delete>", lambda e: self.delete())
        self.tree.bind("<Control-a>", self._select_all)

    def _btn(self, parent, text, cmd, r, c, accent=False, icon=None):
        b = GButton(parent, text=text, command=cmd, icon=icon, height=40,
                    style="Accent.TButton" if accent else "Small.TButton")
        b.grid(row=r, column=c, sticky="ew", padx=3)
        self.buttons.append(b)

    def set_enabled(self, flag):
        for b in self.buttons:
            b.state(["!disabled"] if flag else ["disabled"])

    def _kind(self):
        """Tipo escolhido no formulário, como identificador interno (click/key/move/scroll)."""
        v = self.v_type.get()
        return TYPE_KEYS[TYPES.index(v)] if v in TYPES else TYPE_KEYS[0]

    def _act(self):
        v = self.v_action.get()
        return ACTION_KEYS[ACTIONS.index(v)] if v in ACTIONS else ACTION_KEYS[2]

    def _type_changed(self):
        wanted = {"click": ("action", "button", "pos"), "key": ("action", "key"),
                  "move": ("pos",), "scroll": ("scroll", "pos"), "wait": ("secs",),
                  "text": ("text",), "rel": ("rel",)}[self._kind()]
        for name, (lab, w) in self.rows.items():
            if name in ("type", "delay") or name in wanted:
                lab.grid()
                w.grid()
            else:
                lab.grid_remove()
                w.grid_remove()

    # ---------- lista ----------
    def _hidden(self, i):
        return self.app.events[i]["type"] == "move" and not self.show_moves.get()

    def _ref_t(self, i):
        """Tempo do evento visível anterior ao índice i (0 se não houver)."""
        for j in range(i - 1, -1, -1):
            if not self._hidden(j):
                return self.app.events[j]["t"] + dur(self.app.events[j])
        return 0.0

    def _sel_indices(self):
        """Índices (ordenados) de todas as ações selecionadas."""
        return sorted(int(i) for i in self.tree.selection())

    def _sel_index(self):
        sel = self._sel_indices()
        return sel[0] if sel else None

    def _select_all(self, _e=None):
        self.tree.selection_set(self.tree.get_children())
        return "break"

    def refresh(self, select=None):
        ev = self.app.events
        self.tree.delete(*self.tree.get_children())
        prev, n, shown = 0.0, 0, []
        for i, e in enumerate(ev):
            if self._hidden(i):
                continue
            n += 1
            tipo, acao = describe(e)
            self.tree.insert("", "end", iid=str(i), tags=(e["type"],),
                             values=(n, tipo, acao, f"{e['t'] - prev:.3f} s"))
            prev = e["t"] + dur(e)
            shown.append(i)
        hidden = len(ev) - n
        self.info.set(T("{n} ações", n=n) + (T(" ({h} movimentos ocultos)", h=hidden) if hidden else ""))
        if n:
            self.empty.place_forget()
        else:
            self.empty.place(relx=0.5, rely=0.58, anchor="center")
        if select is not None and shown:
            if isinstance(select, (list, tuple, set)):
                ids = [str(i) for i in sorted(select) if i in shown]
                if ids:
                    self.tree.selection_set(ids)
                    self.tree.see(ids[0])
            else:
                target = next((i for i in shown if i >= select), shown[-1])
                self.tree.selection_set(str(target))
                self.tree.see(str(target))

    def _on_select(self, _e=None):
        i = self._sel_index()
        if i is None or i >= len(self.app.events):
            return
        e = self.app.events[i]
        t = e["type"]
        if t == "click":
            self.v_type.set(TYPES[0])
            self.v_action.set(ACTIONS[0] if e["pressed"] else ACTIONS[1])
            self.v_button.set(BTN_TO_LABEL.get(e["button"], BTN_LABELS[0]))
        elif t == "key":
            self.v_type.set(TYPES[1])
            self.v_action.set(ACTIONS[0] if e["pressed"] else ACTIONS[1])
            self.v_key.set(key_name(e["key"]))
        elif t == "move":
            self.v_type.set(TYPES[2])
        elif t == "wait":
            self.v_type.set(TYPES[4])
            self.v_secs.set(f"{e.get('secs', 0):g}")
        elif t == "rel":
            self.v_type.set(TYPES[6])
            self.v_rx.set(str(e.get("dx", 0)))
            self.v_ry.set(str(e.get("dy", 0)))
        elif t == "text":
            self.v_type.set(TYPES[5])
            self.v_text.set(e.get("text", "").replace("\n", "\\n").replace("\t", "\\t"))
        else:
            self.v_type.set(TYPES[3])
            self.v_dx.set(str(e["dx"]))
            self.v_dy.set(str(e["dy"]))
        if "x" in e:
            self.v_x.set(str(e["x"]))
            self.v_y.set(str(e["y"]))
        self.v_delay.set(f"{e['t'] - self._ref_t(i):.3f}")
        self._type_changed()
        n = len(self.tree.selection())
        if n > 1:
            self.app.set_status(T("{n} ações selecionadas. «Aplicar» muda só o atraso.", n=n))

    # ---------- leitura do formulário ----------
    def _num(self, var, what, as_int=False, minimum=None):
        try:
            v = float(var.get().strip().replace(",", "."))
        except ValueError:
            raise ValueError(T("«{what}» tem de ser um número.", what=what))
        if minimum is not None and v < minimum:
            raise ValueError(T("«{what}» não pode ser menor que {minimum}.", what=what,
                               minimum=minimum))
        return int(round(v)) if as_int else v

    def _last_pos(self, i):
        ev = self.app.events
        for j in range(min(i, len(ev) - 1), -1, -1):
            if "x" in ev[j]:
                return ev[j]["x"], ev[j]["y"]
        return tuple(self.app.mctl.position)

    def _xy(self, i):
        bx, by = self.v_x.get().strip(), self.v_y.get().strip()
        if not bx and not by:
            return self._last_pos(i)
        if not bx or not by:
            raise ValueError(T("Preencha X e Y, ou deixe os dois vazios para manter a posição."))
        return self._num(self.v_x, "X", True), self._num(self.v_y, "Y", True)

    def _make_events(self, ref_index):
        kind, act = self._kind(), self._act()

        def pair(mk):
            if act == "press":
                return [mk(True)]
            if act == "release":
                return [mk(False)]
            return [mk(True), mk(False)]

        if kind == "click":
            x, y = self._xy(ref_index)
            btn = BTN_FROM_LABEL[self.v_button.get()]
            return pair(lambda p: {"type": "click", "x": x, "y": y, "button": btn, "pressed": p})
        if kind == "key":
            key = parse_key_text(self.v_key.get())
            return pair(lambda p: {"type": "key", "key": key, "pressed": p})
        if kind == "move":
            x, y = self._xy(ref_index)
            return [{"type": "move", "x": x, "y": y}]
        if kind == "rel":
            return [{"type": "rel", "dx": self._num(self.v_rx, "X", True),
                     "dy": self._num(self.v_ry, "Y", True)}]
        if kind == "wait":
            return [{"type": "wait", "secs": self._num(self.v_secs, T("Duração"), minimum=0.0)}]
        if kind == "text":
            txt = self.v_text.get().replace("\\n", "\n").replace("\\t", "\t")
            if not txt:
                raise ValueError(T("Escreva o texto a escrever."))
            return [{"type": "text", "text": txt}]
        x, y = self._xy(ref_index)
        return [{"type": "scroll", "x": x, "y": y,
                 "dx": self._num(self.v_dx, T("Scroll") + " H", True),
                 "dy": self._num(self.v_dy, T("Scroll") + " V", True)}]

    def _delay(self):
        return self._num(self.v_delay, T("Atraso"), minimum=0.0)

    def _busy(self):
        if self.app.recording or self.app.cur_running:
            self.app.set_status(T("Pare a gravação ou a reprodução antes de editar."))
            return True
        return False

    def _warn(self, msg):
        messagebox.showwarning(T("Editor de ações"), msg, parent=self.app.root)

    def _changed(self, select, text):
        self.app.redraw_trace()
        self.refresh(select)
        self.app.autosave()
        self.app.set_status(text)

    # ---------- operações ----------
    def apply(self):
        """Substitui a ação selecionada pelo formulário (várias selecionadas: só o atraso)."""
        if self._busy():
            return
        sel = self._sel_indices()
        if not sel:
            return self.app.set_status(T("Selecione primeiro uma linha na lista."))
        if len(sel) > 1:
            return self._apply_delay(sel)
        i = sel[0]
        try:
            new = self._make_events(max(i - 1, 0))
            delay = self._delay()
        except ValueError as e:
            return self._warn(str(e))
        self.app.push_undo()
        ev = self.app.events
        prev_any = ev[i - 1]["t"] + dur(ev[i - 1]) if i > 0 else 0.0
        desired = max(prev_any, self._ref_t(i) + delay)
        extra = GAP if len(new) == 2 else dur(new[0])
        shift = desired - ev[i]["t"] + extra - dur(ev[i])
        for e in ev[i + 1:]:
            e["t"] += shift
        new[0]["t"] = desired
        if len(new) == 2:
            new[1]["t"] = desired + extra
        ev[i:i + 1] = new
        self._changed(i, T("Ação alterada."))

    def _apply_delay(self, sel):
        try:
            delay = self._delay()
        except ValueError as e:
            return self._warn(str(e))
        self.app.push_undo()
        ev = self.app.events
        for i in sel:                      # cada alteração desloca as seguintes
            prev_any = ev[i - 1]["t"] + dur(ev[i - 1]) if i > 0 else 0.0
            desired = max(prev_any, self._ref_t(i) + delay)
            shift = desired - ev[i]["t"]
            for e in ev[i:]:
                e["t"] += shift
        self._changed(sel, T("Atraso aplicado a {n} ações.", n=len(sel)))

    def _insert_after(self, i, new, delay, text):
        self.app.push_undo()
        ev = self.app.events
        base = ev[i]["t"] + dur(ev[i]) if 0 <= i < len(ev) else 0.0
        gap = GAP if len(new) == 2 else dur(new[0])
        for e in ev[i + 1:]:
            e["t"] += delay + gap
        new[0]["t"] = base + delay
        if len(new) == 2:
            new[1]["t"] = base + delay + gap
        ev[i + 1:i + 1] = new
        self._changed(i + 1, text)

    def add(self):
        """Acrescenta uma ação nova depois da selecionada (ou no fim)."""
        if self._busy():
            return
        i = self._sel_indices()[-1] if self._sel_indices() else len(self.app.events) - 1
        try:
            new = self._make_events(max(i, 0))
            delay = self._delay()
        except ValueError as e:
            return self._warn(str(e))
        self._insert_after(i, new, delay, T("Ação adicionada."))

    def duplicate(self):
        if self._busy():
            return
        sel = self._sel_indices()
        if not sel:
            return self.app.set_status(T("Selecione primeiro uma linha na lista."))
        try:
            delay = self._delay()
        except ValueError as e:
            return self._warn(str(e))
        ev = self.app.events
        if len(sel) == 1:
            return self._insert_after(sel[0], [dict(ev[sel[0]])], delay, T("Ação duplicada."))
        # bloco: mantém os tempos relativos entre as ações copiadas
        self.app.push_undo()
        copies = [dict(ev[i]) for i in sel]
        t0 = copies[0]["t"]
        span = copies[-1]["t"] - t0 + dur(copies[-1])
        last = sel[-1]
        base = ev[last]["t"] + dur(ev[last])
        for e in ev[last + 1:]:
            e["t"] += delay + span
        for c in copies:
            c["t"] = base + delay + (c["t"] - t0)
        ev[last + 1:last + 1] = copies
        first_new = last + 1
        self._changed(list(range(first_new, first_new + len(copies))),
                      T("{n} ações duplicadas.", n=len(copies)))

    def delete(self):
        if self._busy():
            return
        sel = self._sel_indices()
        if not sel:
            return self.app.set_status(T("Selecione primeiro uma linha na lista."))
        self.app.push_undo()
        ev = self.app.events
        for i in reversed(sel):
            gap = ev[i]["t"] + dur(ev[i]) - (ev[i - 1]["t"] + dur(ev[i - 1]) if i > 0 else 0.0)
            for e in ev[i + 1:]:
                e["t"] -= gap
            del ev[i]
        self._changed(sel[0], T("Ação apagada.") if len(sel) == 1
                      else T("{n} ações apagadas.", n=len(sel)))

    def move(self, direction):
        """Troca a(s) ação(ões) com a vizinha visível (os tempos ficam nos mesmos lugares)."""
        if self._busy():
            return
        sel = self._sel_indices()
        if not sel:
            return
        ev = self.app.events
        cur = set(sel)
        order = sel if direction < 0 else list(reversed(sel))
        moves = []
        for i in order:
            j = i + direction
            while 0 <= j < len(ev) and self._hidden(j):
                j += direction
            if not 0 <= j < len(ev) or j in cur:
                continue
            moves.append((i, j))
            cur.discard(i)
            cur.add(j)
        if not moves:
            return
        self.app.push_undo()
        gaps = [e["t"] - (ev[k - 1]["t"] + dur(ev[k - 1]) if k else 0.0) for k, e in enumerate(ev)]
        for i, j in moves:
            ev[i], ev[j] = ev[j], ev[i]
        end = 0.0
        for k, e in enumerate(ev):
            e["t"] = end + gaps[k]
            end = e["t"] + dur(e)
        self._changed(sorted(cur), T("Ação movida.") if len(sel) == 1
                      else T("{n} ações movidas.", n=len(sel)))

    # ---------- histórico ----------
    def undo(self):
        if self._busy():
            return
        self.app.undo()

    def redo(self):
        if self._busy():
            return
        self.app.redo()

    # ---------- capturas ----------
    def capture_key(self):
        self.app.capture_cb = self._got_key
        self.app.set_status(T("Carregue agora na tecla que quer usar…"))

    def _got_key(self, k):
        self.v_key.set(key_name(key_to_str(k)))
        self.v_type.set(TYPES[1])
        self._type_changed()
        self.app.set_status(T("Tecla capturada: {k}", k=key_label(key_to_str(k))))

    def capture_pos(self):
        def step(n):
            if n == 0:
                x, y = self.app.mctl.position
                self.v_x.set(str(int(x)))
                self.v_y.set(str(int(y)))
                self.app.set_status(T("Posição capturada: ({x}, {y})", x=int(x), y=int(y)))
                return
            self.app.set_status(T("Ponha o rato no ponto pretendido… {n}", n=n))
            self.after(1000, lambda: step(n - 1))
        step(3)


class App:
    def __init__(self, root):
        self.root = root
        root.title(f"Macro Recorder {__version__}")
        try:
            self._icon = logo_photo()          # guardar a referência (senão o Tk apaga-a)
            root.iconphoto(True, self._icon)
        except Exception:
            pass
        root.configure(bg=BG)
        root.resizable(True, True)
        root.minsize(820, 560)

        self.macros = []         # biblioteca: lista de macros
        self.cur = None          # macro selecionada
        self.triggers_on = True  # interruptor geral dos botões de ativação
        self.recording = False
        self.runs = {}           # id da macro -> reprodução em curso
        self.t0 = 0.0
        self._drawn = -1
        self._ui_state = None
        self.mctl = mouse.Controller()
        self.kctl = keyboard.Controller()
        self.capture_cb = None   # usado pelo editor para capturar uma tecla
        self.trigger_cb = None   # usado para definir o botão de ativação de uma macro
        self.rec_mouse = True    # copiados do menu (as threads do rato/teclado não leem o Tk)
        self.rec_keys = True
        self.typing = False      # True enquanto escreve num campo da janela
        self.trigger_map = {}    # botão de ativação -> macro
        self.held_trig = set()   # botões de ativação atualmente premidos
        self.mods = set()        # modificadores premidos agora (ctrl/alt/shift/cmd)
        self._trig_by_main = {}  # tecla/botão principal -> identificador completo (para o «soltar»)
        self.hist = {}           # macro -> pilhas de desfazer/refazer
        self.hotkeys = load_hotkeys()
        apply_hotkeys(self.hotkeys)
        self.hotkey_rev = {v: k for k, v in self.hotkeys.items()}
        self._cap_target = None  # None = botão de ativação de uma macro; senão, ação do atalho
        self._cap_var = self._cap_btn = None
        self.v_hk, self.hk_btns = {}, {}
        self._expect = {}        # eventos gerados por nós (para não os confundir com os do utilizador)
        self._elock = threading.Lock()
        self._inj_ok = False     # True se o pynput indica sozinho o que é "injetado"
        self.fullscreen = False  # modo ecrã inteiro
        self._prev_state, self._prev_geom = "normal", None
        self.editor_wanted = True    # o utilizador quer o painel de ações aberto
        self._auto_hidden = False    # fechado automaticamente por falta de largura
        self._narrow = False
        self._trace_job = None
        self._loading_opts = False
        self._opt_job = None
        self._origin_pending = False
        self._bg_size = (1, 1)
        self._esc_t = 0.0
        self.tray = None         # ícone da bandeja do sistema (pystray)
        self.bg_api = Win32Api()  # chamadas ao Windows do modo «segundo plano»

        self.load_library()
        self._build_styles()
        self._build_ui()
        self.editor_open = False
        self.editor = EventEditor(root, self)
        self._place_window()
        self._show_editor(True)       # o painel «Ações gravadas» arranca aberto
        self.refresh_macro_ui()
        dark_titlebar(root)
        root.bind("<F11>", lambda e: self.toggle_fullscreen())
        root.bind("<Escape>", self._on_escape)
        root.bind("<Control-z>", lambda e: self._history_key(self.undo))
        root.bind("<Control-y>", lambda e: self._history_key(self.redo))
        root.bind("<Control-Z>", lambda e: self._history_key(self.redo))
        root.bind("<Configure>", self._on_root_cfg, add="+")
        root.bind_all("<MouseWheel>", self._wheel, add="+")

        self.m_listener = mouse.Listener(on_move=self.on_move, on_click=self.on_click,
                                         on_scroll=self.on_scroll)
        self.k_listener = keyboard.Listener(on_press=self.on_press, on_release=self.on_release)
        self.m_listener.start()
        self.k_listener.start()
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        if get_setting("tray", True):
            self._start_tray()
        if "--minimized" in sys.argv:
            root.after(300, self.hide_to_tray)
        self.redraw_trace()
        self.tick()

    # eventos da macro selecionada (o resto do código usa self.events como antes)
    @property
    def events(self):
        return self.cur["events"]

    @events.setter
    def events(self, value):
        self.cur["events"] = value

    @property
    def playing(self):
        """Há alguma macro a ser reproduzida?"""
        return bool(self.runs)

    @property
    def cur_running(self):
        return self.cur["id"] in self.runs

    # ---------- interface ----------
    def _build_styles(self):
        st = ttk.Style()
        st.theme_use("clam")
        focus = [("focus", ACCENT)]
        st.configure("Dark.TSpinbox", fieldbackground=WELL, background=PANEL2, foreground=TEXT,
                     arrowcolor=MUTED, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE,
                     insertcolor=TEXT, padding=5)
        st.map("Dark.TSpinbox", fieldbackground=[("disabled", PANEL)],
               foreground=[("disabled", MUTED)], arrowcolor=[("disabled", LINE), ("active", ACCENT_L)],
               bordercolor=focus, lightcolor=focus, darkcolor=focus)
        st.configure("Dark.TCombobox", fieldbackground=WELL, background=PANEL2, foreground=TEXT,
                     arrowcolor=MUTED, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE,
                     selectbackground=WELL, selectforeground=TEXT, padding=5)
        st.map("Dark.TCombobox",
               fieldbackground=[("readonly", WELL), ("disabled", PANEL)],
               foreground=[("disabled", MUTED)],
               selectbackground=[("readonly", WELL)], selectforeground=[("readonly", TEXT)],
               arrowcolor=[("disabled", LINE), ("active", ACCENT_L)],
               bordercolor=focus, lightcolor=focus, darkcolor=focus)
        self.root.option_add("*TCombobox*Listbox.background", WELL)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", ACCENT_D)
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")
        self.root.option_add("*TCombobox*Listbox.font", (FONT, 10))
        st.configure("Dark.TEntry", fieldbackground=WELL, foreground=TEXT, insertcolor=TEXT,
                     bordercolor=LINE, lightcolor=LINE, darkcolor=LINE, padding=6)
        st.map("Dark.TEntry", fieldbackground=[("disabled", PANEL)],
               bordercolor=focus, lightcolor=focus, darkcolor=focus)
        st.configure("Dark.Treeview", background=WELL, fieldbackground=WELL, foreground=TEXT,
                     bordercolor=LINE, lightcolor=WELL, darkcolor=WELL, rowheight=28,
                     font=(FONT, 10), borderwidth=0)
        st.map("Dark.Treeview", background=[("selected", ACCENT_D)],
               foreground=[("selected", "#FFFFFF")])
        st.configure("Dark.Treeview.Heading", background=PANEL2, foreground="#C9CEDA",
                     bordercolor=LINE, lightcolor=PANEL2, darkcolor=PANEL2, relief="flat",
                     padding=(6, 7), font=(FONT, 9, "bold"))
        st.map("Dark.Treeview.Heading", background=[("active", HOVER)])
        st.configure("Dark.Vertical.TScrollbar", background="#2A303C", troughcolor=WELL,
                     bordercolor=WELL, arrowcolor=MUTED, lightcolor="#2A303C",
                     darkcolor="#2A303C", gripcount=0, relief="flat")
        st.map("Dark.Vertical.TScrollbar", background=[("active", ACCENT_D), ("pressed", ACCENT)],
               lightcolor=[("active", ACCENT_D), ("pressed", ACCENT)],
               darkcolor=[("active", ACCENT_D), ("pressed", ACCENT)])
        st.configure("Dark.Horizontal.TScrollbar", background="#2A303C", troughcolor=WELL,
                     bordercolor=WELL, arrowcolor=MUTED, lightcolor="#2A303C",
                     darkcolor="#2A303C", gripcount=0, relief="flat")
        st.map("Dark.Horizontal.TScrollbar",
               background=[("active", ACCENT_D), ("pressed", ACCENT)],
               lightcolor=[("active", ACCENT_D), ("pressed", ACCENT)],
               darkcolor=[("active", ACCENT_D), ("pressed", ACCENT)])
        for name, bg in (("Dark.TCheckbutton", PANEL), ("Card2.TCheckbutton", PANEL2)):
            st.configure(name, background=bg, foreground=TEXT, focuscolor=bg,
                         bordercolor="#454B58", lightcolor=WELL, darkcolor=WELL,
                         upperbordercolor="#454B58", lowerbordercolor="#454B58",
                         indicatorbackground=WELL, indicatorforeground="#FFFFFF",
                         font=(FONT, 10))
            st.map(name, background=[("active", bg)],
                   indicatorbackground=[("selected", ACCENT), ("!selected", WELL)],
                   upperbordercolor=[("selected", ACCENT)],
                   lowerbordercolor=[("selected", ACCENT)])

    def _build_ui(self):
        root = self.root
        # Fundo da janela (curvas + cabeçalho desenhados diretamente nele)
        self.bgc = tk.Canvas(root, bg=BG, highlightthickness=0, bd=0)
        self.bgc.place(x=0, y=0, relwidth=1, relheight=1)
        self.bgc.bind("<Configure>", lambda e: self._draw_bg(e.width, e.height))
        self.sidebar = Sidebar(root, self.show_page)
        self.sidebar.grid(row=0, column=0, rowspan=2, sticky="ns")
        root.grid_rowconfigure(0, minsize=98)
        root.grid_rowconfigure(1, weight=1)
        root.grid_columnconfigure(0, weight=0)
        root.grid_columnconfigure(1, weight=5, uniform="main")
        self.bgc.tag_bind("fsbtn", "<Button-1>", lambda e: self.toggle_fullscreen())
        self.bgc.tag_bind("fsbtn", "<Enter>", lambda e: self.bgc.config(cursor="hand2"))
        self.bgc.tag_bind("fsbtn", "<Leave>", lambda e: self.bgc.config(cursor="arrow"))

        shell = tk.Frame(root, bg=BG)
        shell.grid(row=1, column=1, sticky="nsew", padx=(22, 12), pady=(0, 18))
        self.tabbar = TabBar(shell, self.show_page)
        self.tabbar.pack(fill="x")
        self.status = tk.StringVar(value=T("Pronto. Carregue em F8 para gravar."))
        tk.Label(shell, textvariable=self.status, bg=BG, fg=MUTED, anchor="w", width=1,
                 font=(FONT, 9)).pack(side="bottom", fill="x", pady=(10, 0))
        self.card = ScrollCard(shell, fill=PANEL, radius=14, pad=16)
        self.card.pack(fill="both", expand=True)
        host = self.card.inner

        self.pages = {k: tk.Frame(host, bg=PANEL) for k in ("rec", "macros", "settings", "help")}
        self._build_recorder_page(self.pages["rec"])
        self._build_macros_tab(self.pages["macros"])
        self._build_settings_page(self.pages["settings"])
        self._build_help_page(self.pages["help"])
        self.page = None
        self.show_page("rec")

    def _draw_bg(self, w, h):
        c = self.bgc
        self._bg_size = (w, h)
        c.delete("all")
        draw_curves(c, w, h, "tr")
        # botão «Ecrã inteiro» (só o ícone quando a janela é estreita)
        compact = w < 1100
        bw = 40 if compact else 176
        x2, y1, y2 = w - 24, 30, 66
        x1 = x2 - bw
        round_rect(c, x1, y1, x2, y2, 9, fill="#12151C", outline=LINE, tags="fsbtn")
        draw_icon(c, "fullscreen", (x1 + x2) / 2 if compact else x1 + 24, 48, 15, TEXT,
                  tag="fsbtn")
        if not compact:
            c.create_text(x1 + 44, 48, anchor="w", fill=TEXT, font=(FONT, 10), tags="fsbtn",
                          text=T("Sair do ecrã inteiro") if self.fullscreen else T("Ecrã inteiro"))
        x = SB_W + 26
        draw_logo(c, x, 20, 96)
        c.create_text(x + 112, 40, text="Macro Recorder", anchor="w", fill=TEXT,
                      font=(FONT, 24, "bold italic"))
        c.create_text(x + 114, 72, text=T("Grave, edite e automatize ações do rato e teclado"),
                      anchor="w", fill="#C9CEDA", font=(FONT, 11))

    def show_page(self, key):
        """Muda de página (barra lateral e separadores ficam sincronizados)."""
        for k, f in self.pages.items():
            f.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        self.page = key
        self.sidebar.select(key)
        if key in ("rec", "macros"):
            self.tabbar.select(key)
            self.tabbar.pack(fill="x", before=self.card)
        else:
            self.tabbar.pack_forget()

    def _build_recorder_page(self, outer):
        top = tk.Frame(outer, bg=PANEL)
        top.pack(fill="x")
        tk.Label(top, text="Macro", bg=PANEL, fg=TEXT, font=(FONT, 11)).pack(side="left")
        self.macro_box = ttk.Combobox(top, state="readonly", style="Dark.TCombobox")
        self.macro_box.pack(side="left", fill="x", expand=True, padx=(12, 8), ipady=3)
        self.macro_box.bind("<<ComboboxSelected>>", self._macro_box_changed)
        GButton(top, icon="edit", style="Small.TButton", height=34,
                command=lambda: self.show_page("macros")).pack(side="left", padx=(0, 10))
        self.pill = StatePill(top)
        self.pill.pack(side="left")

        self.trig_info = tk.StringVar()
        tk.Label(outer, textvariable=self.trig_info, bg=PANEL, fg=MUTED, anchor="w",
                 font=(FONT, 9)).pack(fill="x", pady=(6, 0))
        tk.Frame(outer, bg=LINE, height=1).pack(fill="x", pady=(10, 0))

        stats = tk.Frame(outer, bg=PANEL)
        stats.pack(fill="x", pady=(8, 8))
        self.timer = tk.StringVar(value="00:00.0")
        self.count = tk.StringVar(value=T("{n} eventos", n=0))
        tk.Label(stats, textvariable=self.timer, bg=PANEL, fg=TEXT,
                 font=("Segoe UI Semibold", 28)).pack(side="left")
        tk.Label(stats, textvariable=self.count, bg=PANEL, fg=MUTED,
                 font=(FONT, 10)).pack(side="right", anchor="s", pady=(0, 8))
        tk.Frame(outer, bg=LINE, height=1).pack(fill="x")

        # Traçado do rato / estado sem gravação
        self.trace = tk.Canvas(outer, width=300, height=120, bg=PANEL, highlightthickness=0,
                               bd=0)
        self.trace.pack(fill="both", expand=True, pady=(12, 0))
        self.trace.bind("<Configure>", self._trace_resized)

        # Controlos
        tr = tk.Frame(outer, bg=PANEL)
        tr.pack(fill="x", pady=(14, 12))
        for i in range(3):
            tr.columnconfigure(i, weight=1, uniform="t")
        self.rec_label = tk.StringVar(value=T("Gravar"))
        self.play_label = tk.StringVar(value=T("Reproduzir"))
        self.btn_rec = self._control(tr, 0, "rec", REC, self.toggle_record, self.rec_label,
                                     hotkey_label(self.hotkeys["rec"]))
        self.btn_play = self._control(tr, 1, "play", PLAY, self.start_play,
                                      self.play_label, hotkey_label(self.hotkeys["play"]))
        self.btn_stop = self._control(tr, 2, "stop", MUTED, self.stop_play,
                                      tk.StringVar(value=T("Parar")),
                                      hotkey_label(self.hotkeys["stop"]))

        # Opções
        optc = Card(outer, fill=PANEL2, radius=10, pad=12)
        optc.pack(fill="x")
        opt = optc.inner
        opt.columnconfigure(1, weight=1)
        tk.Label(opt, text=T("Gravar"), bg=PANEL2, fg=TEXT, font=(FONT, 10)
                 ).grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.rec_mode = tk.StringVar(value=MODES[0])
        self.mode_box = ttk.Combobox(opt, textvariable=self.rec_mode, values=MODES,
                                     state="readonly", width=17, style="Dark.TCombobox")
        self.mode_box.grid(row=0, column=1, sticky="e", pady=(0, 8))
        self.mode_box.bind("<<ComboboxSelected>>", self._mode_changed)

        tk.Label(opt, text=T("Opções desta macro"), bg=PANEL2, fg=MUTED, font=(FONT, 9)
                 ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 4))
        self.infinite = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt, text=T("Repetir sem parar"), variable=self.infinite,
                        style="Card2.TCheckbutton", command=self._toggle_loops
                        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.loops = tk.StringVar(value="1")
        self.speed = tk.StringVar(value="1.0")
        self.gap = tk.StringVar(value="0")
        self.jitter = tk.StringVar(value="0")
        self.relmouse = tk.BooleanVar(value=False)
        self.hwkeys = tk.BooleanVar(value=True)
        self.spin_loops = self._field(opt, 3, T("Repetições"), self.loops, 1, 10_000_000, 1, "")
        self._field(opt, 4, T("Velocidade"), self.speed, 0.1, 20, 0.1, "x")
        self._field(opt, 5, T("Pausa entre repetições"), self.gap, 0, 3600, 0.5, "s")
        self._field(opt, 6, T("Atraso aleatório"), self.jitter, 0, 100, 5, "%")
        ttk.Checkbutton(opt, text=T("Movimento do rato relativo (jogos e apps 3D)"),
                        variable=self.relmouse, style="Card2.TCheckbutton"
                        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Checkbutton(opt, text=T("Teclado como hardware / scancodes (jogos)"),
                        variable=self.hwkeys, style="Card2.TCheckbutton"
                        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(2, 0))
        self.load_macro_opts()
        for var in (self.infinite, self.loops, self.speed, self.gap, self.jitter, self.relmouse,
                    self.hwkeys):
            var.trace_add("write", self._opt_edited)

        # Ficheiros
        files = tk.Frame(outer, bg=PANEL)
        files.pack(fill="x", pady=(12, 0))
        for i in range(4):
            files.columnconfigure(i, weight=1, uniform="f")
        specs = ((T("Exportar"), "export", self.save), (T("Importar"), "import", self.load),
                 (T("Limpar"), "trash", self.clear), (T("Editor"), "edit", self.toggle_editor))
        for i, (txt, ico, cmd) in enumerate(specs):
            b = GButton(files, text=txt, icon=ico, command=cmd, height=38, size=9)
            b.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 3, 0 if i == 3 else 3))
            if i == 3:
                self.btn_editor = b

    def _build_macros_tab(self, tab):
        head = tk.Frame(tab, bg=PANEL)
        head.pack(fill="x")
        ic = tk.Canvas(head, width=34, height=34, bg=PANEL, highlightthickness=0, bd=0)
        ic.pack(side="left")
        draw_icon(ic, "layers", 17, 17, 26, TEXT, w=2)
        tk.Label(head, text=T("As minhas macros"), bg=PANEL, fg=TEXT,
                 font=(FONT, 16, "bold")).pack(side="left", padx=(8, 0))
        self.lib_info = tk.StringVar()
        tk.Label(head, textvariable=self.lib_info, bg=PANEL, fg=MUTED,
                 font=(FONT, 10)).pack(side="right", anchor="s", pady=(0, 3))

        box = tk.Frame(tab, bg=WELL, highlightthickness=1, highlightbackground=LINE)
        box.pack(fill="both", expand=True, pady=(12, 0))
        self.lib_tree = ttk.Treeview(box, columns=("nome", "ativ", "modo"), show="headings",
                                     selectmode="browse", style="Dark.Treeview", height=4)
        for c, txt, w, mw in (("nome", "Macro", 130, 80), ("ativ", T("Ativação"), 120, 90),
                              ("modo", T("Modo"), 130, 90)):
            self.lib_tree.heading(c, text=txt, anchor="w")
            self.lib_tree.column(c, width=w, minwidth=mw, anchor="w", stretch=True)
        sb = ttk.Scrollbar(box, orient="vertical", command=self.lib_tree.yview,
                           style="Dark.Vertical.TScrollbar")
        hb = ttk.Scrollbar(box, orient="horizontal", command=self.lib_tree.xview,
                           style="Dark.Horizontal.TScrollbar")
        self.lib_tree.configure(yscrollcommand=sb.set, xscrollcommand=hb.set)
        hb.pack(side="bottom", fill="x")
        sb.pack(side="right", fill="y")
        self.lib_tree.pack(side="left", fill="both", expand=True)
        self.lib_tree.tag_configure("run", foreground=PLAY)
        self.lib_tree.bind("<<TreeviewSelect>>", self._lib_selected)

        bar = tk.Frame(tab, bg=PANEL)
        bar.pack(fill="x", pady=(10, 0))
        for i in range(3):
            bar.columnconfigure(i, weight=1, uniform="l")
        for i, (txt, ico, cmd, prim) in enumerate(((T("Nova"), "plus", self.add_macro, True),
                                                   (T("Duplicar"), "copy", self.duplicate_macro, False),
                                                   (T("Apagar"), "trash", self.delete_macro, False))):
            GButton(bar, text=txt, icon=ico, command=cmd, height=40,
                    style="Accent.TButton" if prim else "Small.TButton"
                    ).grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0))

        formc = Card(tab, fill=PANEL2, radius=12, pad=14)
        formc.pack(fill="x", pady=(14, 0))
        form = formc.inner
        form.columnconfigure(1, weight=1)
        th = tk.Frame(form, bg=PANEL2)
        th.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        ic2 = tk.Canvas(th, width=26, height=26, bg=PANEL2, highlightthickness=0, bd=0)
        ic2.pack(side="left")
        draw_icon(ic2, "edit", 13, 13, 18, TEXT, w=1.8)
        tk.Label(th, text=T("Detalhes da macro"), bg=PANEL2, fg=TEXT,
                 font=(FONT, 12, "bold")).pack(side="left", padx=(6, 0))

        def label(r, text):
            tk.Label(form, text=text, bg=PANEL2, fg=TEXT, font=(FONT, 10)
                     ).grid(row=r, column=0, sticky="w", pady=5)

        label(1, T("Nome"))
        nf = tk.Frame(form, bg=PANEL2)
        nf.grid(row=1, column=1, sticky="ew", pady=5, padx=(14, 0))
        self.v_name = tk.StringVar()
        ent = ttk.Entry(nf, textvariable=self.v_name, style="Dark.TEntry")
        ent.pack(side="left", fill="x", expand=True)
        ent.bind("<Return>", lambda e: self.rename_macro())
        GButton(nf, text=T("Renomear"), icon="edit", style="Small.TButton", height=32, size=9,
                command=self.rename_macro).pack(side="left", padx=(8, 0))

        label(2, T("Ativação"))
        tf = tk.Frame(form, bg=PANEL2)
        tf.grid(row=2, column=1, sticky="ew", pady=5, padx=(14, 0))
        self.v_trig = tk.StringVar()
        tk.Label(tf, textvariable=self.v_trig, bg=WELL, fg=TEXT, anchor="w", padx=10, pady=6,
                 font=(FONT, 10), highlightthickness=1, highlightbackground=LINE
                 ).pack(side="left", fill="x", expand=True)
        self.btn_trig = GButton(tf, text=T("Definir"), icon="gear", style="Small.TButton",
                                height=32, size=9, command=self.capture_trigger)
        self.btn_trig.pack(side="left", padx=(8, 0))
        GButton(tf, text=T("Limpar"), icon="clear", style="Small.TButton", height=32, size=9,
                command=self.clear_trigger).pack(side="left", padx=(4, 0))

        label(3, T("Modo"))
        self.v_mode = tk.StringVar()
        mb = ttk.Combobox(form, textvariable=self.v_mode, values=list(TRIG_MODES.values()),
                          state="readonly", style="Dark.TCombobox")
        mb.grid(row=3, column=1, sticky="ew", pady=5, padx=(14, 0))
        mb.bind("<<ComboboxSelected>>", lambda e: (e.widget.selection_clear(), self._mode_picked()))

        label(4, T("Aplicação"))
        af = tk.Frame(form, bg=PANEL2)
        af.grid(row=4, column=1, sticky="ew", pady=5, padx=(14, 0))
        self.v_app = tk.StringVar()
        ttk.Entry(af, textvariable=self.v_app, style="Dark.TEntry").pack(side="left", fill="x",
                                                                       expand=True)
        GButton(af, text=T("Capturar (3 s)"), icon="target", style="Small.TButton", height=32,
                size=9, command=lambda: self.capture_window("app")).pack(side="left", padx=(8, 0))
        cap = tk.Label(form, text=T("Vazio = funciona em qualquer aplicação. Ex.: notepad.exe"),
                       bg=PANEL2, fg=MUTED, font=(FONT, 9), anchor="w", justify="left")
        cap.grid(row=5, column=1, sticky="w", padx=(14, 0))

        self.v_rel = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text=T("Posições relativas à janela"), variable=self.v_rel,
                        style="Card2.TCheckbutton"
                        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(8, 0))
        rf = tk.Frame(form, bg=PANEL2)
        rf.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        self.v_origin = tk.StringVar()
        tk.Label(rf, textvariable=self.v_origin, bg=PANEL2, fg="#AEB5C4", font=(FONT, 9),
                 anchor="w").pack(side="left", fill="x", expand=True)
        GButton(rf, text=T("Fixar agora (3 s)"), icon="target", style="Small.TButton", height=32,
                size=9, command=lambda: self.capture_window("origin")).pack(side="left",
                                                                           padx=(8, 0))
        self.v_bg = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text=T("Executar em segundo plano (não usa o rato nem o teclado reais)"),
                        variable=self.v_bg, style="Card2.TCheckbutton"
                        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(10, 0))
        bgnote = tk.Label(form, text=T("Para usar o computador normalmente enquanto a macro corre. "
                                       "Funciona na maioria das aplicações do Windows; jogos e alguns "
                                       "programas podem ignorar este modo. Dica: ative-a com um botão "
                                       "do rato ou uma combinação (ex.: Ctrl+Shift+X) para não "
                                       "escrever nada na janela em que está a trabalhar."),
                          bg=PANEL2, fg=MUTED, font=(FONT, 9), anchor="w", justify="left",
                          wraplength=380)
        bgnote.grid(row=9, column=0, columnspan=2, sticky="ew")
        autowrap(bgnote, form, margin=10)
        for var in (self.v_app, self.v_rel, self.v_bg):
            var.trace_add("write", self._place_edited)

        self.v_trig_on = tk.BooleanVar(value=self.triggers_on)
        ttk.Checkbutton(form, text=T("Ativar os botões de ativação das macros"),
                        variable=self.v_trig_on, style="Card2.TCheckbutton",
                        command=self._toggle_triggers
                        ).grid(row=10, column=0, columnspan=2, sticky="w", pady=(10, 0))

        infoc = Card(tab, fill="#10131A", radius=10, pad=12)
        infoc.pack(fill="x", pady=(12, 0))
        row = tk.Frame(infoc.inner, bg="#10131A")
        row.pack(fill="x")
        ic3 = tk.Canvas(row, width=26, height=26, bg="#10131A", highlightthickness=0, bd=0)
        ic3.pack(side="left", anchor="n")
        draw_icon(ic3, "info", 13, 13, 18, MUTED, w=1.4)
        lbl = tk.Label(row, text=T("Em «Definir», prima a tecla, a combinação (ex.: Ctrl+Shift+X), "
                                   "o botão do rato ou um botão lateral (Esc cancela). Os botões de "
                                   "ativação não funcionam enquanto grava nem enquanto escreve num "
                                   "campo desta janela."),
                       bg="#10131A", fg="#AEB5C4", font=(FONT, 9), justify="left", anchor="w",
                       wraplength=380)
        lbl.pack(side="left", fill="x", expand=True, padx=(6, 0))
        autowrap(lbl, row, margin=40)

    def _page_title(self, parent, icon, text):
        head = tk.Frame(parent, bg=PANEL)
        head.pack(fill="x", pady=(0, 12))
        ic = tk.Canvas(head, width=34, height=34, bg=PANEL, highlightthickness=0, bd=0)
        ic.pack(side="left")
        draw_icon(ic, icon, 17, 17, 26, TEXT, w=2)
        tk.Label(head, text=text, bg=PANEL, fg=TEXT, font=(FONT, 16, "bold")
                 ).pack(side="left", padx=(8, 0))

    def _build_settings_page(self, page):
        self._page_title(page, "gear", T("Definições"))
        lang = Card(page, fill=PANEL2, radius=12, pad=14)
        lang.pack(fill="x", pady=(0, 14))
        tk.Label(lang.inner, text=T("Idioma"), bg=PANEL2, fg=TEXT, font=(FONT, 10, "bold")
                 ).pack(anchor="w", pady=(0, 8))
        self.v_lang = tk.StringVar(value=LANG_NAMES[LANG])
        lb = ttk.Combobox(lang.inner, textvariable=self.v_lang, values=list(LANG_NAMES.values()),
                          state="readonly", style="Dark.TCombobox")
        lb.pack(fill="x")
        lb.bind("<<ComboboxSelected>>", self._lang_picked)
        sysc = Card(page, fill=PANEL2, radius=12, pad=14)
        sysc.pack(fill="x", pady=(0, 14))
        tk.Label(sysc.inner, text=T("Sistema"), bg=PANEL2, fg=TEXT, font=(FONT, 10, "bold")
                 ).pack(anchor="w", pady=(0, 8))
        self.opt_tray = tk.BooleanVar(value=bool(get_setting("tray", True)))
        self.opt_close = tk.BooleanVar(value=bool(get_setting("close_to_tray", False)))
        self.opt_auto = tk.BooleanVar(value=autostart_enabled())
        for text, var, cmd in ((T("Mostrar ícone na bandeja do sistema"), self.opt_tray,
                                self._opt_tray_changed),
                               (T("Fechar a janela minimiza para a bandeja"), self.opt_close,
                                self._opt_close_changed),
                               (T("Iniciar com o Windows (minimizado)"), self.opt_auto,
                                self._opt_auto_changed)):
            cb = ttk.Checkbutton(sysc.inner, text=text, variable=var, style="Card2.TCheckbutton",
                                 command=cmd)
            cb.pack(anchor="w", pady=2)
            if pystray is None and var is not self.opt_auto:
                cb.state(["disabled"])
        if pystray is None:
            tk.Label(sysc.inner, text=T("Ícone da bandeja indisponível (falta o módulo pystray)."),
                     bg=PANEL2, fg=MUTED, font=(FONT, 9), anchor="w").pack(anchor="w")
        adm = is_admin()
        tk.Label(sysc.inner, text=T("A correr como administrador: {s}",
                                    s=T("Sim") if adm else T("Não")),
                 bg=PANEL2, fg=TEXT, font=(FONT, 10), anchor="w").pack(anchor="w", pady=(10, 2))
        note = tk.Label(sysc.inner, bg=PANEL2, fg="#AEB5C4", font=(FONT, 9), justify="left",
                        anchor="w", wraplength=400,
                        text=T("Programas a correr como administrador só recebem as macros (e as "
                               "teclas de ativação) se o Macro Recorder também correr como "
                               "administrador."))
        note.pack(fill="x")
        autowrap(note, sysc.inner)
        if not adm:
            GButton(sysc.inner, text=T("Reiniciar como administrador"), icon="gear",
                    style="Small.TButton", height=36, command=self.restart_as_admin
                    ).pack(anchor="w", pady=(10, 0))
        hkc = Card(page, fill=PANEL2, radius=12, pad=14)
        hkc.pack(fill="x", pady=(0, 14))
        tk.Label(hkc.inner, text=T("Atalhos globais"), bg=PANEL2, fg=TEXT, font=(FONT, 10, "bold")
                 ).pack(anchor="w", pady=(0, 8))
        self.v_hk, self.hk_btns = {}, {}
        for action, text in (("rec", T("Gravar / parar gravação")),
                             ("play", T("Reproduzir / pausar a macro selecionada")),
                             ("stop", T("Parar todas as macros"))):
            row = tk.Frame(hkc.inner, bg=PANEL2)
            row.pack(fill="x", pady=3)
            tk.Label(row, text=text, bg=PANEL2, fg=TEXT, font=(FONT, 10), anchor="w"
                     ).pack(side="left", fill="x", expand=True)
            self.v_hk[action] = tk.StringVar(value=hotkey_label(self.hotkeys[action]))
            tk.Label(row, textvariable=self.v_hk[action], bg=WELL, fg=TEXT, width=14, pady=5,
                     font=(FONT, 10), highlightthickness=1, highlightbackground=LINE
                     ).pack(side="left", padx=(8, 0))
            b = GButton(row, text=T("Definir"), style="Small.TButton", height=32, size=9,
                        command=lambda a=action: self.capture_trigger(a))
            b.pack(side="left", padx=(6, 0))
            self.hk_btns[action] = b
        GButton(hkc.inner, text=T("Repor predefinições"), icon="clear", style="Small.TButton",
                height=34, size=9, command=self.reset_hotkeys).pack(anchor="w", pady=(8, 0))
        card = Card(page, fill=PANEL2, radius=12, pad=14)
        card.pack(fill="x")
        ttk.Checkbutton(card.inner, text=T("Ativar os botões de ativação das macros"),
                        variable=self.v_trig_on, style="Card2.TCheckbutton",
                        command=self._toggle_triggers).pack(anchor="w")
        tk.Label(card.inner, text=T("As macros ficam guardadas automaticamente em:"), bg=PANEL2,
                 fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(14, 2))
        path = tk.Label(card.inner, text=LIB_FILE, bg=PANEL2, fg=TEXT, font=(FONT, 9),
                        justify="left", wraplength=400, anchor="w")
        path.pack(fill="x")
        autowrap(path, card.inner)
        GButton(card.inner, text=T("Abrir a pasta das macros"), icon="export", style="Small.TButton",
                height=36, command=self._open_data_dir).pack(anchor="w", pady=(12, 0))

        win = Card(page, fill=PANEL2, radius=12, pad=14)
        win.pack(fill="x", pady=(14, 0))
        tk.Label(win.inner, text=T("Janela"), bg=PANEL2, fg=TEXT, font=(FONT, 10, "bold")
                 ).pack(anchor="w", pady=(0, 8))
        row = tk.Frame(win.inner, bg=PANEL2)
        row.pack(fill="x")
        for i in range(3):
            row.columnconfigure(i, weight=1, uniform="w")
        for i, (txt, ico, cmd) in enumerate(((T("Minimizar"), "down", self.minimize),
                                             (T("Maximizar"), "up", self.toggle_maximize),
                                             (T("Ecrã inteiro (F11)"), "fullscreen",
                                              self.toggle_fullscreen))):
            GButton(row, text=txt, icon=ico, style="Small.TButton", height=36, size=9,
                    command=cmd).grid(row=0, column=i, sticky="ew",
                                      padx=(0 if i == 0 else 3, 0 if i == 2 else 3))

    # ---------- bandeja do sistema ----------
    def _tray_image(self):
        return PILImage.open(io.BytesIO(base64.b64decode(LOGO_ICON)))

    def _tray_menu(self):
        later = lambda fn: (lambda icon=None, item=None: self.root.after(0, fn))
        return pystray.Menu(
            pystray.MenuItem(T("Mostrar / ocultar janela"), later(self.toggle_window), default=True),
            pystray.MenuItem(T("Gravar / parar gravação"), later(self.toggle_record)),
            pystray.MenuItem(T("Pausar / retomar"), later(self.toggle_pause_current)),
            pystray.MenuItem(T("Parar todas as macros"), later(self.stop_play)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(T("Sair"), later(self.quit)))

    def _start_tray(self):
        if pystray is None or self.tray is not None:
            return
        try:
            self.tray = pystray.Icon("MacroRecorder", self._tray_image(), "Macro Recorder",
                                     self._tray_menu())
            self.tray.run_detached()
        except Exception:
            self.tray = None

    def _stop_tray(self):
        tray, self.tray = self.tray, None
        if tray is not None:
            try:
                tray.stop()
            except Exception:
                pass

    def _refresh_tray_menu(self):
        if self.tray is not None:
            try:
                self.tray.menu = self._tray_menu()
                self.tray.update_menu()
            except Exception:
                pass

    def show_window(self):
        self.root.deiconify()
        if self.root.state() == "iconic":
            self.root.state("normal")
        self.root.lift()
        try:
            self.root.focus_force()
        except Exception:
            pass

    def hide_to_tray(self):
        if self.tray is not None:
            self.root.withdraw()
        else:
            self.root.iconify()

    def toggle_window(self):
        if self.root.state() in ("withdrawn", "iconic"):
            self.show_window()
        else:
            self.hide_to_tray()

    def _on_close(self):
        """Botão X: minimiza para a bandeja (se ativo) ou fecha a aplicação."""
        if self.tray is not None and get_setting("close_to_tray", False):
            self.hide_to_tray()
            self.set_status(T("A aplicação continua ativa na bandeja do sistema."))
        else:
            self.quit()

    def _opt_tray_changed(self):
        set_setting("tray", bool(self.opt_tray.get()))
        if self.opt_tray.get():
            self._start_tray()
        else:
            self._stop_tray()

    def _opt_close_changed(self):
        set_setting("close_to_tray", bool(self.opt_close.get()))

    def _opt_auto_changed(self):
        try:
            set_autostart(bool(self.opt_auto.get()))
        except Exception as e:
            self.opt_auto.set(autostart_enabled())
            self.set_status(T("Não foi possível alterar o arranque com o Windows: {e}", e=e))

    def restart_as_admin(self):
        """Volta a abrir a aplicação com direitos de administrador (pede confirmação ao Windows)."""
        params = "" if getattr(sys, "frozen", False) else f'"{os.path.abspath(__file__)}"'
        release_single_instance()          # a nova instância precisa de ficar com o «lugar»
        try:
            ok = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params,
                                                     None, 1) > 32
        except Exception:
            ok = False
        if ok:
            self.quit()
        else:
            acquire_single_instance()
            self.set_status(T("Não foi possível reiniciar como administrador."))

    def _lang_picked(self, e):
        e.widget.selection_clear()
        inv = {v: k for k, v in LANG_NAMES.items()}
        self.change_language(inv.get(self.v_lang.get(), "en"))

    def _snapshot_ui(self):
        return dict(mode=MODES.index(self.rec_mode.get()) if self.rec_mode.get() in MODES else 0,
                    infinite=self.infinite.get(), loops=self.loops.get(),
                    speed=self.speed.get(), gap=self.gap.get(),
                    moves=self.editor.show_moves.get(), page=self.page,
                    editor=self.editor_open)

    def change_language(self, code):
        """Muda o idioma e reconstrói a janela, mantendo as opções e a página atuais."""
        if code == LANG:
            return
        keep = self._snapshot_ui()
        set_language(code)
        self.root.after(20, lambda: (self._rebuild_ui(keep), self._refresh_tray_menu()))

    def _rebuild_ui(self, keep):
        if self._trace_job:
            try:
                self.root.after_cancel(self._trace_job)
            except Exception:
                pass
            self._trace_job = None
        for w in list(self.root.winfo_children()):
            w.destroy()
        self.editor_open = False
        self._build_ui()
        self.editor = EventEditor(self.root, self)
        self.editor.show_moves.set(keep["moves"])
        self.rec_mode.set(MODES[keep["mode"]])
        self.load_macro_opts()
        self._apply_mode()
        self._show_editor(keep["editor"])
        self.refresh_macro_ui()
        self.show_page(keep["page"] or "rec")
        self._ui_state = None
        self.redraw_trace()
        self.refresh_ui()
        self.set_status(T("Idioma alterado."))

    def _open_data_dir(self):
        try:
            os.startfile(os.path.dirname(LIB_FILE))
        except Exception as e:
            self.set_status(T("Não foi possível abrir a pasta: {e}", e=e))

    def _build_help_page(self, page):
        self._page_title(page, "help", T("Ajuda"))
        card = Card(page, fill=PANEL2, radius=12, pad=14)
        card.pack(fill="x")
        blocks = ((T("Atalhos globais (funcionam em qualquer janela)"),
                   T("F8  Gravar / parar gravação\nF9  Reproduzir / pausar a macro selecionada\n"
                     "F10  Parar todas as macros")),
                  (T("Botões de ativação"),
                   T("No separador Macros, escolha para cada macro uma tecla, uma combinação "
                     "(ex.: Ctrl+Shift+X), um botão do rato ou um botão lateral. Os atalhos "
                     "globais podem ser mudados em Definições.")),
                  (T("Modos de execução"),
                   T("Uma vez: executa a macro uma vez.\nEnquanto premido: repete enquanto "
                     "mantém o botão carregado.\nLigar/desligar: repete sem parar até voltar "
                     "a carregar.")),
                  (T("Segundo plano"),
                   T("Ligando «Executar em segundo plano» numa macro (com a aplicação definida), "
                     "ela envia os cliques e as teclas diretamente à janela dessa aplicação e "
                     "podes continuar a usar o computador. Atalhos com Ctrl/Alt não funcionam "
                     "neste modo, e jogos ou programas que ignoram mensagens do Windows não "
                     "reagem.")),
                  (T("Jogos"),
                   T("Os jogos 3D leem o rato e o teclado diretamente do sistema: ligue «Movimento "
                     "do rato relativo» (ou use «Mover rato (relativo)») e deixe «Teclado como "
                     "hardware» ligado. Em segundo plano os jogos ignoram o rato, por isso essas "
                     "macros têm de usar o rato real. Jogos online com anti-cheat (como o Fortnite) "
                     "podem ignorar entradas simuladas e as macros podem violar as regras do jogo: "
                     "use por sua conta e risco.")),
                  (T("Notas"),
                   T("O botão de ativação continua a chegar ao programa em foco. Os botões "
                     "de ativação ficam inativos durante a gravação e enquanto escreve num "
                     "campo desta janela.")))
        for i, (title, body) in enumerate(blocks):
            tk.Label(card.inner, text=title, bg=PANEL2, fg=TEXT, font=(FONT, 10, "bold"),
                     anchor="w").pack(anchor="w", pady=(0 if i == 0 else 12, 3))
            lb = tk.Label(card.inner, text=body, bg=PANEL2, fg="#AEB5C4", font=(FONT, 9),
                          justify="left", wraplength=400, anchor="w")
            lb.pack(fill="x")
            autowrap(lb, card.inner)

    def _control(self, parent, col, kind, color, command, label_var, hint):
        """Um botão redondo com o nome e o atalho por baixo."""
        f = tk.Frame(parent, bg=PANEL)
        f.grid(row=0, column=col)
        btn = RoundButton(f, kind, color, command)
        btn.pack()
        tk.Label(f, textvariable=label_var, bg=PANEL, fg=TEXT,
                 font=(FONT, 11, "bold")).pack(pady=(6, 3))
        tk.Label(f, text=hint, bg=PANEL2, fg=MUTED, font=(FONT, 8), padx=7, pady=1,
                 highlightthickness=1, highlightbackground=LINE).pack()
        return btn

    def _field(self, parent, row, text, var, lo, hi, step, suffix):
        bg = _bg_of(parent)
        tk.Label(parent, text=text, bg=bg, fg=TEXT, font=(FONT, 10)
                 ).grid(row=row, column=0, sticky="w", pady=3)
        box = tk.Frame(parent, bg=bg)
        box.grid(row=row, column=1, sticky="e", pady=3)
        sp = ttk.Spinbox(box, from_=lo, to=hi, increment=step, textvariable=var, width=14,
                         style="Dark.TSpinbox")
        sp.pack(side="left")
        tk.Label(box, text=suffix, bg=bg, fg=MUTED, width=2, font=(FONT, 10)
                 ).pack(side="left")
        return sp

    def _show_editor(self, flag):
        """Mostra/esconde o painel «Ações gravadas» e reparte o espaço da janela."""
        if flag == self.editor_open:
            return
        if flag:
            self.editor.grid(row=1, column=2, sticky="nsew", padx=(0, 20), pady=(0, 18))
            self.root.grid_columnconfigure(2, weight=6, uniform="main")
            self.btn_editor.config(text=T("Fechar editor"))
            self.editor.refresh(0 if self.events else None)
        else:
            self.editor.grid_remove()
            self.root.grid_columnconfigure(2, weight=0, uniform="")
            self.btn_editor.config(text=T("Editor"))
        self.editor_open = flag

    def toggle_editor(self):
        self.editor_wanted = not self.editor_open
        self._auto_hidden = False
        self._show_editor(self.editor_wanted)

    # ---------- janela ----------
    def _place_window(self):
        """Tamanho inicial adaptado ao ecrã, centrado."""
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w, h = min(1340, sw - 80), min(840, sh - 110)
        w, h = max(w, 820), max(h, 560)
        self.root.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}")

    def minimize(self):
        if self.fullscreen:
            self.toggle_fullscreen(False)
        self.root.iconify()

    def toggle_maximize(self):
        if self.fullscreen:
            self.toggle_fullscreen(False)
            return
        self.root.state("normal" if self.root.state() == "zoomed" else "zoomed")

    def toggle_fullscreen(self, flag=None):
        """Ecrã inteiro verdadeiro (sem barra de título); ao sair repõe o estado anterior."""
        if flag is None:
            flag = not self.fullscreen
        if flag == self.fullscreen:
            return
        if flag:
            st = self.root.state()
            self._prev_state = "zoomed" if st == "zoomed" else "normal"
            self._prev_geom = self.root.geometry()
            self.root.attributes("-fullscreen", True)
        else:
            self.root.attributes("-fullscreen", False)
            prev_state, prev_geom = self._prev_state, self._prev_geom

            def restore():
                if prev_state == "zoomed":
                    self.root.state("zoomed")
                else:
                    self.root.state("normal")
                    if prev_geom:
                        self.root.geometry(prev_geom)
            self.root.after(40, restore)
        self.fullscreen = flag
        self._draw_bg(*self._bg_size)
        self.set_status(T("Ecrã inteiro. Carregue em Esc ou F11 para sair.") if flag
                        else T("Modo janela."))

    def _on_escape(self, _e=None):
        if self.fullscreen and time.perf_counter() - self._esc_t > 0.4:
            self.toggle_fullscreen(False)

    def _on_root_cfg(self, e):
        """Janela estreita: o painel de ações fecha sozinho e volta quando houver espaço."""
        if e.widget is not self.root:
            return
        narrow = e.width < 1000
        if narrow == self._narrow:
            return
        self._narrow = narrow
        if narrow and self.editor_open:
            self._auto_hidden = True
            self._show_editor(False)
            self.set_status(T("Janela estreita: painel de ações ocultado (volta ao alargar)."))
        elif not narrow and self._auto_hidden and self.editor_wanted:
            self._auto_hidden = False
            self._show_editor(True)

    def _trace_resized(self, _e=None):
        if self._trace_job:
            self.root.after_cancel(self._trace_job)
        self._trace_job = self.root.after(40, self._redraw_trace_now)

    def _redraw_trace_now(self):
        self._trace_job = None
        self.redraw_trace()

    def _wheel(self, e):
        """Roda do rato sobre um painel: faz scroll (tabelas e listas tratam da sua)."""
        try:
            w = self.root.winfo_containing(e.x_root, e.y_root)
        except Exception:
            return
        while w is not None:
            if isinstance(w, (ttk.Treeview, ttk.Combobox, ttk.Spinbox, tk.Listbox)):
                return
            if isinstance(w, ScrollCard):
                w.scroll(e)
                return
            w = getattr(w, "master", None)

    def refresh_editor(self):
        if self.editor.winfo_ismapped():
            self.editor.refresh(0 if self.events else None)

    def _mode_changed(self, _event=None):
        self.mode_box.selection_clear()
        self._apply_mode()

    def _apply_mode(self):
        mode = self.rec_mode.get()
        self.rec_mouse = mode in (MODES[0], MODES[1])
        self.rec_keys = mode in (MODES[0], MODES[2])

    def _toggle_loops(self):
        self.spin_loops.config(state="disabled" if self.infinite.get() else "normal")

    def set_status(self, text):
        self.root.after(0, lambda: self.status.set(text))

    # ---------- biblioteca ----------
    def load_library(self):
        macros, cur_id = [], None
        try:
            with open(LIB_FILE, encoding="utf-8") as fh:
                data = json.load(fh)
            for m in data.get("macros", []):
                evs = m.get("events")
                macros.append({
                    "id": str(m.get("id") or uuid.uuid4().hex[:8]),
                    "name": str(m.get("name") or f"Macro {len(macros) + 1}"),
                    "events": evs if isinstance(evs, list) else [],
                    "trigger": m.get("trigger") or None,
                    "mode": m.get("mode") if m.get("mode") in TRIG_MODES else "once",
                    **clean_opts(m), **clean_place(m)})
            cur_id = data.get("current")
            self.triggers_on = bool(data.get("enabled", True))
        except FileNotFoundError:
            pass
        except Exception:
            # ficheiro estragado: fica uma cópia de segurança e começa-se de novo
            try:
                os.replace(LIB_FILE, LIB_FILE + ".bak")
            except OSError:
                pass
            macros = []
        if not macros:
            macros = [new_macro("Macro 1")]
        self.macros = macros
        self.cur = next((m for m in macros if m["id"] == cur_id), macros[0])
        self.rebuild_triggers()

    def save_library(self):
        data = {"version": 1, "current": self.cur["id"], "enabled": self.triggers_on,
                "macros": self.macros}
        tmp = LIB_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        os.replace(tmp, LIB_FILE)

    def autosave(self):
        try:
            self.save_library()
        except Exception as e:
            self.set_status(T("Não foi possível guardar a biblioteca: {e}", e=e))

    def rebuild_triggers(self):
        self.trigger_map = {m["trigger"]: m for m in self.macros if m.get("trigger")}

    def _next_name(self):
        names = {m["name"] for m in self.macros}
        n = len(self.macros) + 1
        while f"Macro {n}" in names:
            n += 1
        return f"Macro {n}"

    def select_macro(self, mid):
        if self.recording:
            self.set_status(T("Pare a gravação antes de trocar de macro."))
            self.refresh_macro_ui()
            return
        m = next((x for x in self.macros if x["id"] == mid), None)
        if m is None:
            return
        changed = m is not self.cur
        self.cur = m
        self._ui_state = None          # força a atualização dos botões
        self.redraw_trace()
        self.refresh_editor()
        self.refresh_macro_ui()
        self.autosave()
        if changed:
            self.set_status(T("Macro selecionada: {name}", name=m["name"]))

    def add_macro(self):
        if self.recording:
            return self.set_status(T("Pare a gravação antes de criar outra macro."))
        m = new_macro(self._next_name())
        self.macros.append(m)
        self.select_macro(m["id"])
        self.set_status(T("«{name}» criada. Carregue em F8 para gravar.", name=m["name"]))

    def duplicate_macro(self):
        if self.recording:
            return self.set_status(T("Pare a gravação antes de duplicar."))
        m = new_macro(self.cur["name"] + T(" (cópia)"), copy.deepcopy(self.cur["events"]),
                      None, self.cur["mode"])
        m.update(clean_opts(self.cur))
        m.update(copy.deepcopy(clean_place(self.cur)))
        self.macros.append(m)
        self.select_macro(m["id"])
        self.set_status(T("Macro duplicada (sem botão de ativação)."))

    def delete_macro(self):
        if self.recording:
            return self.set_status(T("Pare a gravação antes de apagar."))
        m = self.cur
        if not messagebox.askyesno(T("Apagar macro"), T("Apagar a macro «{name}»?", name=m["name"]),
                                   parent=self.root):
            return
        run = self.runs.get(m["id"])
        if run:
            run.stop.set()
        self.hist.pop(m["id"], None)
        i = self.macros.index(m)
        self.macros.remove(m)
        if not self.macros:
            self.macros.append(new_macro("Macro 1"))
        self.cur = self.macros[min(i, len(self.macros) - 1)]
        self.rebuild_triggers()
        self._ui_state = None
        self.redraw_trace()
        self.refresh_editor()
        self.refresh_macro_ui()
        self.autosave()
        self.set_status(T("«{name}» apagada.", name=m["name"]))

    def rename_macro(self):
        name = self.v_name.get().strip()
        if name:
            self.cur["name"] = name
            self.autosave()
            self.set_status(T("Nome alterado."))
        self.refresh_macro_ui()

    def _lib_selected(self, _e=None):
        sel = self.lib_tree.selection()
        if sel and sel[0] != self.cur["id"]:
            self.select_macro(sel[0])

    def _macro_box_changed(self, _e=None):
        self.macro_box.selection_clear()
        i = self.macro_box.current()
        if 0 <= i < len(self.macros):
            self.select_macro(self.macros[i]["id"])

    def refresh_lib_tree(self):
        self.lib_tree.delete(*self.lib_tree.get_children())
        for m in self.macros:
            run = m["id"] in self.runs
            self.lib_tree.insert("", "end", iid=m["id"], tags=("run",) if run else (),
                                 values=(("▶ " if run else "") + m["name"],
                                         trigger_short(m["trigger"]),
                                         TRIG_MODES_SHORT[m["mode"]]))
        self.lib_tree.selection_set(self.cur["id"])
        self.lib_tree.see(self.cur["id"])
        self.lib_info.set(T("{n} macros", n=len(self.macros)))

    def load_macro_opts(self):
        """Mostra nos campos as opções da macro selecionada."""
        self._loading_opts = True
        try:
            m = self.cur
            self.infinite.set(bool(m.get("infinite", True)))
            self.relmouse.set(bool(m.get("relmouse", False)))
            self.hwkeys.set(bool(m.get("hwkeys", True)))
            self.loops.set(str(m.get("loops", 1)))
            self.speed.set(f"{m.get('speed', 1.0):g}")
            self.gap.set(f"{m.get('gap', 0.0):g}")
            self.jitter.set(f"{m.get('jitter', 0.0):g}")
            if hasattr(self, "v_bg") and hasattr(self, "v_origin"):    # criados no separador Macros
                self.v_app.set(m.get("app", ""))
                self.v_rel.set(bool(m.get("relative")))
                self.v_bg.set(bool(m.get("background")))
                self._update_origin_label()
        finally:
            self._loading_opts = False
        self._toggle_loops()

    def _opt_edited(self, *_):
        """Campo editado: guarda o valor (se válido) na macro selecionada."""
        if self._loading_opts:
            return
        m = self.cur
        m["infinite"] = bool(self.infinite.get())
        m["relmouse"] = bool(self.relmouse.get())
        m["hwkeys"] = bool(self.hwkeys.get())
        for key, var, lo, hi in (("speed", self.speed, 0.05, 100), ("gap", self.gap, 0.0, 3600),
                                 ("jitter", self.jitter, 0.0, 100),
                                 ("loops", self.loops, 1, 10_000_000)):
            try:
                v = float(str(var.get()).replace(",", "."))
            except ValueError:
                continue               # campo vazio/incompleto: mantém o valor anterior
            m[key] = int(max(lo, min(hi, v))) if key == "loops" else max(lo, min(hi, v))
        if self._opt_job:
            self.root.after_cancel(self._opt_job)
        self._opt_job = self.root.after(600, self._save_opts)

    def _place_edited(self, *_):
        """Aplicação / «relativa à janela» alterados nos campos."""
        if self._loading_opts:
            return
        m = self.cur
        m["app"] = self.v_app.get().strip().lower()
        was = bool(m.get("relative")), bool(m.get("background"))
        m["relative"] = bool(self.v_rel.get())
        m["background"] = bool(self.v_bg.get())
        if m["background"] and not was[1] and not m["app"]:
            self.set_status(T("Defina primeiro a aplicação em que a macro deve correr."))
        elif ((m["relative"] and not was[0]) or (m["background"] and not was[1])) \
                and not m.get("origin") and any(e.get("type") in ("move", "click", "scroll")
                                                for e in m["events"]):
            self.set_status(T("Defina a janela de referência: grave de novo ou carregue em "
                              "«Fixar agora»."))
        self._update_origin_label()
        if self._opt_job:
            self.root.after_cancel(self._opt_job)
        self._opt_job = self.root.after(600, self._save_opts)

    def _update_origin_label(self):
        o = self.cur.get("origin")
        self.v_origin.set(T("Janela de referência: {app} ({x}, {y})", app=o["app"], x=o["x"],
                            y=o["y"]) if o else T("Sem janela de referência"))

    def capture_window(self, what, n=3):
        """Contagem decrescente: depois lê a aplicação/janela em foco."""
        if self.recording:
            return
        if n > 0:
            self.set_status(T("Ponha em foco a janela pretendida… {n}", n=n))
            self.root.after(1000, lambda: self.capture_window(what, n - 1))
            return
        info = fg_window_info()
        if not info:
            return self.set_status(T("Não foi possível identificar a aplicação em foco."))
        exe, rect, pid = info
        if pid == os.getpid():
            return self.set_status(T("Essa janela é o próprio Macro Recorder. Escolha outra."))
        if what == "app":
            self.v_app.set(exe)
            self.set_status(T("Aplicação capturada: {app}", app=exe))
        else:
            self.cur["origin"] = {"app": exe, "x": int(rect[0]), "y": int(rect[1])}
            if not self.v_bg.get():
                self.v_rel.set(True)
            self._update_origin_label()
            self.autosave()
            self.set_status(T("Janela de referência fixada: {app} ({x}, {y}).", app=exe,
                              x=rect[0], y=rect[1]))

    def _save_opts(self):
        self._opt_job = None
        self.autosave()

    def refresh_macro_ui(self):
        m = self.cur
        self.load_macro_opts()
        self.macro_box["values"] = [x["name"] for x in self.macros]
        self.macro_box.current(self.macros.index(m))
        if m["trigger"]:
            self.trig_info.set(f"{trigger_label(m['trigger'])}  ·  {TRIG_MODES_SHORT[m['mode']]}")
        else:
            self.trig_info.set(T("Sem botão de ativação (defina-o no separador Macros)"))
        self.v_name.set(m["name"])
        self.v_trig.set(trigger_label(m["trigger"]))
        self.v_mode.set(TRIG_MODES[m["mode"]])
        self.v_trig_on.set(self.triggers_on)
        self.refresh_lib_tree()

    # ---------- botões de ativação ----------
    def capture_trigger(self, target=None):
        """Espera uma tecla/combinação/botão. target=None: ativação da macro; senão, atalho global."""
        if self.recording or self.trigger_cb:
            return
        self._cap_target = target
        self._cap_var = self.v_trig if target is None else self.v_hk[target]
        self._cap_btn = self.btn_trig if target is None else self.hk_btns[target]
        self.trigger_cb = self._got_trigger
        self._cap_btn.state(["disabled"])
        self._cap_var.set(T("Prima uma tecla ou botão do rato…"))
        self.set_status(T("Prima a tecla, a combinação ou o botão do rato (também os laterais). "
                          "Esc cancela."))

    def _got_trigger(self, tid):
        target = self._cap_target
        try:
            self._cap_btn.state(["!disabled"])
        except Exception:
            pass
        if tid is None:
            self.set_status(T("Definição cancelada."))
        elif target is not None:
            self._assign_hotkey(target, tid)
            return
        elif tid in self.hotkey_rev:
            self.set_status(T("{label} já é um atalho global do programa. Escolha outro botão.",
                              label=trigger_label(tid)))
        else:
            taken = None
            for m in self.macros:
                if m is not self.cur and m.get("trigger") == tid:
                    m["trigger"], taken = None, m["name"]
            self.cur["trigger"] = tid
            self.rebuild_triggers()
            self.autosave()
            self.set_status(T("{label} → «{name}».", label=trigger_label(tid), name=self.cur["name"])
                            + (T(" (Retirado de «{taken}».)", taken=taken) if taken else ""))
        self.refresh_macro_ui()
        self.refresh_hotkey_ui()

    def _assign_hotkey(self, action, tid):
        owner = next((m["name"] for m in self.macros if m.get("trigger") == tid), None)
        if not valid_hotkey(tid):
            self.set_status(T("Os atalhos globais têm de ser teclas (ou combinações de teclas)."))
        elif tid in self.hotkey_rev and self.hotkey_rev[tid] != action:
            self.set_status(T("{label} já está a ser usado por outro atalho.",
                              label=hotkey_label(tid)))
        elif owner:
            self.set_status(T("{label} já é o botão de ativação da macro «{name}».",
                              label=hotkey_label(tid), name=owner))
        else:
            self.hotkeys[action] = tid
            self._save_hotkeys()
            return
        self.refresh_hotkey_ui()

    def _save_hotkeys(self):
        set_setting("hotkeys", dict(self.hotkeys))
        apply_hotkeys(self.hotkeys)
        self.hotkey_rev = {v: k for k, v in self.hotkeys.items()}
        keep = self._snapshot_ui()
        self.root.after(20, lambda: (self._rebuild_ui(keep), self._refresh_tray_menu()))
        self.set_status(T("Atalhos atualizados."))

    def reset_hotkeys(self):
        self.hotkeys = dict(DEFAULT_HOTKEYS)
        self._save_hotkeys()

    def refresh_hotkey_ui(self):
        for action, var in self.v_hk.items():
            try:
                var.set(hotkey_label(self.hotkeys[action]))
            except Exception:
                pass

    def clear_trigger(self):
        self.cur["trigger"] = None
        self.rebuild_triggers()
        self.autosave()
        self.refresh_macro_ui()
        self.set_status(T("Botão de ativação removido."))

    def _mode_picked(self):
        inv = {v: k for k, v in TRIG_MODES.items()}
        self.cur["mode"] = inv.get(self.v_mode.get(), "once")
        self.autosave()
        self.refresh_macro_ui()

    def _toggle_triggers(self):
        self.triggers_on = self.v_trig_on.get()
        self.autosave()
        self.set_status(T("Botões de ativação ligados.") if self.triggers_on
                        else T("Botões de ativação desligados."))

    def _update_typing(self):
        try:
            w = self.root.focus_get()
            self.typing = (isinstance(w, (tk.Entry, ttk.Entry))
                           and str(w.cget("state")) in ("normal", ""))
        except Exception:
            self.typing = False

    def _on_trigger_event(self, tid, pressed):
        """Chamado pelas threads do rato/teclado a cada tecla/botão real."""
        m = self.trigger_map.get(tid)
        if not pressed:
            self.held_trig.discard(tid)
            if m is not None and m.get("mode") == "hold":
                run = self.runs.get(m["id"])
                if run is not None and run.source == "trigger":
                    run.stop.set()
            return
        if tid in self.held_trig:      # repetição automática da tecla: ignorar
            return
        self.held_trig.add(tid)
        if m is None or not self.triggers_on or self.recording or self.typing:
            return
        run = self.runs.get(m["id"])
        mode = m.get("mode", "once")
        if mode == "toggle":
            if run is not None:                      # parar funciona em qualquer janela
                run.stop.set()
            elif self._allowed_here(m):
                self.start_run(m, infinite=True, source="trigger")
        elif run is None and self._allowed_here(m):
            self.start_run(m, infinite=(mode == "hold"), source="trigger")

    def _allowed_here(self, m):
        """True se a macro não está limitada a uma aplicação, ou se essa está em foco."""
        want = (m.get("app") or "").strip().lower()
        if not want or m.get("background"):      # em segundo plano ativa-se a partir de qualquer janela
            return True
        have = foreground_exe()
        return have == want or have == want + ".exe"

    # eventos gerados pelo próprio programa (macros a correr) não podem ativar outras macros
    def _expect_inject(self, kind, ident, pressed):
        if self._inj_ok:
            return
        with self._elock:
            self._expect.setdefault((kind, ident, pressed), []).append(time.perf_counter() + 0.5)

    def _is_expected(self, kind, ident, pressed):
        with self._elock:
            lst = self._expect.get((kind, ident, pressed))
            if not lst:
                return False
            now = time.perf_counter()
            lst[:] = [t for t in lst if t > now]
            if lst:
                lst.pop(0)
                return True
            return False

    # ---------- atualização periódica ----------
    def tick(self):
        try:
            self._tick()
        except Exception as e:
            self.status.set(T("Erro na interface: {e}", e=e))
        self.root.after(60, self.tick)

    def _tick(self):
        self._update_typing()
        run = self.runs.get(self.cur["id"])
        if self.recording:
            self.timer.set(fmt(time.perf_counter() - self.t0))
            if len(self.events) != self._drawn:
                self.redraw_trace()
        elif run is not None and self.events:
            i = min(run.idx, len(self.events) - 1)
            self.timer.set(fmt(self.events[i]["t"]))
            self.draw_head(i)
        else:
            self.trace.delete("head")
            self.timer.set(fmt(self.events[-1]["t"] if self.events else 0.0))
        self.count.set(T("{n} eventos", n=len(self.events)))
        self.refresh_ui()

    def refresh_ui(self):
        cur_run = self.runs.get(self.cur["id"])
        paused = bool(cur_run and cur_run.paused)
        try:
            self._update_origin_label()
        except Exception:
            pass
        o = self.cur.get("origin")
        state = (self.recording, self.playing, self.cur_running, bool(self.events),
                 tuple(sorted(self.runs)), paused, tuple(sorted(o.items())) if o else None)
        if state == self._ui_state:
            return
        self._ui_state = state
        if self.recording:
            self.pill.set(T("A gravar"), REC)
        elif self.playing:
            self.pill.set(T("A reproduzir"), CLICK)
        else:
            self.pill.set(T("Pronto"), PLAY)
        self.rec_label.set(T("Parar gravação") if self.recording else T("Gravar"))
        self.btn_rec.set(active=self.recording, enabled=not self.playing)
        self.btn_play.set(enabled=bool(self.events), active=self.cur_running,
                          glyph="pause" if (self.cur_running and not paused) else "play")
        self.play_label.set(T("Retomar") if paused else
                            T("Pausar") if self.cur_running else T("Reproduzir"))
        self.btn_stop.set(enabled=self.playing)
        self.editor.set_enabled(not (self.recording or self.cur_running))
        busy = self.recording or self.playing
        self.mode_box.config(state="disabled" if busy else "readonly")
        self.macro_box.config(state="disabled" if self.recording else "readonly")
        self.refresh_lib_tree()

    # ---------- traçado ----------
    def _geometry(self):
        W, H = self.trace.winfo_width(), self.trace.winfo_height()
        if W < 50 or H < 50:
            W, H = int(float(self.trace["width"])), int(float(self.trace["height"]))
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        m = 14
        k = min((W - 2 * m) / sw, (H - 2 * m) / sh)
        return W, H, sw, sh, k, (W - sw * k) / 2, (H - sh * k) / 2

    def redraw_trace(self):
        c = self.trace
        c.delete("all")
        evs = list(self.events)
        self._drawn = len(evs)
        W, H, sw, sh, k, ox, oy = self._geometry()
        pts = [(e["x"], e["y"]) for e in evs if "x" in e]
        if len(pts) < 2:
            keys = sum(1 for e in evs if (e["type"] == "key" and e["pressed"]) or e["type"] == "text")
            if self.recording:
                msg = T("A gravar… mexa o rato") if self.rec_mouse else T("A gravar o teclado…")
                sub = T("{n} teclas", n=keys) if keys else ""
            elif keys:
                msg, sub = T("Macro só de teclado"), T("{n} teclas gravadas", n=keys)
            else:
                msg, sub = T("Ainda sem gravação"), T("Escolha o que gravar e carregue em F8")
            self._placeholder(c, W, H, msg, sub)
            return
        c.create_rectangle(ox, oy, ox + sw * k, oy + sh * k, outline=LINE)
        step = max(1, len(pts) // 400)
        flat = []
        for x, y in pts[::step]:
            flat += [ox + x * k, oy + y * k]
        if len(flat) >= 4:
            c.create_line(*flat, fill=PATH, width=1.6)
        for e in evs:
            if e["type"] == "click" and e["pressed"]:
                x, y = ox + e["x"] * k, oy + e["y"] * k
                c.create_oval(x - 3.5, y - 3.5, x + 3.5, y + 3.5, outline=CLICK, width=2)
        x0, y0 = pts[0]
        c.create_oval(ox + x0 * k - 3, oy + y0 * k - 3, ox + x0 * k + 3, oy + y0 * k + 3,
                      fill=TEXT, outline=TEXT)

    def _placeholder(self, c, W, H, msg, sub):
        """Caixa tracejada com cantos vermelhos (estado sem gravação)."""
        x1, y1, x2, y2, L = 8, 6, W - 8, H - 6, 16
        c.create_rectangle(x1, y1, x2, y2, outline="#3A4150", dash=(4, 4))
        for (x, y, dx, dy) in ((x1, y1, 1, 1), (x2, y1, -1, 1), (x1, y2, 1, -1), (x2, y2, -1, -1)):
            c.create_line(x + dx * L, y, x, y, x, y + dy * L, fill=ACCENT, width=2,
                          capstyle="round", joinstyle="round")
        draw_icon(c, "mouse", W / 2, H / 2 - 34, 26, "#C4C9D4", w=1.6)
        c.create_text(W / 2, H / 2 - 4, text=msg, fill=TEXT, font=(FONT, 12, "bold"))
        if sub:
            c.create_text(W / 2, H / 2 + 20, text=sub, fill=MUTED, font=(FONT, 10))

    def draw_head(self, i):
        self.trace.delete("head")
        j = i
        while j >= 0 and "x" not in self.events[j]:
            j -= 1
        if j < 0:
            return
        W, H, sw, sh, k, ox, oy = self._geometry()
        x, y = ox + self.events[j]["x"] * k, oy + self.events[j]["y"] * k
        self.trace.create_oval(x - 6, y - 6, x + 6, y + 6, outline=PLAY, width=2, tags="head")
        self.trace.create_oval(x - 2.5, y - 2.5, x + 2.5, y + 2.5, fill=PLAY, outline=PLAY,
                               tags="head")

    # ---------- gravação ----------
    def _add(self, **ev):
        ev["t"] = time.perf_counter() - self.t0
        self.events.append(ev)

    def toggle_record(self):
        if self.playing:
            return
        if not self.recording:
            self._apply_mode()
            self.refresh_editor()
            if self.events:
                self.push_undo()
            self.events = []
            self.t0 = time.perf_counter()
            self._origin_pending = bool(self.cur.get("relative") or self.cur.get("background"))
            if self._origin_pending:
                self.cur["origin"] = None
            self.recording = True
            self.set_status(T("A gravar… carregue em F8 para parar."))
            if self.rec_mouse:
                x, y = self.mctl.position
                self._add(type="move", x=x, y=y)
        else:
            self.recording = False
            self._drop_dangling_modifiers()
            self.redraw_trace()
            self.refresh_editor()
            self.autosave()
            self.set_status(T("Gravação concluída em «{name}»: {n} eventos.", name=self.cur["name"], n=len(self.events)))

    # ---------- histórico de edição (por macro) ----------
    def _hist(self):
        return self.hist.setdefault(self.cur["id"], {"u": [], "r": []})

    def push_undo(self):
        """Guarda o estado atual das ações (chamar antes de alterar)."""
        h = self._hist()
        h["u"].append([dict(e) for e in self.events])
        del h["u"][:-60]
        h["r"].clear()

    def undo(self):
        h = self._hist()
        if not h["u"]:
            return self.set_status(T("Nada para desfazer."))
        h["r"].append([dict(e) for e in self.events])
        self.events = h["u"].pop()
        self._after_history(T("Desfeito."))

    def redo(self):
        h = self._hist()
        if not h["r"]:
            return self.set_status(T("Nada para refazer."))
        h["u"].append([dict(e) for e in self.events])
        self.events = h["r"].pop()
        self._after_history(T("Refeito."))

    def _after_history(self, text):
        self.redraw_trace()
        self.refresh_editor()
        self._ui_state = None
        self.autosave()
        self.set_status(text)

    def _history_key(self, fn):
        """Ctrl+Z / Ctrl+Y: só quando não está a escrever num campo."""
        if self.typing or self.recording or self.cur_running:
            return
        fn()
        return "break"

    def _set_origin_at(self, x, y):
        """Macro relativa: a janela debaixo do primeiro clique passa a ser a referência."""
        info = window_info_at(x, y)
        if not info or info[2] == os.getpid():
            return
        exe, rect, _pid = info
        self.cur["origin"] = {"app": exe, "x": int(rect[0]), "y": int(rect[1])}
        self._origin_pending = False
        self.set_status(T("Janela de referência definida: {app} ({x}, {y}).", app=exe,
                          x=rect[0], y=rect[1]))

    def _drop_dangling_modifiers(self):
        """Tira do fim da gravação Ctrl/Alt/Shift/Win premidos (vêm do atalho que parou a gravação)."""
        held = {}
        for i, e in enumerate(self.events):
            if e.get("type") == "key":
                if e["pressed"]:
                    held[e["key"]] = i
                else:
                    held.pop(e["key"], None)
        bad = {i for key, i in held.items()
               if MOD_NAMES.get(key.replace("Key.", "")) is not None}
        if bad:
            self.events = [e for i, e in enumerate(self.events) if i not in bad]

    def on_move(self, x, y, injected=None):
        if injected is not None:
            self._inj_ok = True
        if self.recording and self.rec_mouse and not injected:
            self._add(type="move", x=x, y=y)

    def on_click(self, x, y, button, pressed, injected=None):
        if injected is not None:
            self._inj_ok = True
        if injected or (injected is None and self._is_expected("m", button.name, pressed)):
            return
        main = "mouse:" + button.name
        if pressed and self.trigger_cb:
            if self._cap_target is not None:          # os atalhos globais só aceitam teclas
                return
            cb, self.trigger_cb = self.trigger_cb, None
            tid = tid_prefix(self.mods) + main
            self.held_trig.add(tid)
            self._trig_by_main[main] = tid
            self.root.after(0, lambda: cb(tid))
            return
        if self.recording and self.rec_mouse:
            if pressed and self._origin_pending:
                self._set_origin_at(x, y)
            self._add(type="click", x=x, y=y, button=button.name, pressed=pressed)
        if pressed:
            tid = tid_prefix(self.mods) + main
            self._trig_by_main[main] = tid
        else:
            tid = self._trig_by_main.pop(main, main)
        self._on_trigger_event(tid, pressed)

    def on_scroll(self, x, y, dx, dy, injected=None):
        if self.recording and self.rec_mouse and not injected:
            self._add(type="scroll", x=x, y=y, dx=dx, dy=dy)

    def _show_capture(self, text):
        var = self._cap_var
        if var is not None:
            self.root.after(0, lambda: var.set(text))

    def on_press(self, k, injected=None):
        if injected is not None:
            self._inj_ok = True
        if injected or (injected is None and self._is_expected("k", key_id(k), True)):
            return
        m = mod_of(k)
        if m:
            self.mods.add(m)
        if self.capture_cb:
            cb, self.capture_cb = self.capture_cb, None
            self.root.after(0, lambda: cb(k))
            return
        if self.trigger_cb:
            if m:            # modificador: continua à espera da tecla principal
                self._show_capture(" + ".join(MOD_LABEL[x] for x in MOD_ORDER if x in self.mods)
                                   + " + …")
                return
            cb, self.trigger_cb = self.trigger_cb, None
            if k == keyboard.Key.esc and not self.mods:
                tid = None
                self._esc_t = time.perf_counter()
            else:
                tid = tid_prefix(self.mods) + "key:" + key_id(k)
                self.held_trig.add(tid)
                self._trig_by_main["key:" + key_id(k)] = tid
            self.root.after(0, lambda: cb(tid))
            return
        main = "key:" + key_id(k)
        tid = tid_prefix(self.mods, exclude=m) + main
        self._trig_by_main[main] = tid
        action = self.hotkey_rev.get(tid)
        if action:                              # atalhos globais (gravar / reproduzir / parar)
            if tid not in self.held_trig:       # ignora a repetição automática da tecla
                self.held_trig.add(tid)
                fn = {"rec": self.toggle_record, "play": self.start_play,
                      "stop": self.stop_play}[action]
                self.root.after(0, fn)
            return
        if self.recording and self.rec_keys:
            self._add(type="key", key=key_to_str(k), pressed=True)
        self._on_trigger_event(tid, True)

    def on_release(self, k, injected=None):
        if injected is not None:
            self._inj_ok = True
        if injected or (injected is None and self._is_expected("k", key_id(k), False)):
            return
        m = mod_of(k)
        if m:
            self.mods.discard(m)
            if self.trigger_cb and not self.mods and self._cap_target is None:
                # largou só modificadores: fica a própria tecla como botão de ativação
                cb, self.trigger_cb = self.trigger_cb, None
                tid = "key:" + key_id(k)
                self.held_trig.add(tid)
                self.root.after(0, lambda: cb(tid))
                return
        main = "key:" + key_id(k)
        tid = self._trig_by_main.pop(main, main)
        if tid in self.hotkey_rev:
            self.held_trig.discard(tid)
            return
        if self.recording and self.rec_keys:
            self._add(type="key", key=key_to_str(k), pressed=False)
        self._on_trigger_event(tid, False)

    # ---------- reprodução ----------
    def start_play(self):
        """F9 / botão Reproduzir: reproduz a macro selecionada; durante a reprodução, pausa/retoma."""
        run = self.runs.get(self.cur["id"])
        if run is not None:
            self.toggle_pause(run)
            return
        if self.recording:
            self.toggle_record()
        m = self.cur
        self.start_run(m, bool(m.get("infinite", True)), int(m.get("loops", 1)), "manual")

    def start_run(self, macro, infinite=False, total=1, source="trigger"):
        if macro["id"] in self.runs or not macro["events"]:
            return
        o = clean_opts(macro)
        run = Run(macro, source)
        if macro.get("background") and not self._setup_background(run, macro):
            return
        run.rel = bool(macro.get("relmouse")) and run.bg is None
        run.hw = bool(macro.get("hwkeys", True)) and run.bg is None
        if macro.get("relative") and run.bg is None:
            origin = macro.get("origin")
            if not origin:
                return self.set_status(T("Esta macro é relativa à janela, mas ainda não tem janela "
                                         "de referência. Grave de novo ou use «Fixar agora»."))
            rect = find_window_rect(origin["app"])
            if rect is None:
                return self.set_status(T("Não encontrei nenhuma janela de «{app}» aberta.",
                                         app=origin["app"]))
            run.off = (rect[0] - origin["x"], rect[1] - origin["y"])
        self.runs[macro["id"]] = run
        threading.Thread(target=self._play_worker,
                         args=(run, infinite, total, o["speed"], o["gap"], o["jitter"] / 100.0),
                         daemon=True).start()

    def _setup_background(self, run, macro):
        """Prepara o envio direto à janela da aplicação-alvo; False (com aviso) se não for possível."""
        exe = (macro.get("app") or "").strip().lower()
        if not exe:
            self.set_status(T("Defina primeiro a aplicação em que a macro deve correr."))
            return False
        if not exe.endswith(".exe"):
            exe += ".exe"
        needs_mouse = any(e.get("type") in ("move", "click", "scroll") for e in macro["events"])
        sender = BackgroundSender(self.bg_api, exe, macro.get("origin"))
        err = sender.prepare(needs_mouse)
        if err == "window":
            self.set_status(T("Não encontrei nenhuma janela de «{app}» aberta.", app=exe))
        elif err == "origin":
            self.set_status(T("Esta macro é relativa à janela, mas ainda não tem janela de "
                              "referência. Grave de novo ou use «Fixar agora»."))
        else:
            run.bg = sender
        return err is None

    def stop_play(self):
        """F10 / botão Parar: pára todas as macros em reprodução (também as pausadas)."""
        for run in list(self.runs.values()):
            run.stop.set()

    def toggle_pause_current(self):
        run = self.runs.get(self.cur["id"])
        if run is not None:
            self.toggle_pause(run)

    def toggle_pause(self, run):
        """Pausa ou retoma uma reprodução. Ao pausar solta o que estava premido; ao retomar volta a premir."""
        now = time.perf_counter()
        if run.paused:
            for b in list(getattr(run, "susp_btns", ())):
                try:
                    self._expect_inject("m", b.name, True)
                    self.mctl.press(b)
                except Exception:
                    pass
            for k in list(getattr(run, "susp_keys", ())):
                try:
                    self._expect_inject("k", key_id(k), True)
                    self.kctl.press(k)
                except Exception:
                    pass
            for vk, ext in list(getattr(run, "susp_hw", ())):
                send_key_scan(vk, ext, False)
            run.shift += now - run.t_pause
            run.paused = False
            self.set_status(T("«{name}» retomada.", name=run.name))
        else:
            run.t_pause = now
            run.paused = True
            run.susp_btns, run.susp_keys = list(run.held_btns), list(run.held_keys)
            run.susp_hw = list(run.held_hw)
            for vk, ext in run.susp_hw:
                send_key_scan(vk, ext, True)
            for b in run.susp_btns:
                try:
                    self._expect_inject("m", b.name, False)
                    self.mctl.release(b)
                except Exception:
                    pass
            for k in run.susp_keys:
                try:
                    self._expect_inject("k", key_id(k), False)
                    self.kctl.release(k)
                except Exception:
                    pass
            self.set_status(T("«{name}» em pausa. Carregue em F9 para retomar.", name=run.name))
        self._ui_state = None

    def _sleep_until(self, run, target):
        """Espera até `target` (calendário da reprodução); em pausa, fica à espera sem avançar."""
        while not run.stop.is_set():
            if run.paused:
                run.stop.wait(0.03)
                continue
            rem = target + run.shift - time.perf_counter()
            if rem <= 0:
                return
            run.stop.wait(min(rem, 0.01))

    def _play_worker(self, run, infinite, total, speed, gap, jitter=0.0):
        try:
            n = 0
            while not run.stop.is_set() and (infinite or n < total):
                n += 1
                self.set_status(T("A reproduzir «{name}»… repetição {n}", name=run.name, n=n)
                                + ("" if infinite else T(" de {total}", total=total))
                                + T("  (F10 para parar)"))
                start = time.perf_counter() - run.shift
                t_cum = 0.0
                prev_t = 0.0
                for i, ev in enumerate(run.events):
                    if run.stop.is_set():
                        break
                    run.idx = i
                    if i == 0:
                        t_cum = ev["t"] / speed
                    else:
                        dt = max(0.0, (ev["t"] - prev_t) / speed)
                        if jitter:
                            dt *= 1.0 + random.uniform(-jitter, jitter)
                        t_cum += dt
                    prev_t = ev["t"]
                    self._sleep_until(run, start + t_cum)
                    if run.stop.is_set():
                        break
                    self._do(run, ev)
                if run.events and dur(run.events[-1]) and not run.stop.is_set():
                    self._sleep_until(run, start + t_cum + dur(run.events[-1]) / speed)
                if not run.stop.is_set():
                    g = gap * (1.0 + random.uniform(-jitter, jitter)) if jitter else gap
                    self._sleep_until(run, time.perf_counter() - run.shift + max(g, 0.005))
            msg = run.end_msg or T("«{name}» terminada.", name=run.name)
        except Exception as e:
            msg = T("Erro na reprodução: {e}", e=e)
        finally:
            if run.bg is not None:
                try:
                    run.bg.finish()
                except Exception:
                    pass
            # Soltar tudo o que esta macro deixou premido
            for b in list(run.held_btns):
                try:
                    self._expect_inject("m", b.name, False)
                    self.mctl.release(b)
                except Exception:
                    pass
            for vk, ext in list(run.held_hw):
                send_key_scan(vk, ext, True)
            for k in list(run.held_keys):
                try:
                    self._expect_inject("k", key_id(k), False)
                    self.kctl.release(k)
                except Exception:
                    pass
            self.runs.pop(run.id, None)
        self.set_status(msg)

    def _goto(self, run, x, y):
        """Leva o rato ao ponto (x, y): em modo relativo envia só a diferença desde o ponto anterior."""
        if not run.rel:
            self.mctl.position = (x, y)
            return
        if run.last is not None:
            dx, dy = x - run.last[0], y - run.last[1]
            if (dx or dy) and not send_rel_move(dx, dy):
                self.mctl.position = (self.mctl.position[0] + dx, self.mctl.position[1] + dy)
        run.last = (x, y)

    def _do_bg(self, run, ev):
        """Executa uma ação enviando mensagens à janela-alvo (o rato e o teclado reais ficam livres)."""
        if not run.bg.alive():
            run.end_msg = T("A janela de «{app}» foi fechada.", app=run.bg.exe)
            run.stop.set()
            return
        if ev["type"] == "text":
            for ch in ev.get("text", ""):
                while run.paused and not run.stop.is_set():
                    run.stop.wait(0.03)
                if run.stop.is_set():
                    return
                run.bg.char(ch)
                run.stop.wait(0.004)
        else:
            run.bg.event(ev)

    def _do(self, run, ev):
        try:
            if run.bg is not None:
                return self._do_bg(run, ev)
            t = ev["type"]
            ox, oy = run.off
            if t == "move":
                self._goto(run, ev["x"] + ox, ev["y"] + oy)
            elif t == "rel":
                if not send_rel_move(int(ev["dx"]), int(ev["dy"])):
                    pos = self.mctl.position
                    self.mctl.position = (pos[0] + int(ev["dx"]), pos[1] + int(ev["dy"]))
            elif t == "click":
                self._goto(run, ev["x"] + ox, ev["y"] + oy)
                btn = getattr(mouse.Button, ev["button"], mouse.Button.left)
                self._expect_inject("m", btn.name, ev["pressed"])
                if ev["pressed"]:
                    run.held_btns.add(btn)
                    self.mctl.press(btn)
                else:
                    run.held_btns.discard(btn)
                    self.mctl.release(btn)
            elif t == "scroll":
                self._goto(run, ev["x"] + ox, ev["y"] + oy)
                self.mctl.scroll(ev["dx"], ev["dy"])
            elif t == "key":
                k = str_to_key(ev["key"])
                self._expect_inject("k", key_id(k), ev["pressed"])
                info = hw_key_info(ev["key"]) if run.hw else None
                if info and send_key_scan(info[0], info[1], not ev["pressed"]):
                    (run.held_hw.add if ev["pressed"] else run.held_hw.discard)(info)
                elif ev["pressed"]:
                    run.held_keys.add(k)
                    self.kctl.press(k)
                else:
                    run.held_keys.discard(k)
                    self.kctl.release(k)
            elif t == "text":
                self._type_text(run, ev.get("text", ""))
        except Exception:
            pass

    def _type_text(self, run, text):
        """Escreve o texto carácter a carácter (interrompível e compatível com a pausa)."""
        special = {"\n": keyboard.Key.enter, "\t": keyboard.Key.tab}
        for ch in text:
            while run.paused and not run.stop.is_set():
                run.stop.wait(0.03)
            if run.stop.is_set():
                return
            k = special.get(ch, ch)
            self._expect_inject("k", key_id(k), True)
            self._expect_inject("k", key_id(k), False)
            if ch in special:
                self.kctl.press(k)
                self.kctl.release(k)
            else:
                self.kctl.type(ch)
            run.stop.wait(0.004)

    # ---------- ficheiros ----------
    def save(self):
        """Exporta a macro selecionada para um ficheiro .json."""
        if self.recording:
            self.toggle_record()
        if not self.events:
            return messagebox.showinfo(T("Exportar macro"),
                                       T("Não há nada para exportar. Grave uma macro primeiro (F8)."),
                                       parent=self.root)
        base = "".join(c for c in self.cur["name"] if c.isalnum() or c in " _-").strip()
        p = filedialog.asksaveasfilename(
            parent=self.root, title=T("Exportar macro como…"), initialdir=default_dir(),
            initialfile=f"{base or T('minha_macro')}.json", defaultextension=".json",
            filetypes=[(T("Macro (*.json)"), "*.json"), (T("Todos os ficheiros"), "*.*")])
        if not p:
            return
        try:
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(self.events, fh)
            self.set_status(T("Exportado: {p}", p=p))
            messagebox.showinfo(T("Exportar macro"), T("Macro exportada com sucesso:\n{p}", p=p),
                                parent=self.root)
        except Exception as e:
            messagebox.showerror(T("Erro ao exportar"), str(e), parent=self.root)

    def load(self):
        """Importa um ficheiro .json como uma macro nova da biblioteca."""
        if self.recording:
            return self.set_status(T("Pare a gravação antes de importar."))
        p = filedialog.askopenfilename(
            parent=self.root, title=T("Importar uma macro guardada…"), initialdir=default_dir(),
            filetypes=[(T("Macro (*.json)"), "*.json"), (T("Todos os ficheiros"), "*.*")])
        if not p:
            return
        try:
            with open(p, encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, list):
                raise ValueError(T("Este ficheiro não é uma macro válida."))
            m = new_macro(os.path.splitext(os.path.basename(p))[0] or self._next_name(), data)
            self.macros.append(m)
            self.select_macro(m["id"])
            self.set_status(T("Importada como «{name}»: {n} eventos.", name=m["name"], n=len(data)))
        except Exception as e:
            messagebox.showerror(T("Erro ao importar"), str(e), parent=self.root)

    def clear(self):
        if not self.cur_running and not self.recording:
            if self.events:
                self.push_undo()
            self.events = []
            self.redraw_trace()
            self.refresh_editor()
            self.autosave()
            self.set_status(T("Macro limpa."))

    def quit(self):
        """Fecha a aplicação (botão X): pára tudo, guarda a biblioteca e liberta os listeners."""
        try:
            self.stop_play()
            self.recording = False
            self.autosave()
            self._stop_tray()
            for lst in (self.m_listener, self.k_listener):
                try:
                    lst.stop()
                except Exception:
                    pass
        finally:
            self.root.destroy()


def main():
    """Start the application (only one instance may run at a time)."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MacroRecorder.App")
    except Exception:
        pass
    if not acquire_single_instance():
        try:
            ctypes.windll.user32.MessageBoxW(
                0, T("A aplicação já está aberta. Procure o ícone junto ao relógio."),
                "Macro Recorder", 0x40)
        except Exception:
            pass
        sys.exit(0)
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()

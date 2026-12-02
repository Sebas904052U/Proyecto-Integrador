#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DUELO DE VAQUEROS - Juego_principal.py (menu + local + servidor + cliente en un solo archivo)

Requisitos:  pip install pygame
Ejecutar:    python Juego_principal.py [ip_servidor] [puerto]
Imagenes (misma carpeta): WhatsApp_Image_2026-11-30_at_2_56_15_PM.jpeg (fondo)
                          Duelo_de_vaqueros_de_colores.png (rojo | azul, con transparencia)
VirtualBox: ambas VM en la misma Red NAT. Servidor: Jugar > Servidor (muestra su IP).
            Cliente: Jugar > Cliente y escribir esa IP y el puerto. Firewall: sudo ufw allow 5000/tcp

Protocolo (una linea por mensaje):
  S->C INICIO|v1=3;v2=3;b1=0;b2=0      C->S ACCION|n      S->C ERROR|texto
  S->C RESULTADO|ronda=N|v1=|v2=|b1=|b2=|a1=|a2=|ganador=|muerte=|msg=
"""
import glob, math, os, socket, sys, threading, time
import pygame

ANCHO, ALTO, FPS = 1000, 640, 60
PUERTO, IP = 5000, "192.168.1.10"
VIDAS, ALTO_SPR, SUELO, DURACION = 3, 320, 612, 2.8
OBLIGAR_RECARGAR = False   # True = regla estricta de game_logic.py (sin balas solo se puede recargar)
FONDO_IMG, VAQUEROS_IMG = "WhatsApp_Image_2026-11-30_at_2_56_15_PM.jpeg", "Duelo_de_vaqueros_de_colores.png"
DISPARAR, RECARGAR, DEFENDER = 1, 2, 3
CREMA, DORADO, ROJO, VERDE, GRIS = (255, 240, 210), (255, 205, 90), (235, 60, 60), (90, 200, 110), (70, 60, 55)
BTN, BTN_OK, BTN_ATRAS = (176, 90, 40), (60, 140, 70), (110, 70, 50)


# ============================ LOGICA (sin pygame ni red) ============================
def validar(balas, a):
    """Devuelve '' si la jugada es valida o el mensaje de error (misma regla en los 3 modos)."""
    if a not in (DISPARAR, RECARGAR, DEFENDER):
        return "Accion no valida, elige solo entre 1, 2, 3"
    if balas == 0 and (a == DISPARAR or (OBLIGAR_RECARGAR and a != RECARGAR)):
        return "No tienes balas, debes recargar"
    return ""


def impacta(atacante, objetivo):
    return atacante == DISPARAR and objetivo != DEFENDER


class Estado:
    def __init__(self):
        self.v, self.b = [VIDAS, VIDAS], [0, 0]
        self.ganador, self.muerte, self.ronda = 0, False, 1

    def jugar(self, a1, a2):
        """Resuelve las dos jugadas a la vez y devuelve el texto del resultado."""
        for i, a in enumerate((a1, a2)):
            self.b[i] += (a == RECARGAR) - (a == DISPARAR)
        self.v[1] -= impacta(a1, a2)
        self.v[0] -= impacta(a2, a1)
        self.ronda += 1
        if self.v[0] <= 0 and self.v[1] <= 0:
            self.v, self.b, self.muerte = [1, 1], [1, 1], True
            return "¡Muerte súbita!"
        if self.v[1] <= 0:
            self.ganador = 1
            return "Gano el vaquero 1"
        if self.v[0] <= 0:
            self.ganador = 2
            return "Gano el vaquero 2"
        return "Continua la partida"

    def inicio(self):
        return f"INICIO|v1={self.v[0]};v2={self.v[1]};b1={self.b[0]};b2={self.b[1]}"

    def resultado(self, a1, a2, texto):
        return (f"RESULTADO|ronda={self.ronda - 1}|v1={self.v[0]}|v2={self.v[1]}|b1={self.b[0]}|b2={self.b[1]}"
                f"|a1={a1}|a2={a2}|ganador={self.ganador}|muerte={int(self.muerte)}|msg={texto}")


# ============================ RED (TCP, sin hilos de lectura) ============================
class Canal:
    """Socket no bloqueante con mensajes de una linea (tolera mensajes pegados o partidos)."""

    def __init__(self, sock):
        sock.setblocking(False)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock, self.buf, self.cerrado = sock, b"", False

    def enviar(self, texto):
        try:
            self.sock.sendall((texto + "\n").encode())
        except OSError:
            self.cerrado = True

    def recibir(self):
        try:
            datos = self.sock.recv(4096)
            self.cerrado = self.cerrado or not datos
            self.buf += datos
        except BlockingIOError:
            pass
        except OSError:
            self.cerrado = True
        *lineas, self.buf = self.buf.split(b"\n")
        return [l.decode("utf-8", "replace").strip() for l in lineas if l.strip()]

    def cerrar(self):
        for f in (lambda: self.sock.shutdown(socket.SHUT_RDWR), self.sock.close):
            try:
                f()
            except OSError:
                pass


def hilo(fn):
    """Ejecuta fn (accept/connect) fuera del bucle de la ventana. Resultado en {'sock'|'error'}."""
    r = {}

    def correr():
        try:
            r["sock"] = fn()
        except OSError as e:
            r["error"] = str(e)
    threading.Thread(target=correr, daemon=True).start()
    return r


def ips_locales():
    ips = []
    for destino in ("10.255.255.255", "8.8.8.8"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect((destino, 1))
                ips.append(s.getsockname()[0])
        except OSError:
            pass
    return list(dict.fromkeys(ips)) or ["127.0.0.1"]


# ============================ INTERFAZ ============================
class Boton:
    def __init__(self, rect, texto, accion, color=BTN, visible=None, apagado=None):
        self.rect, self.texto, self.accion, self.color = pygame.Rect(rect), texto, accion, color
        self.visible, self.apagado = visible or (lambda: True), apagado or (lambda: False)


def buscar(nombre, patron):
    for carpeta in (os.path.dirname(os.path.abspath(__file__)), os.getcwd()):
        for p in (nombre, patron):
            hallados = sorted(glob.glob(os.path.join(carpeta, p)))
            if hallados:
                return hallados[0]
    sys.exit(f"Falta la imagen '{nombre}': ponla en la misma carpeta que este archivo.")


class Juego:
    def __init__(self, ip=IP, puerto=PUERTO):
        pygame.init()
        self.win = pygame.display.set_mode((ANCHO, ALTO))
        pygame.display.set_caption("Duelo de vaqueros")
        self.reloj = pygame.time.Clock()
        mk = lambda n: pygame.font.SysFont("arial,dejavusans,liberationsans", n, bold=True)
        self.fT, self.fG, self.fM, self.fP = mk(68), mk(46), mk(30), mk(21)

        fondo = pygame.image.load(buscar(FONDO_IMG, "*.jp*g")).convert()
        esc = max(ANCHO / fondo.get_width(), ALTO / fondo.get_height())          # "cover"
        self.fondo = pygame.transform.smoothscale(fondo, (round(fondo.get_width() * esc), round(fondo.get_height() * esc)))
        self.fondo_pos = ((ANCHO - self.fondo.get_width()) // 2, (ALTO - self.fondo.get_height()) // 2)

        hoja = pygame.image.load(buscar(VAQUEROS_IMG, "*aquero*.png")).convert_alpha()
        w, h = hoja.get_size()
        self.spr = []                                                            # [rojo, azul] con su transparencia
        for x in (0, w // 2):
            p = hoja.subsurface((x, 0, w // 2, h))
            p = p.subsurface(p.get_bounding_rect())
            self.spr.append(pygame.transform.smoothscale(p, (round(p.get_width() * ALTO_SPR / p.get_height()), ALTO_SPR)))

        def tenir(s, c, modo):
            s = s.copy()
            s.fill(c + (0,), special_flags=modo)                                  # solo RGB, el alfa no cambia
            return s
        self.spr_rojo = [tenir(s, (170, 30, 30), pygame.BLEND_RGB_ADD) for s in self.spr]
        self.spr_oscuro = [tenir(s, (110, 110, 110), pygame.BLEND_RGB_SUB) for s in self.spr]
        self.rect = [self.spr[0].get_rect(midbottom=(235, SUELO)), self.spr[1].get_rect(midbottom=(ANCHO - 235, SUELO))]

        self.ip, self.puerto = ip, puerto
        self.modo, self.estado = "local", Estado()
        self.canal = self.srv = self.tarea = self.rev = None
        self.mensaje, self.sin_rival, self.limite = "", False, 0
        self.inicio()

    # ---------- utilidades de dibujo ----------
    def texto(self, txt, fuente, color, pos, ancla="center", borde=2):
        img = fuente.render(txt, True, color)
        r = img.get_rect(**{ancla: pos})
        if borde:
            sombra = fuente.render(txt, True, (0, 0, 0))
            for dx, dy in ((-borde, 0), (borde, 0), (0, -borde), (0, borde)):
                self.win.blit(sombra, r.move(dx, dy))
        self.win.blit(img, r)

    def panel(self, rect, alpha=175):
        s = pygame.Surface(pygame.Rect(rect).size, pygame.SRCALPHA)
        pygame.draw.rect(s, (50, 28, 14, alpha), s.get_rect(), border_radius=14)
        pygame.draw.rect(s, (255, 200, 110, 235), s.get_rect(), width=3, border_radius=14)
        self.win.blit(s, pygame.Rect(rect).topleft)

    def corazon(self, x, y, color):
        pygame.draw.circle(self.win, color, (x + 8, y + 8), 8)
        pygame.draw.circle(self.win, color, (x + 24, y + 8), 8)
        pygame.draw.polygon(self.win, color, [(x, y + 11), (x + 32, y + 11), (x + 16, y + 30)])

    def bala(self, x, y):
        pygame.draw.rect(self.win, (225, 175, 60), (x, y + 6, 12, 20), border_radius=3)
        pygame.draw.circle(self.win, (190, 120, 40), (x + 6, y + 7), 6)

    def dibujar_boton(self, b):
        color = (90, 80, 75) if b.apagado() else b.color
        if not b.apagado() and b.rect.collidepoint(pygame.mouse.get_pos()):
            color = tuple(min(255, c + 35) for c in color)
        pygame.draw.rect(self.win, color, b.rect, border_radius=12)
        pygame.draw.rect(self.win, (255, 215, 130), b.rect, width=3, border_radius=12)
        self.texto(b.texto, self.fM, (170, 160, 150) if b.apagado() else CREMA, b.rect.center)

    # ---------- navegacion ----------
    def ir(self, pantalla, botones, atras):
        self.pantalla, self.botones, self.atras, self.mensaje = pantalla, botones, atras, ""

    def fila(self, items, y0):
        """Botones numerados 1, 2, 3... (tambien responden a esas teclas)."""
        return [Boton((ANCHO // 2 - 180, y0 + i * 70, 360, 58), f"{i + 1}  {t}", a, c) for i, (t, a, c) in enumerate(items)]

    def menu(self, titulo, items, atras):
        self.titulo = titulo
        self.ir("MENU", self.fila(items, 215), atras)

    def inicio(self):
        self.cerrar_red()
        self.menu("DUELO DE VAQUEROS", [("Jugar", self.menu_modo, BTN), ("Salir", self.salir, BTN)], self.salir)

    def menu_modo(self):
        self.cerrar_red()
        self.menu("Elige el modo", [("Local (misma PC)", lambda: self.partida("local"), BTN),
                                    ("Servidor (Jugador 1)", lambda: self.config("servidor"), BTN),
                                    ("Cliente (Jugador 2)", lambda: self.config("cliente"), BTN),
                                    ("Atras", self.inicio, BTN_ATRAS)], self.inicio)

    def config(self, modo):
        self.modo = modo
        self.campos = ([["IP del servidor", self.ip]] if modo == "cliente" else []) + [["Puerto", str(self.puerto)]]
        self.campo = 0
        self.ir("CONFIG", [Boton((ANCHO // 2 - 180, 430, 360, 58), "Conectar" if modo == "cliente" else "Iniciar servidor",
                                 self.conectar, BTN_OK),
                           Boton((ANCHO // 2 - 100, 500, 200, 58), "Atras", self.menu_modo, BTN_ATRAS)], self.menu_modo)

    def aviso(self, titulo, texto, boton="Cancelar", accion=None, color=DORADO):
        self.av = (titulo, texto.split("\n"), color)
        self.ir("AVISO", [Boton((ANCHO // 2 - 120, 500, 240, 58), boton, accion or self.menu_modo, BTN_ATRAS)], self.menu_modo)

    def error(self, texto):
        self.cerrar_red()
        self.aviso("Error de red", texto, "Volver al menú", self.inicio, (255, 120, 100))

    def cerrar_red(self):
        if self.canal:
            self.canal.cerrar()
        if self.srv:
            self.srv.close()
        self.canal = self.srv = self.tarea = None

    def salir(self):
        self.cerrar_red()
        pygame.quit()
        sys.exit()

    def conectar(self):
        puerto = self.campos[-1][1]
        ip = self.campos[0][1].strip() if self.modo == "cliente" else ""
        if not (puerto.isdigit() and 0 < int(puerto) < 65536):
            self.mensaje = "Puerto no válido (1-65535)"
            return
        if self.modo == "cliente" and not ip:
            self.mensaje = "Escribe la IP del servidor"
            return
        self.ip, self.puerto = ip or self.ip, int(puerto)
        if self.modo == "servidor":
            try:
                self.srv = srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                srv.bind(("0.0.0.0", self.puerto))
                srv.listen(1)
                srv.settimeout(0.5)
            except OSError as e:
                return self.error(f"No se pudo abrir el puerto {self.puerto}.\n{e}")

            def aceptar():
                while True:
                    try:
                        return srv.accept()[0]
                    except socket.timeout:
                        continue
            self.tarea = hilo(aceptar)
            self.aviso("Esperando al Jugador 2...", f"Puerto: {self.puerto}\nIP de esta máquina (escríbela en el cliente):\n"
                       + "\n".join(ips_locales()[:3]))
        else:
            self.tarea = hilo(lambda: socket.create_connection((self.ip, self.puerto), timeout=6))
            self.aviso("Conectando...", f"{self.ip}:{self.puerto}")

    # ---------- partida ----------
    def partida(self, modo):
        self.modo, self.estado = modo, Estado()
        self.fase, self.sel, self.turno, self.rev, self.sin_rival = "ELEGIR", [None, None], 0, None, False
        acciones = [("Disparar", (190, 50, 45)), ("Recargar", (185, 135, 35)), ("Defenderse", (45, 100, 190))]
        elegir_fase = lambda: self.fase == "ELEGIR"
        sin_balas = lambda: self.estado.b[self.activo()] == 0
        self.ir("JUEGO", [Boton((ANCHO // 2 - 135, 430 + i * 64, 270, 54), f"{i + 1}  {t}", lambda a=i + 1: self.elegir(a),
                                c, elegir_fase, sin_balas if i == 0 else None) for i, (t, c) in enumerate(acciones)], self.inicio)

    def activo(self):
        """Vaquero (0/1) que esta eligiendo en esta ventana."""
        return self.turno if self.modo == "local" else int(self.modo == "cliente")

    def elegir(self, a):
        if self.pantalla != "JUEGO" or self.fase != "ELEGIR":
            return
        i = self.activo()
        self.mensaje = validar(self.estado.b[i], a)
        if self.mensaje:
            return
        if self.modo == "cliente":                    # la jugada se queda privada hasta que el servidor resuelve
            self.canal.enviar(f"ACCION|{a}")
            self.fase = "ESPERANDO"
            return
        self.sel[i] = a
        if self.modo == "local" and i == 0:
            self.turno = 1                            # el J1 no ve ni muestra su jugada; ahora elige el J2
        else:
            self.fase = "ESPERANDO"
            self.resolver()

    def resolver(self):
        if None in self.sel:
            return
        a, self.sel = tuple(self.sel), [None, None]
        prev = (list(self.estado.v), list(self.estado.b))
        texto = self.estado.jugar(*a)
        if self.modo == "servidor":
            self.canal.enviar(self.estado.resultado(*a, texto))
        self.revelar(a, texto, prev)

    def revelar(self, a, texto, prev):
        self.fase, self.rev = "REVELAR", {"a": a, "txt": texto, "prev": prev, "t0": time.time()}

    def revancha(self):
        if self.modo == "servidor" and self.sin_rival:
            return
        self.partida(self.modo)
        if self.modo == "servidor":
            self.canal.enviar(self.estado.inicio())

    def final(self):
        items = ([("Revancha" if self.modo == "servidor" else "Jugar de nuevo", self.revancha, BTN_OK)] if self.modo != "cliente" else [])
        self.ir("FINAL", self.fila(items + [("Menú principal", self.inicio, BTN_ATRAS)], 430 if items else 500), self.inicio)
        if items:
            self.botones[0].apagado = lambda: self.sin_rival

    # ---------- mensajes de red ----------
    def sondear(self):
        for m in self.canal.recibir():
            if self.canal is None:                    # un mensaje anterior cerro la conexion
                return
            self.procesar(m)
        if self.canal and self.canal.cerrado:
            if self.pantalla == "FINAL":
                self.sin_rival = True
            else:
                self.error("El otro jugador se desconectó.")

    def procesar(self, m):
        tipo, *resto = m.replace(";", "|").split("|")
        d = dict(x.split("=", 1) for x in resto if "=" in x)
        e = self.estado
        try:
            if self.modo == "servidor":
                if tipo == "ACCION" and self.pantalla == "JUEGO" and not e.ganador:
                    a = int(resto[0])
                    err = validar(e.b[1], a)          # el servidor valida otra vez la jugada del cliente
                    if err:
                        self.canal.enviar("ERROR|" + err)
                    elif self.sel[1] is None:
                        self.sel[1] = a
                        self.resolver()
            elif tipo == "INICIO":
                self.partida("cliente")
                self.estado.v, self.estado.b = [int(d["v1"]), int(d["v2"])], [int(d["b1"]), int(d["b2"])]
            elif tipo == "ERROR":
                self.mensaje, self.fase = resto[0], "ELEGIR"
            elif tipo == "RESULTADO" and self.pantalla == "JUEGO":
                prev = (list(e.v), list(e.b))
                e.v, e.b = [int(d["v1"]), int(d["v2"])], [int(d["b1"]), int(d["b2"])]
                e.ganador, e.muerte, e.ronda = int(d["ganador"]), bool(int(d["muerte"])), int(d["ronda"]) + 1
                self.revelar((int(d["a1"]), int(d["a2"])), d["msg"], prev)
        except (ValueError, IndexError, KeyError):
            self.error("Mensaje inválido recibido:\n" + m[:80])

    # ---------- bucle y eventos ----------
    def ejecutar(self):
        while True:
            for e in pygame.event.get():
                self.evento(e)
            self.actualizar()
            self.dibujar()
            pygame.display.flip()
            self.reloj.tick(FPS)

    def actualizar(self):
        t = self.tarea
        if t and "error" in t:
            self.error(f"No se pudo conectar.\n{t['error']}" if self.modo == "cliente" else t["error"])
        elif t and "sock" in t:                       # llego el Jugador 2 / conectamos con el servidor
            self.tarea, self.canal, self.limite = None, Canal(t["sock"]), time.time() + 8
            if self.modo == "servidor":
                self.srv.close()
                self.srv = None
                self.partida("servidor")
                self.canal.enviar(self.estado.inicio())
        if self.canal:
            self.sondear()
        if self.pantalla == "AVISO" and self.canal and time.time() > self.limite:
            self.error("El servidor no respondió.")
        if self.rev and time.time() - self.rev["t0"] >= DURACION:
            self.rev = None
            if self.estado.ganador:
                self.final()
            else:
                self.fase, self.turno = "ELEGIR", 0

    def saltar(self):
        if self.rev and time.time() - self.rev["t0"] > 1.0:
            self.rev["t0"] -= DURACION

    def rect_campo(self, i):
        return pygame.Rect(ANCHO // 2 - 180, 250 + i * 85, 360, 46)

    def evento(self, e):
        if e.type == pygame.QUIT:
            self.salir()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for b in self.botones:
                if b.visible() and b.rect.collidepoint(e.pos):
                    return b.accion()
            for i in range(len(self.campos) if self.pantalla == "CONFIG" else 0):
                if self.rect_campo(i).collidepoint(e.pos):
                    self.campo = i
            self.saltar()
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                return self.atras()
            if self.pantalla == "CONFIG":
                c = self.campos[self.campo]
                if e.key == pygame.K_TAB:
                    self.campo = (self.campo + 1) % len(self.campos)
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.botones[0].accion()
                elif e.key == pygame.K_BACKSPACE:
                    c[1] = c[1][:-1]
                elif e.unicode and len(c[1]) < 40 and (e.unicode.isdigit() or (c[0] != "Puerto" and (e.unicode.isalnum() or e.unicode in ".-"))):
                    c[1] += e.unicode
            elif self.pantalla in ("MENU", "JUEGO", "FINAL"):
                for i, b in enumerate(self.botones):
                    if e.key in (pygame.K_1 + i, pygame.K_KP1 + i) and b.visible():
                        return b.accion()
                if e.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.saltar()

    # ---------- dibujo ----------
    def dibujar(self):
        self.win.blit(self.fondo, self.fondo_pos)
        p = self.pantalla
        if p == "JUEGO":
            self.dibujar_juego()
        elif p == "FINAL":
            self.dibujar_final()
        else:
            for i in (0, 1):
                self.win.blit(self.spr[i], self.rect[i])
            if p == "MENU":
                self.texto(self.titulo, self.fT, DORADO, (ANCHO // 2, 135), borde=4)
            elif p == "CONFIG":
                self.dibujar_config()
            else:
                titulo, lineas, color = self.av
                self.panel((ANCHO // 2 - 330, 120, 660, 340))
                self.texto(titulo, self.fG, color, (ANCHO // 2, 175), borde=3)
                for k, l in enumerate(lineas[:5]):
                    self.texto(l[:60], self.fM, CREMA, (ANCHO // 2, 245 + k * 38))
        for b in self.botones:
            if b.visible():
                self.dibujar_boton(b)

    def dibujar_config(self):
        self.texto("Servidor (Jugador 1)" if self.modo == "servidor" else "Cliente (Jugador 2)", self.fG, DORADO, (ANCHO // 2, 130), borde=3)
        for i, (nombre, valor) in enumerate(self.campos):
            r = self.rect_campo(i)
            self.texto(nombre, self.fP, CREMA, (r.x, r.y - 6), "bottomleft")
            pygame.draw.rect(self.win, (255, 245, 225), r, border_radius=8)
            pygame.draw.rect(self.win, DORADO if i == self.campo else (120, 80, 40), r, width=3, border_radius=8)
            cursor = "|" if i == self.campo and int(time.time() * 2) % 2 == 0 else ""
            self.texto(valor + cursor, self.fM, (50, 30, 15), (r.x + 12, r.centery), "midleft", borde=0)
        self.texto(self.mensaje or "TAB cambia de campo · ENTER confirma", self.fP,
                   (255, 120, 100) if self.mensaje else CREMA, (ANCHO // 2, 400))

    def hud(self):
        v, b = self.rev["prev"] if self.rev and time.time() - self.rev["t0"] < 0.95 else (self.estado.v, self.estado.b)
        for i in (0, 1):
            r = pygame.Rect(20 if i == 0 else ANCHO - 320, 14, 300, 104)
            self.panel(r)
            tu = " (Tú)" if self.modo != "local" and i == self.activo() else ""
            self.texto(f"VAQUERO {i + 1}{tu}", self.fM, (255, 110, 110) if i == 0 else (120, 165, 255), (r.x + 14, r.y + 8), "topleft")
            for k in range(VIDAS):
                self.corazon(r.x + 16 + k * 40, r.y + 46, ROJO if k < v[i] else GRIS)
            for k in range(min(b[i], 6)):
                self.bala(r.x + 160 + k * 22, r.y + 42)
            self.texto(f"Vidas {max(v[i], 0)}    Balas {b[i]}", self.fP, CREMA, (r.x + 14, r.y + 78), "topleft", 1)
        self.panel((ANCHO // 2 - 120, 14, 240, 60))
        self.texto(f"RONDA {self.estado.ronda - bool(self.rev)}", self.fM, DORADO, (ANCHO // 2, 44))
        self.texto({"local": "Modo local", "servidor": "Servidor", "cliente": "Cliente"}[self.modo], self.fP, CREMA, (ANCHO // 2, 92), borde=1)

    def dibujar_juego(self):
        r = self.rev
        t = time.time() - r["t0"] if r else 0
        a = r["a"] if r else (0, 0)
        golpe = [impacta(a[1], a[0]), impacta(a[0], a[1])] if r else [False, False]
        for i in (0, 1):
            g = golpe[i] and 0.95 <= t < 1.7
            self.win.blit(self.spr_rojo[i] if g else self.spr[i], self.rect[i].move(int(math.sin(t * 55) * 7) if g else 0, 0))
        self.hud()
        y = 215 if self.estado.muerte else 160
        if self.estado.muerte and not r:
            self.panel((ANCHO // 2 - 260, 128, 520, 48))
            self.texto("¡MUERTE SÚBITA! 1 vida y 1 bala", self.fM, (255, 120, 80), (ANCHO // 2, 152))
        if r:
            return self.dibujar_revelacion(t, a, golpe)
        if self.fase == "ELEGIR":
            titulo = f"Turno del Vaquero {self.turno + 1}" if self.modo == "local" else "¡Tu turno! Elige tu acción"
            sub = "(el otro jugador no debe mirar)" if self.modo == "local" else "Tu jugada es privada hasta que juegue el rival"
            self.texto(titulo, self.fG, DORADO, (ANCHO // 2, y), borde=3)
            self.texto(sub, self.fP, CREMA, (ANCHO // 2, y + 40))
        else:
            self.texto("Jugada enviada", self.fG, VERDE, (ANCHO // 2, y), borde=3)
            self.texto(f"Esperando al {'Jugador 2' if self.modo == 'servidor' else 'Jugador 1'}...", self.fM, CREMA, (ANCHO // 2, y + 45))
        if self.mensaje:
            self.panel((ANCHO // 2 - 250, 380, 500, 40))
            self.texto(self.mensaje, self.fP, (255, 120, 100), (ANCHO // 2, 400), borde=1)

    def dibujar_revelacion(self, t, a, golpe):
        etiquetas = {DISPARAR: ("¡DISPARA!", (255, 110, 90)), RECARGAR: ("RECARGA", DORADO), DEFENDER: ("¡SE DEFIENDE!", (130, 210, 255))}
        for i in (0, 1):
            r, o = self.rect[i], 1 - i
            if t >= 0.1:
                txt, col = etiquetas[a[i]]
                self.texto(txt, self.fM, col, (r.centerx, r.top - 14))
            if a[i] == DEFENDER and t >= 0.2:                                  # escudo
                e = pygame.Surface(r.inflate(44, 30).size, pygame.SRCALPHA)
                pygame.draw.ellipse(e, (90, 200, 255, 55 + (90 if impacta(a[o], DEFENDER) and 0.9 < t < 1.3 else 0)), e.get_rect())
                pygame.draw.ellipse(e, (175, 235, 255, 210), e.get_rect(), width=4)
                self.win.blit(e, r.inflate(44, 30).topleft)
            if a[i] == RECARGAR and 0.2 <= t < 1.4:                            # +1 bala
                y = int(r.top + 90 - (t - 0.2) * 55)
                self.bala(r.centerx - 6, y)
                self.texto("+1", self.fM, DORADO, (r.centerx + 30, y))
            if a[i] == DISPARAR:                                               # bala viajando hacia el rival
                ro, y = self.rect[o], r.top + int(r.height * 0.35)
                x0 = r.right if i == 0 else r.left
                x1 = (ro.left - 22 if i == 0 else ro.right + 22) if a[o] == DEFENDER else ro.centerx
                if 0.4 <= t < 0.55:
                    pygame.draw.circle(self.win, (255, 235, 130), (x0, y), 20)
                if 0.4 <= t < 0.95:
                    x, s = x0 + (x1 - x0) * (t - 0.4) / 0.55, 1 if i == 0 else -1
                    pygame.draw.line(self.win, (255, 220, 120), (x - 45 * s, y), (x, y), 4)
                    pygame.draw.circle(self.win, (255, 245, 170), (int(x), y), 7)
            if golpe[i] and 0.95 <= t < 1.9:
                self.texto("-1", self.fG, (255, 90, 90), (r.centerx, int(r.top + 40 - (t - 0.95) * 50)), borde=3)
        if t >= 1.3:
            self.panel((ANCHO // 2 - 230, 180, 460, 56))
            self.texto(self.rev["txt"], self.fM, (255, 120, 80) if "súbita" in self.rev["txt"] else CREMA, (ANCHO // 2, 208))

    def dibujar_final(self):
        g = self.estado.ganador
        perdedor = 2 - g
        oscuro = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        oscuro.fill((0, 0, 0, 120))
        self.win.blit(oscuro, (0, 0))
        self.win.blit(self.spr[g - 1], self.rect[g - 1].move(0, -8 + int(math.sin(time.time() * 4) * 6)))
        caido = pygame.transform.rotate(self.spr_oscuro[perdedor], 90 if perdedor == 0 else -90)
        self.win.blit(caido, caido.get_rect(midbottom=(self.rect[perdedor].centerx, SUELO + 6)))
        if self.modo == "local":
            titulo, color, sub = f"¡GANA EL VAQUERO {g}!", DORADO, "Fin del duelo"
        elif g == (1 if self.modo == "servidor" else 2):
            titulo, color, sub = "¡VICTORIA!", DORADO, "Ganaste el duelo"
        else:
            titulo, color, sub = "DERROTA", (235, 70, 60), "Perdiste el duelo"
        self.texto(titulo, self.fT, color, (ANCHO // 2, 150), borde=5)
        self.texto(sub, self.fM, CREMA, (ANCHO // 2, 215))
        self.texto(f"Vaquero 1: {max(self.estado.v[0], 0)} vidas   |   Vaquero 2: {max(self.estado.v[1], 0)} vidas", self.fP, CREMA, (ANCHO // 2, 260))
        if self.modo == "cliente":
            self.texto("El servidor se desconectó" if self.sin_rival else "Esperando la revancha del servidor...", self.fP, CREMA, (ANCHO // 2, 440))
        elif self.sin_rival:
            self.texto("El Jugador 2 se desconectó", self.fP, (255, 120, 100), (ANCHO // 2, 400))


if __name__ == "__main__":
    Juego(sys.argv[1] if len(sys.argv) > 1 else IP,
          int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else PUERTO).ejecutar()

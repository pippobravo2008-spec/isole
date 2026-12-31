"""ISOLE DEI SIGILLI - avventura per Android (pygame / Pydroid 3).

Comandi touch: joystick a sinistra, FUOCO / LAMA / AZIONE a destra.
Su PC: WASD o frecce, SPAZIO spara, X lama, E azione, M mappa, ESC indietro.
"""
import json
import math
import os
import random
import sys

import pygame

W, H = 960, 540
SEA_W, SEA_H = 5600, 4000
ISLE_W, ISLE_H = 2800, 2200
GRID = 10              # pixel per cella del terreno
RX, RY = 1050, 830     # semiassi dell'isola esplorabile
DAY = 240              # secondi per un giorno intero
ISLE_C = (ISLE_W / 2, ISLE_H / 2)
# nell'APK salva nella cartella privata, che resta anche dopo un aggiornamento
SAVE_DIR = ((os.environ.get("ANDROID_PRIVATE") if "ANDROID_ARGUMENT" in os.environ else None)
            or os.path.dirname(os.path.abspath(__file__)))
SAVE_FILE = os.path.join(SAVE_DIR, "salvataggio.json")

WHITE = (245, 245, 235)
BLACK = (15, 15, 20)
GOLD = (255, 205, 60)
RED = (210, 55, 55)
GREEN = (60, 160, 70)
SAND = (228, 205, 140)
BROWN = (125, 80, 40)
GREY = (110, 115, 125)

# nome, posizione in mare, raggio, sigilli richiesti, enigma
ISLANDS = [
    ("Isola delle Palme", (1163, 2945), 240, 0, "memoria"),
    ("Isola del Teschio", (2325, 3410), 225, 0, "indovinello"),
    ("Isola Smeralda", (930, 1705), 255, 0, "numeri"),
    ("Isola del Vulcano", (2790, 2015), 275, 2, "luci"),
    ("Isola delle Nebbie", (2015, 775), 240, 2, "codice"),
    ("Isola di Giada", (4185, 3100), 255, 4, "scorrimento"),
    ("Isola dei Coralli", (3875, 1085), 240, 4, "memoria"),
    ("Isola del Re Perduto", (4960, 2015), 320, 6, "luci"),
]
FINAL = len(ISLANDS) - 1
START = (1628, 2868)

# nome: (velocita nave, forza onde, intensita mostri)
WEATHER = {
    "Mare calmo": (1.0, 0, 0.6),
    "Vento forte": (1.2, 25, 0.8),
    "Pioggia": (0.9, 15, 1.0),
    "Nebbia": (0.8, 0, 1.2),
    "TEMPESTA": (0.65, 70, 1.7),
}

RIDDLES = [
    ("Ho citta senza case, fiumi senza acqua e monti senza alberi. Cosa sono?",
     ["Un deserto", "Una mappa", "Un sogno"], 1),
    ("Piu ne togli, piu diventa grande. Cos'e?",
     ["Una buca", "Un tesoro", "Un'onda"], 0),
    ("Parlo senza bocca e ascolto senza orecchie. Chi sono?",
     ["Il vento", "L'eco", "La conchiglia"], 1),
    ("Ha i denti ma non morde. Cos'e?",
     ["Lo squalo", "Il pettine", "Il teschio"], 1),
]


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def norm(dx, dy):
    d = math.hypot(dx, dy)
    return (dx / d, dy / d) if d else (0.0, 0.0)


def mix(a, b, f):
    f = max(0.0, min(1.0, f))
    return tuple(int(x + (y - x) * f) for x, y in zip(a, b))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


# ---------------------------------------------------------------- TERRENO
def value_noise(seed, w, h, scale):
    """Rumore morbido w x h (lista di righe), valori 0..1."""
    rng = random.Random(seed)
    gw, gh = int(w / scale) + 2, int(h / scale) + 2
    lat = [[rng.random() for _ in range(gw)] for _ in range(gh)]
    xs = []
    for x in range(w):
        f = x / scale
        i = int(f)
        f -= i
        xs.append((i, f * f * (3 - 2 * f)))
    out = []
    for y in range(h):
        f = y / scale
        j = int(f)
        f -= j
        f = f * f * (3 - 2 * f)
        row = [a + (b - a) * f for a, b in zip(lat[j], lat[j + 1])]
        out.append([row[i] + (row[i + 1] - row[i]) * t for i, t in xs])
    return out


def terrain(seed, w, h, rx, ry):
    """Altezze: <0 acqua, >0 terra. rx, ry = semiassi dell'isola in celle."""
    a = value_noise(seed * 7 + 1, w, h, max(2, rx * 0.55))
    b = value_noise(seed * 7 + 2, w, h, max(2, rx * 0.22))
    c = value_noise(seed * 7 + 3, w, h, max(2, rx * 0.08))
    cx, cy = w / 2, h / 2
    out = []
    for y in range(h):
        dy = ((y - cy) / ry) ** 2
        out.append([1 - ((x - cx) / rx) ** 2 - dy + (p - 0.5) * 0.9 + (q - 0.5) * 0.5 + (r - 0.5) * 0.22
                    for x, (p, q, r) in enumerate(zip(a[y], b[y], c[y]))])
    return out


PALETTE = [(-0.60, (20, 78, 128)), (-0.30, (30, 112, 158)), (-0.12, (60, 175, 185)),
           (-0.02, (140, 218, 205)), (0.00, (235, 244, 232)), (0.02, (176, 148, 100)),
           (0.07, (226, 204, 144)), (0.17, (232, 212, 150)), (0.23, (128, 160, 72)),
           (0.50, (76, 132, 54)), (0.78, (40, 96, 46)), (0.98, (92, 100, 70)),
           (1.12, (138, 130, 120)), (1.45, (205, 202, 196))]


def color_at(v):
    if v <= PALETTE[0][0]:
        return PALETTE[0][1]
    for (a, ca), (b, cb) in zip(PALETTE, PALETTE[1:]):
        if v <= b:
            return mix(ca, cb, (v - a) / (b - a))
    return PALETTE[-1][1]


def paint(surf, hm, seed, volcano=False, alpha=False):
    """Colora il terreno con luce da nord-ovest (rilievo ombreggiato)."""
    h, w = len(hm), len(hm[0])
    grain = value_noise(seed + 99, w, h, 3)
    lut = [color_at(-0.6 + i * 0.01) for i in range(206)]
    for y in range(h):
        up, row = hm[max(0, y - 1)], hm[y]
        for x in range(w):
            v = row[x]
            r, g, b = lut[max(0, min(205, int((v + 0.6) * 100)))]
            if volcano and v > 0.72:
                r, g, b = (255, 100, 30) if v > 1.22 else (88, 74, 72)
            if v > 0.02:
                slope = v - up[x - 1 if x else 0]
                k = 1 + max(-0.38, min(0.34, slope * (3.2 if v > 0.22 else 1.2)))
                k += (grain[y][x] - 0.5) * 0.22
            else:
                k = 1 + (grain[y][x] - 0.5) * 0.08
            col = (min(255, int(r * k)), min(255, int(g * k)), min(255, int(b * k)))
            if alpha:
                col += (0 if v < -0.55 else int(min(1, (v + 0.55) * 3) * 255),)
            surf.set_at((x, y), col)


# (ora 0..1, colore della luce)
SKY = [(0.00, (255, 214, 190)), (0.10, (255, 255, 255)), (0.48, (255, 250, 238)),
       (0.60, (255, 172, 118)), (0.70, (72, 86, 148)), (0.90, (62, 76, 138)),
       (1.00, (255, 214, 190))]


# ---------------------------------------------------------------- ENIGMI
class Puzzle:
    """Tutti gli enigmi: draw(), tap(pos), update(dt); 'solved' quando vinto."""

    def __init__(self, game, kind, isle):
        self.g, self.kind, self.solved = game, kind, False
        self.msg = ""
        if kind == "memoria":
            self.length = 4 if isle == 0 else 6
            self.new_sequence()
        elif kind == "indovinello":
            self.q, self.options, self.right = random.choice(RIDDLES)
        elif kind == "numeri":
            a, step = random.randint(2, 7), random.randint(2, 5)
            seq = [a]
            for i in range(4):
                seq.append(seq[-1] + step + i)
            answer = seq.pop()
            self.q = "Completa la sequenza: " + ", ".join(map(str, seq)) + ", ?"
            opts = [answer, answer - 1, answer + 2]
            random.shuffle(opts)
            self.options, self.right = [str(o) for o in opts], opts.index(answer)
        elif kind == "luci":
            self.cells = [True] * 9
            presses = random.sample(range(9), 5 if isle == FINAL else 3)
            for i in presses:
                self.toggle(i)
        elif kind == "codice":
            self.code = random.sample(range(1, 10), 3)
            self.entry = [0, 0, 0]
            a, b, c = self.code
            self.clues = [f"La prima + la seconda = {a + b}",
                          f"La seconda + la terza = {b + c}",
                          f"La prima + la terza = {a + c}"]
        elif kind == "scorrimento":
            self.tiles = [1, 2, 3, 4, 5, 6, 7, 8, 0]
            last = None
            while True:
                for _ in range(30):
                    z = self.tiles.index(0)
                    n = random.choice([i for i in self.neighbours(z) if i != last])
                    self.tiles[z], self.tiles[n] = self.tiles[n], 0
                    last = z
                if self.tiles != [1, 2, 3, 4, 5, 6, 7, 8, 0]:
                    break

    def new_sequence(self):
        self.seq = [random.randrange(4) for _ in range(self.length)]
        self.pos, self.show_t, self.flash = 0, -0.8, (-1, 0)

    @staticmethod
    def neighbours(i):
        x, y = i % 3, i // 3
        return [ny * 3 + nx for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
                if 0 <= nx < 3 and 0 <= ny < 3]

    def toggle(self, i):
        for j in [i] + self.neighbours(i):
            self.cells[j] = not self.cells[j]

    def grid_rect(self, i):
        return pygame.Rect(330 + (i % 3) * 102, 150 + (i // 3) * 102, 96, 96)

    def pad_rect(self, i):
        return pygame.Rect(300 + (i % 2) * 190, 150 + (i // 2) * 160, 170, 140)

    def option_rect(self, i):
        return pygame.Rect(230, 240 + i * 78, 500, 64)

    def dial_rect(self, i):
        return pygame.Rect(320 + i * 115, 290, 90, 100)

    def showing(self):
        return self.kind == "memoria" and self.show_t < self.length * 0.7

    def update(self, dt):
        if self.kind == "memoria":
            self.show_t += dt
            self.flash = (self.flash[0], self.flash[1] - dt)

    def tap(self, p):
        if self.kind == "memoria":
            if self.showing():
                return
            for i in range(4):
                if self.pad_rect(i).collidepoint(p):
                    self.flash = (i, 0.25)
                    if i == self.seq[self.pos]:
                        self.pos += 1
                        self.solved = self.pos == self.length
                    else:
                        self.new_sequence()
                        self.msg = "Sbagliato! Guarda di nuovo."
        elif self.kind in ("indovinello", "numeri"):
            for i in range(3):
                if self.option_rect(i).collidepoint(p):
                    if i == self.right:
                        self.solved = True
                    else:
                        self.g.hurt(10)
                        self.msg = "Risposta errata: una trappola ti ferisce!"
        elif self.kind == "luci":
            for i in range(9):
                if self.grid_rect(i).collidepoint(p):
                    self.toggle(i)
                    self.solved = all(self.cells)
        elif self.kind == "codice":
            for i in range(3):
                if self.dial_rect(i).collidepoint(p):
                    self.entry[i] = (self.entry[i] + 1) % 10
                    self.solved = self.entry == self.code
        elif self.kind == "scorrimento":
            for i in range(9):
                if self.grid_rect(i).collidepoint(p):
                    for n in self.neighbours(i):
                        if self.tiles[n] == 0:
                            self.tiles[n], self.tiles[i] = self.tiles[i], 0
                            break
                    self.solved = self.tiles == [1, 2, 3, 4, 5, 6, 7, 8, 0]

    def draw(self, s):
        g = self.g
        s.fill((35, 30, 45))
        titles = {"memoria": "Ripeti la sequenza degli idoli",
                  "indovinello": "L'indovinello dello sciamano",
                  "numeri": "La pietra dei numeri",
                  "luci": "Accendi tutte le torce",
                  "codice": "Il forziere a tre cifre (tocca per cambiare)",
                  "scorrimento": "Riordina la tavoletta da 1 a 8"}
        g.text(titles[self.kind], W // 2, 50, 40, GOLD, center=True)
        g.button(pygame.Rect(20, 20, 130, 50), "ESCI")
        if self.kind == "memoria":
            cols = [(190, 60, 60), (60, 140, 70), (60, 90, 180), (190, 160, 50)]
            lit = -1
            if self.showing() and self.show_t >= 0 and self.show_t % 0.7 < 0.45:
                lit = self.seq[int(self.show_t / 0.7)]
            elif self.flash[1] > 0:
                lit = self.flash[0]
            for i, c in enumerate(cols):
                if i == lit:
                    c = tuple(min(255, v + 90) for v in c)
                pygame.draw.rect(s, c, self.pad_rect(i), border_radius=20)
            g.text("Osserva..." if self.showing() else f"Tocca a te: {self.pos}/{self.length}",
                   W // 2, 105, 30, center=True)
        elif self.kind in ("indovinello", "numeri"):
            g.wrapped(self.q, W // 2, 110, 700, 34)
            for i, o in enumerate(self.options):
                g.button(self.option_rect(i), o)
        elif self.kind == "luci":
            g.text("Ogni torcia cambia anche quelle vicine", W // 2, 105, 28, center=True)
            for i in range(9):
                r = self.grid_rect(i)
                pygame.draw.rect(s, (80, 60, 40), r, border_radius=12)
                if self.cells[i]:
                    pygame.draw.circle(s, (255, 140, 30), r.center, 30)
                    pygame.draw.circle(s, GOLD, r.center, 16)
        elif self.kind == "codice":
            for n, c in enumerate(self.clues):
                g.text(c, W // 2, 120 + n * 45, 34, center=True)
            for i in range(3):
                g.button(self.dial_rect(i), str(self.entry[i]), 70)
        elif self.kind == "scorrimento":
            for i, v in enumerate(self.tiles):
                if v:
                    g.button(self.grid_rect(i), str(v), 60)
        g.text(self.msg, W // 2, 505, 28, (255, 140, 120), center=True)


# ---------------------------------------------------------------- GIOCO
class Game:
    JOY = (130, 410)
    B_FIRE = (850, 430)
    B_BLADE = (730, 470)
    B_ACT = (860, 300)
    B_DASH = (650, 490)
    B_MAP = pygame.Rect(830, 12, 115, 46)

    def __init__(self):
        os.environ.setdefault("SDL_IOS_ORIENTATIONS", "LandscapeLeft LandscapeRight")
        pygame.init()
        try:
            pygame.mixer.quit()
        except pygame.error:
            pass
        android = "ANDROID_ARGUMENT" in os.environ or "ANDROID_ROOT" in os.environ
        flags = pygame.FULLSCREEN if android else pygame.RESIZABLE
        self.window = pygame.display.set_mode((0, 0) if android else (W, H), flags)
        pygame.display.set_caption("Isole dei Sigilli")
        self.screen = pygame.Surface((W, H))
        self.clock = pygame.time.Clock()
        self.fonts = {}
        self.cache = {}
        self.parts, self.wake = [], []
        self.fingers = {}          # id dito -> "joy" / altro
        self.joy = (0.0, 0.0)
        self.state = "menu"
        self.toast, self.toast_t = "", 0
        self.puzzle = None
        self.new_game()

    # ---------- dati e salvataggio
    def new_game(self):
        self.hp, self.hull = 100, 100
        self.ammo, self.gold = 6, 0
        self.seals = set()
        self.taken = set()     # forzieri e proiettili gia raccolti
        self.ship = list(START)
        self.facing = (1.0, 0.0)
        self.bullets, self.spears, self.monsters, self.natives = [], [], [], []
        self.cool, self.blade_t, self.safe = 0, 0, 0
        self.weather, self.weather_t = "Mare calmo", 25
        self.isle = None
        self.time = 0
        self.day = DAY * 0.18
        self.dash_t, self.dash_cool, self.shake = 0, 0, 0
        self.floats, self.steps = [], []
        self.parts, self.wake = [], []

    def save(self):
        data = {"hp": self.hp, "hull": self.hull, "ammo": self.ammo, "gold": self.gold,
                "seals": list(self.seals), "taken": list(self.taken), "ship": self.ship}
        try:
            with open(SAVE_FILE, "w") as f:
                json.dump(data, f)
        except OSError:
            pass

    def load(self):
        try:
            with open(SAVE_FILE) as f:
                d = json.load(f)
            self.new_game()
            for k in ("hp", "hull", "ammo", "gold", "ship"):
                setattr(self, k, d[k])
            self.seals, self.taken = set(d["seals"]), set(d["taken"])
            return True
        except (OSError, ValueError, KeyError):
            return False

    # ---------- disegno di base
    def font(self, size):
        if size not in self.fonts:
            self.fonts[size] = pygame.font.Font(None, size)
        return self.fonts[size]

    def text(self, t, x, y, size=30, color=WHITE, center=False):
        img = self.font(size).render(str(t), True, color)
        r = img.get_rect(center=(x, y)) if center else img.get_rect(topleft=(x, y))
        self.screen.blit(img, r)

    def wrapped(self, t, cx, y, width, size):
        line = ""
        for word in t.split():
            test = (line + " " + word).strip()
            if self.font(size).size(test)[0] > width and line:
                self.text(line, cx, y, size, center=True)
                line, y = word, y + size
            else:
                line = test
        self.text(line, cx, y, size, center=True)

    def button(self, rect, label, size=34):
        pygame.draw.rect(self.screen, (80, 62, 45), rect, border_radius=14)
        pygame.draw.rect(self.screen, GOLD, rect, 3, border_radius=14)
        self.text(label, rect.centerx, rect.centery, size, center=True)

    def say(self, msg, secs=3):
        self.toast, self.toast_t = msg, secs

    # ---------- isole
    def loading(self, msg):
        k, ox, oy = self.viewport()
        self.screen.fill((14, 40, 66))
        self.text(msg, W // 2, H // 2, 44, GOLD, center=True)
        self.window.fill(BLACK)
        self.window.blit(pygame.transform.scale(self.screen, (int(W * k), int(H * k))), (ox, oy))
        pygame.display.flip()
        pygame.event.pump()

    def height(self, p):
        x, y = int(p[0] / GRID), int(p[1] / GRID)
        if 0 <= y < len(self.hm) and 0 <= x < len(self.hm[0]):
            return self.hm[y][x]
        return -1

    def make_land(self, i):
        gw, gh = ISLE_W // GRID + 1, ISLE_H // GRID + 1
        hm = terrain(i, gw, gh, RX / GRID, RY / GRID)
        rng = random.Random(100 + i)
        shrine = (ISLE_C[0] + rng.randint(-380, 380), ISLE_C[1] - rng.randint(380, 540))
        dock = (ISLE_C[0], ISLE_C[1] + RY - 90)

        def raise_at(p, rad, level):
            r = int(rad / GRID)
            px, py = int(p[0] / GRID), int(p[1] / GRID)
            for y in range(max(0, py - r), min(gh, py + r + 1)):
                for x in range(max(0, px - r), min(gw, px + r + 1)):
                    d = math.hypot(x - px, y - py) / r
                    if d < 1:
                        t = level * min(1, (1 - d) * 2.5)
                        if hm[y][x] < t:
                            hm[y][x] = t

        # sentiero garantito molo -> centro -> tempio
        route = [dock, (ISLE_C[0] + rng.randint(-250, 250), ISLE_C[1] + 100), shrine]
        for a, b in zip(route, route[1:]):
            for n in range(25):
                f = n / 24
                raise_at((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f), 90, 0.22)
        raise_at(shrine, 190, 0.35)
        raise_at(dock, 130, 0.14)
        return hm, shrine, dock, route

    def reachable_cells(self):
        """Celle di terra raggiungibili dal molo: li si mettono oggetti e nemici."""
        start = (int(self.dock[0] / GRID), int(self.dock[1] / GRID))
        seen, todo = {start}, [start]
        while todo:
            x, y = todo.pop()
            for n in ((x + 2, y), (x - 2, y), (x, y + 2), (x, y - 2)):
                if n not in seen and self.height((n[0] * GRID, n[1] * GRID)) > 0.05:
                    seen.add(n)
                    todo.append(n)
        return sorted(seen)

    def enter_island(self, i):
        self.loading(f"Sbarco su {ISLANDS[i][0]}...")
        self.isle = i
        self.parts, self.wake, self.floats, self.steps = [], [], [], []
        self.hm, self.shrine, self.dock, self.route = self.make_land(i)
        rng = random.Random(500 + i)
        cells = self.reachable_cells()
        used = [self.shrine, self.dock]

        def spot(gap=60, lo=0.08, hi=9.0, away=190):
            p = (self.dock[0], self.dock[1])
            for _ in range(300):
                x, y = rng.choice(cells)
                p = (x * GRID + rng.uniform(-6, 6), y * GRID + rng.uniform(-6, 6))
                if (lo < self.height(p) < hi and dist(p, self.shrine) > 170 and dist(p, self.dock) > away
                        and all(dist(p, q) > gap for q in used)):
                    break
            used.append(p)
            return p

        self.camp = spot(120, 0.08, 0.6, 260)
        self.ammo_items = [(f"a{i}-{n}", spot()) for n in range(8)]
        self.chests = [(f"t{i}-{n}", spot(90)) for n in range(4)]
        self.digs = [(f"x{i}-{n}", spot(90)) for n in range(3)]
        self.dig_n = 0
        self.barrels = [{"p": list(spot(70))} for _ in range(8)]
        self.fruits = [spot() for _ in range(6)]
        path = [(a[0] + (b[0] - a[0]) * k / 30, a[1] + (b[1] - a[1]) * k / 30)
                for a, b in zip(self.route, self.route[1:]) for k in range(31)]

        def beside_path(gap, lo, hi):          # niente ostacoli sul sentiero
            for _ in range(20):
                p = spot(gap, lo, hi)
                if all(dist(p, q) > 60 for q in path):
                    return p
            return None

        self.rocks = [(p, rng.uniform(0.7, 1.5)) for p in (beside_path(55, 0.08, 9) for _ in range(30)) if p]
        self.trees = [p for p in (beside_path(62, 0.07, 1.05) for _ in range(130)) if p]
        self.crabs = [{"p": list(spot(30, 0.02, 0.2)), "a": rng.random() * 6.28} for _ in range(14)]
        self.gulls = [[rng.uniform(0, ISLE_W), rng.uniform(0, ISLE_H), rng.uniform(50, 90)] for _ in range(6)]
        count = 6 + ISLANDS[i][3] // 2 + (3 if i == FINAL else 0)
        self.natives = []
        for _ in range(count):
            p = spot(80, 0.08, 9.0, 560)
            self.natives.append({"p": list(p), "hp": 2, "cd": random.uniform(1, 3), "see": False,
                                 "dir": (0, 0), "t": 0, "spear": rng.random() < 0.4})
        if self.cache.get("ground_id") != i:
            small = pygame.Surface((len(self.hm[0]), len(self.hm)))
            paint(small, self.hm, i, volcano=(i == 3))
            big = pygame.transform.smoothscale(small, (len(self.hm[0]) * GRID, len(self.hm) * GRID))
            self.decorate(big, i)
            self.cache["ground_id"], self.cache["ground"] = i, big
        self.pos = [self.dock[0], self.dock[1] - 50]
        self.cam = [clamp(self.pos[0] - W / 2, 0, ISLE_W - W), clamp(self.pos[1] - H / 2, 0, ISLE_H - H)]
        self.bullets, self.spears = [], []
        self.safe = 2
        self.state = "island"
        self.say(f"{ISLANDS[i][0]}: cerca il tempio. Le X nascondono tesori!", 4)

    def leave_island(self):
        self.state, self.isle = "sea", None
        self.parts, self.wake = [], []
        self.bullets, self.spears, self.natives, self.monsters = [], [], [], []
        self.safe = 4
        self.save()

    def solve_puzzle(self):
        self.seals.add(self.isle)
        self.puzzle = None
        self.gold += 100
        self.ammo += 5
        if self.isle == FINAL:
            self.state = "win"
            return
        self.state = "island"
        n = len(self.seals)
        new = [x[0] for x in ISLANDS if x[3] == n or (x[3] == n - 1 and x[3])]
        self.say(f"SIGILLO ottenuto ({n})! +100 oro, +5 colpi"
                 + (" - Nuove isole sbloccate!" if n in (2, 4, 6) and new else ""), 5)
        self.save()

    def near_dockable(self):
        for i, (_, p, r, *_rest) in enumerate(ISLANDS):
            if dist(self.ship, p) < r + 70:
                return i
        return None

    def context(self):
        """Azione disponibile nel punto in cui ci si trova."""
        if self.state == "sea":
            return "SBARCA" if self.near_dockable() is not None else None
        if self.state != "island":
            return None
        if dist(self.pos, self.dock) < 90:
            return "SALPA"
        if dist(self.pos, self.shrine) < 110:
            return "ENIGMA"
        if dist(self.pos, self.camp) < 70:
            return "RIPOSA"
        if any(k not in self.taken and dist(self.pos, p) < 50 for k, p in self.digs):
            return "SCAVA"
        return None

    # ---------- azioni
    def note(self, p, text, color):
        self.floats.append([p[0], p[1] - 40, str(text), color, 1.1])
        del self.floats[:-12]

    def phase(self):
        return (self.day / DAY) % 1.0

    def dash(self):
        if self.state == "island" and self.dash_cool <= 0:
            self.dash_t, self.dash_cool = 0.18, 0.9
            self.burst(self.pos, (235, 220, 170), 10, 90)

    def smash(self, b):
        if b not in self.barrels:
            return
        self.barrels.remove(b)
        self.burst(b["p"], (160, 110, 60), 16)
        roll = random.random()
        if roll < 0.5:
            self.ammo += 3
            self.note(b["p"], "+3 colpi", GOLD)
        elif roll < 0.75:
            self.hp = min(100, self.hp + 15)
            self.note(b["p"], "+15 salute", (120, 255, 140))
        else:
            self.gold += 20
            self.note(b["p"], "+20 oro", GOLD)

    def hurt(self, dmg):
        self.shake = 0.25
        if self.state == "island":
            self.note(self.pos, f"-{dmg}", (255, 90, 80))
        self.burst(self.pos, (220, 50, 50), 8)
        self.hp -= dmg
        if self.hp <= 0:
            self.die("Sei stato sconfitto!")

    def damage_ship(self, dmg):
        self.shake = 0.3
        self.burst(self.ship, (190, 140, 80), 12)
        self.hull -= dmg
        if self.hull <= 0:
            self.die("La nave e affondata!")

    def die(self, why):
        self.gold //= 2
        self.hp, self.hull = 100, 100
        self.ammo = max(self.ammo, 4)
        self.ship = list(START)
        self.parts, self.wake = [], []
        self.monsters, self.natives, self.spears, self.bullets = [], [], [], []
        self.puzzle, self.isle = None, None
        self.state = "dead"
        self.death_msg = why
        self.save()

    def fire(self):
        if self.state not in ("sea", "island") or self.cool > 0:
            return
        if self.ammo <= 0:
            self.say("Niente proiettili! Cercali sulle isole.")
            return
        self.ammo -= 1
        self.cool = 0.35
        me = self.ship if self.state == "sea" else self.pos
        targets = self.monsters if self.state == "sea" else self.natives
        d = self.facing
        self.burst((me[0] + d[0] * 32, me[1] + d[1] * 32), (255, 200, 90), 6, 90)
        if targets:   # mira assistita: comodo con il touch
            t = min(targets, key=lambda m: dist(m["p"], me))
            if dist(t["p"], me) < 420:
                d = norm(t["p"][0] - me[0], t["p"][1] - me[1])
        self.bullets.append({"p": list(me), "v": (d[0] * 600, d[1] * 600), "life": 0.8})

    def blade(self):
        if self.state not in ("sea", "island") or self.blade_t > 0:
            return
        self.blade_t = 0.5
        me = self.ship if self.state == "sea" else self.pos
        targets = self.monsters if self.state == "sea" else self.natives
        for t in targets[:]:
            if dist(t["p"], me) < 80:
                self.hit(t, targets)
        if self.state == "island":
            for b in self.barrels[:]:
                if dist(b["p"], me) < 80:
                    self.smash(b)

    def hit(self, t, targets):
        t["hp"] -= 1
        self.burst(t["p"], (235, 245, 255) if self.state == "sea" else (200, 60, 50), 10)
        dx, dy = norm(t["p"][0] - (self.ship if self.state == "sea" else self.pos)[0],
                      t["p"][1] - (self.ship if self.state == "sea" else self.pos)[1])
        t["p"][0] += dx * 35
        t["p"][1] += dy * 35
        if t["hp"] <= 0 and t in targets:
            targets.remove(t)
            self.gold += 25 if self.state == "sea" else 10

    def action(self):
        what = self.context()
        if what == "SBARCA":
            i = self.near_dockable()
            need = ISLANDS[i][3]
            if len(self.seals) >= need:
                self.enter_island(i)
            else:
                self.say(f"Isola bloccata: servono {need} sigilli.")
        elif what == "SALPA":
            self.leave_island()
        elif what == "ENIGMA":
            if self.isle in self.seals:
                self.say("Hai gia preso questo sigillo.")
            else:
                self.puzzle = Puzzle(self, ISLANDS[self.isle][4], self.isle)
                self.state = "puzzle"
        elif what == "RIPOSA":
            if any(dist(n["p"], self.pos) < 300 for n in self.natives):
                self.say("Nemici vicini: non puoi riposare.")
            else:
                self.hp = 100
                self.day = (int(self.day / DAY) + 1 + 0.1) * DAY
                self.say("Hai riposato fino al mattino. Salute piena.")
                self.save()
        elif what == "SCAVA":
            for key, p in self.digs:
                if key not in self.taken and dist(self.pos, p) < 50:
                    self.dig_n += 1
                    self.shake = 0.12
                    self.burst(p, (150, 110, 70), 16)
                    if self.dig_n >= 3:
                        self.dig_n = 0
                        self.taken.add(key)
                        g = random.randint(60, 150)
                        self.gold += g
                        self.ammo += 2
                        self.note(p, f"+{g} oro  +2 colpi", GOLD)
                    else:
                        self.note(p, f"scavo {self.dig_n}/3", WHITE)
                    break

    # ---------- aggiornamento
    def update(self, dt):
        self.toast_t -= dt
        if self.state == "menu":
            self.time += dt
        if self.state == "win":
            self.time += dt
        for q in self.parts:
            q[0] += q[2] * dt
            q[1] += q[3] * dt
            q[4] -= dt
        self.parts = [q for q in self.parts if q[4] > 0]
        if self.state == "puzzle":
            self.puzzle.update(dt)
            return
        if self.state not in ("sea", "island"):
            return
        self.time += dt
        self.cool -= dt
        self.blade_t -= dt
        self.safe -= dt
        self.day += dt
        self.dash_t -= dt
        self.dash_cool -= dt
        self.shake -= dt
        for f in self.floats:
            f[1] -= 28 * dt
            f[4] -= dt
        self.floats = [f for f in self.floats if f[4] > 0]
        keys = pygame.key.get_pressed()
        kx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        ky = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
        mx, my = norm(kx, ky) if (kx or ky) else self.joy
        if mx or my:
            self.facing = norm(mx, my)
        if self.state == "sea":
            self.update_sea(dt, mx, my)
            for w in self.wake:
                w[2] += dt
            self.wake = [w for w in self.wake if w[2] < 1.2]
            if (mx or my) and self.state == "sea" and (not self.wake or self.wake[-1][2] > 0.09):
                self.wake.append([self.ship[0] - self.facing[0] * 36,
                                  self.ship[1] - self.facing[1] * 36, 0.0])
        else:
            self.update_island(dt, mx, my)
            if self.state == "island":   # camera morbida che guarda avanti
                k = min(1, dt * 5)
                self.cam[0] += (clamp(self.pos[0] + self.facing[0] * 90 - W / 2, 0, ISLE_W - W) - self.cam[0]) * k
                self.cam[1] += (clamp(self.pos[1] + self.facing[1] * 60 - H / 2, 0, ISLE_H - H) - self.cam[1]) * k
        self.update_bullets(dt)

    def update_sea(self, dt, mx, my):
        self.weather_t -= dt
        if self.weather_t <= 0:
            self.weather = random.choices(list(WEATHER), weights=[35, 20, 20, 12, 13])[0]
            self.weather_t = random.uniform(18, 35)
            self.say(f"Il tempo cambia: {self.weather}")
        speed, waves, danger = WEATHER[self.weather]
        old = tuple(self.ship)
        self.ship[0] += mx * 190 * speed * dt + math.sin(self.time * 1.3) * waves * dt
        self.ship[1] += my * 190 * speed * dt + math.cos(self.time * 1.7) * waves * dt
        self.ship[0] = clamp(self.ship[0], 40, SEA_W - 40)
        self.ship[1] = clamp(self.ship[1], 40, SEA_H - 40)
        for _, p, r, *_rest in ISLANDS:     # non si naviga sulla terraferma
            if dist(self.ship, p) < r + 15:
                dx, dy = norm(old[0] - p[0], old[1] - p[1])
                self.ship = [p[0] + dx * (r + 16), p[1] + dy * (r + 16)]
        if self.weather == "TEMPESTA" and random.random() < dt * 0.12:
            self.say("Un fulmine colpisce la nave!", 2)
            self.damage_ship(6)
        if self.safe <= 0 and len(self.monsters) < 3 and random.random() < dt * 0.09 * danger:
            kind, hp, spd, dmg = random.choices(
                [("squalo", 2, 120, 8), ("serpente", 3, 100, 12), ("kraken", 6, 60, 20)],
                weights=[60, 30, 10 * danger])[0]
            a = random.random() * 6.283
            self.monsters.append({"kind": kind, "hp": hp, "spd": spd, "dmg": dmg, "cd": 0,
                                  "p": [self.ship[0] + math.cos(a) * 520,
                                        self.ship[1] + math.sin(a) * 520]})
        for m in self.monsters[:]:
            d = dist(m["p"], self.ship)
            m["cd"] -= dt
            if d > 800:
                self.monsters.remove(m)
                continue
            if d > 35:
                dx, dy = norm(self.ship[0] - m["p"][0], self.ship[1] - m["p"][1])
                m["p"][0] += dx * m["spd"] * dt
                m["p"][1] += dy * m["spd"] * dt
            if d < 50 and m["cd"] <= 0:
                m["cd"] = 1.6
                self.damage_ship(m["dmg"])
                if self.state != "sea":
                    return

    def walk(self, p, dx, dy, r=14):
        """Muove p evitando acqua profonda, alberi e rocce."""
        for ax, d in ((0, dx), (1, dy)):
            q = [p[0], p[1]]
            q[ax] += d
            if self.height(q) < -0.04:
                continue
            solid = False
            for t in self.trees:
                if abs(q[0] - t[0]) < 40 and abs(q[1] - t[1]) < 40 and dist(q, t) < r + 10 and dist(q, t) < dist(p, t):
                    solid = True
                    break
            if not solid:
                for t, k in self.rocks:
                    if dist(q, t) < r + 16 * k and dist(q, t) < dist(p, t):
                        solid = True
                        break
            if not solid:
                p[ax] = q[ax]

    def update_island(self, dt, mx, my):
        wet = self.height(self.pos) < 0.02
        speed = (130 if wet else 215) * (2.8 if self.dash_t > 0 else 1)
        dx, dy = (self.facing if self.dash_t > 0 else (mx, my))
        old = tuple(self.pos)
        self.walk(self.pos, dx * speed * dt, dy * speed * dt)
        if dist(old, self.pos) > 0.5 and (not self.steps or dist(self.steps[-1][0], self.pos) > 26):
            self.steps.append([tuple(self.pos), 0.0])
            if wet:
                self.burst(self.pos, (220, 245, 250), 5, 60)
        for f in self.steps:
            f[1] += dt
        self.steps = [f for f in self.steps if f[1] < 5][-40:]
        for c in self.crabs:
            d = dist(c["p"], self.pos)
            if d < 110:
                c["a"] = math.atan2(c["p"][1] - self.pos[1], c["p"][0] - self.pos[0])
            elif random.random() < dt:
                c["a"] = random.random() * 6.28
            q = (c["p"][0] + math.cos(c["a"]) * (80 if d < 110 else 14) * dt,
                 c["p"][1] + math.sin(c["a"]) * (80 if d < 110 else 14) * dt)
            if self.height(q) > 0:
                c["p"] = list(q)
        for g in self.gulls:
            g[0] = (g[0] + g[2] * dt) % ISLE_W
            g[1] += math.sin(self.time + g[2]) * 12 * dt
        for b in self.barrels[:]:
            if any(dist(b["p"], q["p"]) < 24 for q in self.bullets):
                self.smash(b)
        for key, p in self.ammo_items:
            if key not in self.taken and dist(self.pos, p) < 42:
                self.taken.add(key)
                self.ammo += 4
                self.note(p, "+4 colpi", GOLD)
        for key, p in self.chests:
            if key not in self.taken and dist(self.pos, p) < 42:
                self.taken.add(key)
                g = random.randint(30, 90)
                self.gold += g
                self.hull = min(100, self.hull + 25)
                self.say(f"Tesoro! +{g} oro e legname per la nave (+25)")
        for f in self.fruits[:]:
            if self.hp < 100 and dist(self.pos, f) < 42:
                self.fruits.remove(f)
                self.hp = min(100, self.hp + 30)
                self.say("Frutto tropicale: +30 salute")
        for n in self.natives:
            d = dist(n["p"], self.pos)
            n["cd"] -= dt
            n["t"] -= dt
            sight = 250 if self.phase() > 0.66 else 340
            if d < sight and not n["see"] and self.safe <= 0:
                self.note(n["p"], "!", RED)
            n["see"] = d < sight and self.safe <= 0
            if n["see"]:
                n["dir"] = norm(self.pos[0] - n["p"][0], self.pos[1] - n["p"][1])
                spd = 105
            else:
                if n["t"] <= 0:
                    a = random.random() * 6.283
                    n["dir"], n["t"] = (math.cos(a), math.sin(a)), random.uniform(1, 3)
                spd = 45
            if d > 28:
                self.walk(n["p"], n["dir"][0] * spd * dt, n["dir"][1] * spd * dt)
            if self.safe > 0 or n["cd"] > 0 or self.dash_t > 0:
                continue
            if d < 36:
                n["cd"] = 1.2
                self.hurt(10)
            elif n["spear"] and 100 < d < 300:
                n["cd"] = 2.8
                v = norm(self.pos[0] - n["p"][0], self.pos[1] - n["p"][1])
                self.spears.append({"p": list(n["p"]), "v": (v[0] * 260, v[1] * 260), "life": 1.4})
            if self.state != "island":
                return
        for s in self.spears[:]:
            s["p"][0] += s["v"][0] * dt
            s["p"][1] += s["v"][1] * dt
            s["life"] -= dt
            if dist(s["p"], self.pos) < 18 and self.dash_t <= 0:
                self.spears.remove(s)
                self.hurt(8)
                if self.state != "island":
                    return
            elif s["life"] <= 0:
                self.spears.remove(s)

    def update_bullets(self, dt):
        if self.state not in ("sea", "island"):
            return
        targets = self.monsters if self.state == "sea" else self.natives
        for b in self.bullets[:]:
            b["p"][0] += b["v"][0] * dt
            b["p"][1] += b["v"][1] * dt
            b["life"] -= dt
            for t in targets[:]:
                if dist(b["p"], t["p"]) < (45 if t.get("kind") == "kraken" else 26):
                    self.hit(t, targets)
                    b["life"] = 0
                    break
            if b["life"] <= 0:
                self.bullets.remove(b)

    # ---------- disegno
    # ---------- grafica: sprite preparati una volta sola (piu veloce sul telefono)
    def cached(self, key, make):
        if key not in self.cache:
            self.cache[key] = make()
        return self.cache[key]

    @staticmethod
    def layer(w, h):
        return pygame.Surface((w, h), pygame.SRCALPHA)

    def gradient(self, top, bottom):
        def make():
            g = pygame.Surface((W, H))
            for y in range(0, H, 4):
                pygame.draw.rect(g, mix(top, bottom, y / H), (0, y, W, 4))
            return g
        return self.cached(("grad", top, bottom), make)

    def ellipse_a(self, color, rect):
        """Ellisse semitrasparente (ombre, schiuma)."""
        x, y, w, h = (int(v) for v in rect)

        def make():
            e = self.layer(w, h)
            pygame.draw.ellipse(e, color, (0, 0, w, h))
            return e
        self.screen.blit(self.cached(("ell", color, w, h), make), (x, y))

    def water(self, cx, cy, top, bottom, amp):
        s, t = self.screen, self.time
        s.blit(self.gradient(top, bottom), (0, 0))
        light = mix(top, WHITE, 0.35)
        for row in range(-1, H // 56 + 2):
            y = row * 56 - int(cy) % 56
            wr = row + int(cy) // 56
            for col in range(-1, W // 110 + 2):
                x = col * 110 - int(cx) % 110 + (wr % 2) * 55
                wc = col + int(cx) // 110
                yy = y + math.sin(t * 2 + wc * 1.7 + wr) * amp
                pygame.draw.lines(s, light, False,
                                  [(x, yy + 5), (x + 9, yy), (x + 18, yy - 2),
                                   (x + 27, yy), (x + 36, yy + 5)], 2)
                if (wc * 7 + wr * 13) % 11 == 0 and math.sin(t * 3 + wc) > 0.6:
                    pygame.draw.circle(s, WHITE, (int(x + 60), int(yy + 20)), 2)

    @staticmethod
    def blob(cx, cy, r, seed, jag=0.09):
        rng = random.Random(seed)
        a1, a2 = rng.random() * 6, rng.random() * 6
        pts = []
        for i in range(48):
            a = i / 48 * math.tau
            k = 1 + math.sin(a * 3 + a1) * jag + math.sin(a * 7 + a2) * jag * 0.5
            pts.append((cx + math.cos(a) * r * k, cy + math.sin(a) * r * k))
        return pts

    def palm(self, s, x, y, k=1.0, sway=0.0):
        trunk = [(x, y), (x + 3 * k, y - 16 * k), (x + 8 * k + sway, y - 34 * k)]
        pygame.draw.lines(s, (105, 70, 38), False, trunk, max(2, int(9 * k)))
        for px, py in trunk[:2]:
            pygame.draw.line(s, (160, 115, 65), (px - 4 * k, py - 7 * k),
                             (px + 6 * k, py - 9 * k), max(1, int(2 * k)))
        tx, ty = trunk[-1]
        for i, (dx, dy) in enumerate(((-34, -2), (-24, -20), (2, -28), (27, -18), (35, 4), (-14, 14), (18, 16))):
            col = (38, 128, 58) if i % 2 else (58, 158, 66)
            mx, my = tx + dx * k * 0.55, ty + dy * k * 0.55 - 8 * k
            ex, ey = tx + dx * k + sway, ty + dy * k
            pygame.draw.polygon(s, col, [(tx, ty), (mx, my), (ex, ey), (mx - 2 * k, my + 10 * k)])
            pygame.draw.line(s, (120, 195, 90), (tx, ty), (mx, my + 3 * k), 1)
        for dx in (-5, 5):
            pygame.draw.circle(s, (120, 80, 35), (int(tx + dx * k), int(ty + 4 * k)), max(2, int(5 * k)))

    def island_sprite(self, i):
        """Isola vista dal mare: stessa forma di quella esplorabile."""
        r = ISLANDS[i][2]

        def make():
            size = int(r * 3)
            cell = 5
            n = size // cell
            hm = terrain(i, n, int(n * RY / RX), r / cell, r / cell * RY / RX)
            small = self.layer(len(hm[0]), len(hm))
            paint(small, hm, i, volcano=(i == 3), alpha=True)
            out = self.layer(size, size)
            big = pygame.transform.smoothscale(small, (size, int(size * RY / RX)))
            top = (size - big.get_height()) // 2
            out.blit(big, (0, top))
            rng = random.Random(i + 50)
            spots = []
            for _ in range(500):
                x, y = rng.randrange(len(hm[0])), rng.randrange(len(hm))
                if 0.12 < hm[y][x] < 0.95 and len(spots) < 45:
                    spots.append((x * size / len(hm[0]), top + y * big.get_height() / len(hm)))
            for x, y in sorted(spots, key=lambda p: p[1]):
                pygame.draw.ellipse(out, (0, 25, 10, 100), (x - 2, y - 5, 26, 11))
                if rng.random() < 0.45:
                    self.palm(out, x, y, rng.uniform(0.45, 0.65))
                else:
                    self.canopy(out, x, y - 12, rng.uniform(9, 14))
            c = size // 2
            if i == FINAL:
                for dx, h in ((-34, 50), (0, 72), (34, 50)):
                    pygame.draw.rect(out, (225, 178, 66), (c + dx - 15, c - h + 15, 30, h))
                    pygame.draw.rect(out, (160, 118, 40), (c + dx + 4, c - h + 15, 11, h))
                    pygame.draw.polygon(out, (170, 60, 50), [(c + dx - 20, c - h + 15), (c + dx, c - h - 15), (c + dx + 20, c - h + 15)])
            return out
        return self.cached(("isle", i), make)

    @staticmethod
    def canopy(s, x, y, r):
        """Chioma illuminata da nord-ovest."""
        for dx, dy, k in ((-0.6, 0.25, 0.75), (0.65, 0.2, 0.75), (0, 0.45, 0.8), (0, -0.35, 1.0)):
            cx, cy = x + dx * r, y + dy * r
            pygame.draw.circle(s, (24, 74, 38), (int(cx), int(cy)), max(2, int(r * k)))
            pygame.draw.circle(s, (48, 112, 48), (int(cx - r * 0.14), int(cy - r * 0.16)), max(1, int(r * k * 0.76)))
            pygame.draw.circle(s, (86, 150, 58), (int(cx - r * 0.26), int(cy - r * 0.3)), max(1, int(r * k * 0.42)))

    def decorate(self, g, i):
        """Dettagli fissi sul terreno."""
        rng = random.Random(i + 7)
        (a, b, c) = self.route
        for p, q in ((a, b), (b, c)):
            for n in range(45):
                f = n / 44
                x = p[0] + (q[0] - p[0]) * f + math.sin(f * 9) * 14 + rng.uniform(-5, 5)
                y = p[1] + (q[1] - p[1]) * f
                pygame.draw.ellipse(g, (164, 134, 88), (x - 24, y - 14, 48, 30))
                pygame.draw.ellipse(g, (188, 158, 106), (x - 17, y - 10, 32, 19))
        for _ in range(9000):
            x, y = rng.randrange(ISLE_W), rng.randrange(ISLE_H)
            v = self.height((x, y))
            if 0.24 < v < 0.95 and not (i == 3 and v > 0.72):
                col = rng.choice([(58, 112, 44), (96, 150, 62), (44, 94, 40)])
                for dx in (-5, 0, 5):
                    pygame.draw.line(g, col, (x, y), (x + dx, y - rng.randint(6, 12)), 2)
                if rng.random() < 0.08:
                    pygame.draw.circle(g, rng.choice([(250, 235, 120), (240, 130, 160), WHITE]), (x, y - 11), 3)
            elif 0.03 < v <= 0.2:
                pygame.draw.circle(g, rng.choice([(196, 170, 112), (246, 232, 180), (150, 140, 128)]), (x, y), rng.randint(1, 3))

    def tree_sprite(self, kind=0):
        def make():
            s = self.layer(150, 160)
            if kind == 0:
                self.palm(s, 66, 148, 1.85)
            else:
                pygame.draw.line(s, (80, 54, 32), (75, 148), (75, 95), 15)
                pygame.draw.line(s, (120, 84, 50), (71, 146), (71, 100), 4)
                self.canopy(s, 75, 72, 37)
            return s
        return self.cached(("tree", kind), make)

    def sun(self):
        """(inclinazione, lunghezza) delle ombre secondo l'ora."""
        f = self.phase()
        if f > 0.66:
            return 1, 1
        x = clamp((f - 0.33) / 0.33, -1, 1)          # -1 mattino, 1 sera
        return int(round(x * 3)), int(round(1 + abs(x) * 2))

    def tree_shadow(self, kind):
        lean, length = self.sun()

        def make():
            sil = self.tree_sprite(kind).copy()
            sil.fill((0, 0, 0, 105), special_flags=pygame.BLEND_RGBA_MULT)
            h = int(160 * (0.22 + 0.1 * length))
            flat = pygame.transform.smoothscale(sil, (150, h))
            out = self.layer(150 + 200, h)
            for y in range(0, h, 3):        # inclina a strisce
                off = 100 + int(lean * (h - y) * 0.45)
                out.blit(flat, (off, y), (0, y, 150, 3))
            return out, h
        return self.cached(("shadow", kind, lean, length), make)

    def glow(self, radius, color):
        def make():
            g = pygame.Surface((radius * 2, radius * 2))
            g.fill(BLACK)
            for k in range(14):
                f = (k + 1) / 14
                pygame.draw.circle(g, mix(BLACK, color, f ** 1.3), (radius, radius), int(radius * (1 - k / 15)))
            return g
        return self.cached(("glow", radius, color), make)

    def sky_color(self):
        f = self.phase()
        for (a, ca), (b, cb) in zip(SKY, SKY[1:]):
            if f <= b:
                return mix(ca, cb, (f - a) / (b - a))
        return SKY[0][1]

    def lighting(self, lights):
        """Moltiplica la scena per la luce del momento; lights = [(x, y, raggio, colore)]."""
        col = self.sky_color()
        if min(col) > 235:
            return
        lm = self.cached("lightmap", lambda: pygame.Surface((W // 4, H // 4)))
        lm.fill(col)
        if col[0] < 200:
            for x, y, r, c in lights:
                lm.blit(self.glow(r // 4, c), (int(x - r) // 4, int(y - r) // 4),
                        special_flags=pygame.BLEND_RGB_ADD)
        self.screen.blit(pygame.transform.smoothscale(lm, (W, H)), (0, 0),
                         special_flags=pygame.BLEND_RGB_MULT)

    def burst(self, p, color, n=10, speed=130):
        for _ in range(n):
            a, v = random.random() * math.tau, random.uniform(0.3, 1) * speed
            self.parts.append([p[0], p[1], math.cos(a) * v, math.sin(a) * v,
                               random.uniform(0.25, 0.6), color])
        del self.parts[:-160]

    def draw_parts(self, cx, cy):
        for x, y, _, _, life, color in self.parts:
            pygame.draw.circle(self.screen, color, (int(x - cx), int(y - cy)), max(1, int(life * 9)))

    def draw_ship(self, x, y):
        s, t = self.screen, self.time
        fx, fy = self.facing

        def p(fwd, side):
            return (x + fx * fwd - fy * side, y + fy * fwd + fx * side)

        self.ellipse_a((0, 20, 50, 80), (x - 40, y - 8, 80, 40))
        outline = [(48, 0), (30, 15), (8, 21), (-26, 18), (-36, 10), (-36, -10), (-26, -18), (8, -21), (30, -15)]
        pygame.draw.polygon(s, (70, 42, 22), [p(a, b) for a, b in outline])
        pygame.draw.polygon(s, (150, 98, 50), [p(a * 0.86, b * 0.76) for a, b in outline])
        for side in (-8, 0, 8):
            pygame.draw.line(s, (115, 74, 36), p(-28, side), p(28, side), 1)
        for fwd in (-8, 10):
            for side in (-19, 19):
                pygame.draw.circle(s, BLACK, [int(v) for v in p(fwd, side)], 3)
        # vele sollevate dal ponte
        mx, my = x, y - 8
        pygame.draw.line(s, (60, 38, 20), (x, y), (mx, my - 52), 5)
        puff = 9 + math.sin(t * 3) * 3
        for top, bottom, half in ((-48, -24, 25), (-21, 0, 30)):
            sail = [(mx - half, my + top), (mx + half, my + top),
                    (mx + half + puff * 0.4, my + (top + bottom) / 2), (mx + half - 3, my + bottom),
                    (mx, my + bottom + puff * 0.6), (mx - half + 3, my + bottom),
                    (mx - half + puff * 0.4, my + (top + bottom) / 2)]
            pygame.draw.polygon(s, (240, 232, 208), sail)
            pygame.draw.polygon(s, (160, 140, 110), sail, 2)
        pygame.draw.circle(s, (170, 40, 40), (int(mx), int(my - 8)), 7)
        wave = math.sin(t * 7) * 4
        pygame.draw.polygon(s, (25, 25, 30), [(mx, my - 62), (mx + 24, my - 58 + wave), (mx, my - 50)])
        pygame.draw.circle(s, WHITE, (int(mx + 8), int(my - 57 + wave * 0.3)), 2)

    def draw_sea(self):
        s = self.screen
        storm = self.weather == "TEMPESTA"
        top, bottom = {"TEMPESTA": ((24, 40, 64), (10, 24, 46)), "Pioggia": ((52, 98, 132), (28, 64, 100)),
                       "Nebbia": ((110, 145, 158), (80, 115, 132))}.get(self.weather, ((40, 150, 200), (16, 84, 140)))
        cx = clamp(self.ship[0] - W / 2, 0, SEA_W - W)
        cy = clamp(self.ship[1] - H / 2, 0, SEA_H - H)
        self.water(cx, cy, top, bottom, 3 + WEATHER[self.weather][1] / 6)
        for i, (name, p, r, need, _) in enumerate(ISLANDS):
            x, y = int(p[0] - cx), int(p[1] - cy)
            if -r * 2 < x < W + r * 2 and -r * 2 < y < H + r * 2:
                half = int(r * 2.8) // 2
                s.blit(self.island_sprite(i), (x - half, y - half))
                locked = i not in self.seals and len(self.seals) < need
                status = ("Sigillo preso" if i in self.seals else
                          f"Bloccata: {need} sigilli" if locked else "Da esplorare")
                pygame.draw.rect(s, (40, 28, 18), (x - 115, y + r - 34, 230, 46), border_radius=10)
                pygame.draw.rect(s, GOLD, (x - 115, y + r - 34, 230, 46), 2, border_radius=10)
                self.text(name, x, y + r - 22, 28, center=True)
                self.text(status, x, y + r - 1, 22, (255, 130, 110) if locked else GOLD, center=True)
        for m in self.monsters:
            self.draw_monster(m, m["p"][0] - cx, m["p"][1] - cy)
        x, y = self.ship[0] - cx, self.ship[1] - cy
        for px, py, age in self.wake:
            rad = int(5 + age * 16)
            pygame.draw.circle(s, mix((225, 245, 250), top, age / 1.2), (int(px - cx), int(py - cy)), rad, 2)
        self.draw_ship(x, y)
        self.draw_shots(cx, cy, x, y)
        self.draw_parts(cx, cy)
        self.lighting([(x, y - 20, 240, (190, 160, 110))])
        if self.weather in ("Pioggia", "TEMPESTA"):
            for _ in range(180 if storm else 80):
                rx, ry = random.randrange(W), random.randrange(H)
                pygame.draw.line(s, (175, 195, 225), (rx, ry), (rx - 6, ry + 20), 1)
        if self.weather == "Nebbia":
            def make():
                fog = self.layer(W * 2, H * 2)
                fog.fill((200, 207, 212, 215))
                for k in range(12):
                    pygame.draw.circle(fog, (200, 207, 212, 205 - k * 18), (W, H), 280 - k * 13)
                return fog
            s.blit(self.cached("fog", make), (x - W, y - H))
        if storm and random.random() < 0.02:
            bx = random.randrange(100, W - 100)
            bolt = [(bx, 0)]
            for k in range(1, 7):
                bolt.append((bx + random.randint(-40, 40), k * 55))
            s.fill((215, 220, 255))
            pygame.draw.lines(s, (255, 250, 180), False, bolt, 6)

    def draw_monster(self, m, x, y):
        s, t = self.screen, self.time
        x, y = int(x), int(y)
        dx = 1 if self.ship[0] > m["p"][0] else -1
        self.ellipse_a((0, 20, 40, 90), (x - 48, y - 4, 96, 36))
        if m["kind"] == "squalo":
            body = [(x + 36 * dx, y), (x + 14 * dx, y - 13), (x - 22 * dx, y - 8), (x - 42 * dx, y - 20),
                    (x - 34 * dx, y), (x - 42 * dx, y + 16), (x - 18 * dx, y + 9), (x + 16 * dx, y + 13)]
            pygame.draw.polygon(s, (100, 115, 132), body)
            pygame.draw.ellipse(s, (205, 215, 222), (x - 18, y + 1, 36, 10))
            pygame.draw.polygon(s, (75, 88, 105), [(x - 10 * dx, y - 9), (x - 6 * dx, y - 36), (x + 12 * dx, y - 10)])
            pygame.draw.circle(s, BLACK, (x + 20 * dx, y - 4), 3)
            for k in range(3):
                tx = x + (16 + k * 6) * dx
                pygame.draw.polygon(s, WHITE, [(tx, y + 4), (tx + 3 * dx, y + 10), (tx + 6 * dx, y + 4)])
        elif m["kind"] == "serpente":
            for k in range(7, -1, -1):
                px = x - k * 13 * dx + 30 * dx
                py = int(y + math.sin(t * 6 + k) * 12)
                pygame.draw.circle(s, (30, 105, 65), (px, py), 15 - k)
                pygame.draw.circle(s, (80, 180, 95), (px, py - 3), max(3, 11 - k))
                if 0 < k < 6:
                    pygame.draw.polygon(s, (240, 180, 50), [(px - 5, py - 12 + k), (px, py - 22 + k), (px + 5, py - 12 + k)])
            hx, hy = x + 30 * dx, int(y + math.sin(t * 6) * 12)
            pygame.draw.circle(s, (255, 230, 60), (hx + 5 * dx, hy - 5), 4)
            pygame.draw.circle(s, BLACK, (hx + 6 * dx, hy - 5), 2)
            pygame.draw.lines(s, RED, False, [(hx + 14 * dx, hy + 3), (hx + 26 * dx, hy + 5), (hx + 32 * dx, hy)], 2)
        else:
            for k in range(8):
                a = k * math.tau / 8
                px, py = x, y
                for j in range(1, 8):
                    a2 = a + math.sin(t * 3 + k + j * 0.6) * 0.09 * j
                    px, py = px + math.cos(a2) * 11, py + math.sin(a2) * 11
                    pygame.draw.circle(s, (125, 45, 115), (int(px), int(py)), 11 - j)
                    if j % 2:
                        pygame.draw.circle(s, (225, 150, 190), (int(px), int(py)), 2)
            pygame.draw.ellipse(s, (140, 55, 130), (x - 30, y - 46, 60, 66))
            pygame.draw.ellipse(s, (175, 85, 160), (x - 22, y - 42, 28, 30))
            for ex in (-12, 12):
                pygame.draw.circle(s, (255, 220, 60), (x + ex, y - 4), 9)
                pygame.draw.ellipse(s, BLACK, (x + ex - 2, y - 11, 5, 14))

    def draw_shots(self, cx, cy, x, y):
        s = self.screen
        for b in self.bullets:
            px, py = b["p"][0] - cx, b["p"][1] - cy
            pygame.draw.line(s, (255, 190, 60), (px, py), (px - b["v"][0] * 0.04, py - b["v"][1] * 0.04), 4)
            pygame.draw.circle(s, (255, 245, 180), (int(px), int(py)), 5)
        for sp in self.spears:
            px, py = sp["p"][0] - cx, sp["p"][1] - cy
            tail = (px - sp["v"][0] * 0.11, py - sp["v"][1] * 0.11)
            pygame.draw.line(s, (90, 55, 25), (px, py), tail, 4)
            pygame.draw.circle(s, (215, 220, 225), (int(px), int(py)), 5)
        if self.blade_t > 0.3:
            a = math.atan2(self.facing[1], self.facing[0])
            sweep = (0.5 - self.blade_t) / 0.2 * 2.4 - 1.2
            arc = [(x + math.cos(a + sweep - k * 0.18) * 62, y + math.sin(a + sweep - k * 0.18) * 62) for k in range(8)]
            pygame.draw.lines(s, WHITE, False, arc, 7)

    def person(self, x, y, native, moving, spear=False, face=1):
        s = self.screen
        step = math.sin(self.time * 13 + x * 0.01) * 5 if moving else 0
        skin = (165, 105, 65) if native else (238, 192, 150)
        self.ellipse_a((0, 0, 0, 80), (x - 17, y + 10, 34, 13))
        for side, off in ((-6, step), (6, -step)):
            pygame.draw.line(s, skin if native else (60, 45, 35), (x + side, y + 4), (x + side, y + 17 + off * 0.6), 6)
        body = (185, 130, 70) if native else (45, 70, 150)
        pygame.draw.rect(s, body, (x - 11, y - 12, 22, 21), border_radius=7)
        pygame.draw.rect(s, (90, 140, 60) if native else (190, 45, 45), (x - 11, y + 2, 22, 6))
        for side in (-1, 1):
            pygame.draw.line(s, skin, (x + side * 11, y - 7), (x + side * 17, y + 2 - side * step * 0.5), 5)
        pygame.draw.circle(s, skin, (x, y - 21), 11)
        for side in (-4, 4):
            pygame.draw.circle(s, BLACK, (x + side + face * 2, y - 22), 2)
        if native:
            for k, col in ((-2, RED), (-1, GOLD), (0, (60, 180, 200)), (1, GOLD), (2, RED)):
                pygame.draw.polygon(s, col, [(x + k * 5 - 4, y - 29), (x + k * 8, y - 48 + abs(k) * 4), (x + k * 5 + 4, y - 29)])
            pygame.draw.line(s, WHITE, (x - 9, y - 17), (x - 3, y - 16), 2)
            pygame.draw.line(s, WHITE, (x + 3, y - 16), (x + 9, y - 17), 2)
            if spear:
                pygame.draw.line(s, (90, 55, 25), (x + 19, y - 30), (x + 19, y + 17), 4)
                pygame.draw.polygon(s, (215, 220, 225), [(x + 14, y - 29), (x + 19, y - 44), (x + 24, y - 29)])
        else:
            pygame.draw.ellipse(s, (70, 45, 28), (x - 19, y - 34, 38, 12))
            pygame.draw.rect(s, (70, 45, 28), (x - 10, y - 43, 20, 14), border_radius=5)
            pygame.draw.rect(s, GOLD, (x - 10, y - 34, 20, 3))

    def draw_island(self):
        s, t = self.screen, self.time
        sh = max(0, self.shake) * 18
        cx = int(clamp(self.cam[0] + random.uniform(-sh, sh), 0, ISLE_W - W))
        cy = int(clamp(self.cam[1] + random.uniform(-sh, sh), 0, ISLE_H - H))

        def sc(p):
            return int(p[0] - cx), int(p[1] - cy)

        def seen(x, y, m=90):
            return -m < x < W + m and -m < y < H + m + 90

        s.blit(self.cache["ground"], (0, 0), (cx, cy, W, H))
        # riflessi sull'acqua
        for gx in range(cx // 90, (cx + W) // 90 + 1):
            for gy in range(cy // 90, (cy + H) // 90 + 1):
                k = (gx * 37 + gy * 91) % 97
                p = (gx * 90 + k % 60, gy * 90 + (k * 3) % 60)
                if self.height(p) < -0.03 and math.sin(t * 2.2 + k) > 0.3:
                    x, y = sc(p)
                    w = 8 + 12 * math.sin(t * 2.2 + k)
                    pygame.draw.line(s, (215, 245, 250), (x - w, y), (x + w, y), 2)
        for p, age in self.steps:
            x, y = sc(p)
            if self.height(p) > 0.02:
                self.ellipse_a((60, 40, 20, 75), (x - 5, y + 14, 10, 6))

        dx, dy = sc(self.dock)
        self.ellipse_a((0, 20, 30, 80), (dx - 34, dy - 10, 90, 130))
        for k in range(11):
            pygame.draw.rect(s, (150, 100, 56) if k % 2 else (128, 84, 46), (dx - 32, dy - 30 + k * 13, 64, 12))
        for side in (-36, 30):
            for k in (-28, 40, 108):
                pygame.draw.circle(s, (66, 42, 24), (dx + side + 3, dy + k), 7)
                pygame.draw.circle(s, (150, 108, 68), (dx + side + 2, dy + k - 2), 4)
        self.text("NAVE", dx, dy + 126, 26, center=True)

        lean, length = self.sun()
        for key, p in self.digs:
            if key not in self.taken:
                x, y = sc(p)
                self.ellipse_a((90, 62, 35, 170), (x - 26, y - 14, 52, 30))
                pygame.draw.line(s, (185, 35, 30), (x - 13, y - 9), (x + 13, y + 9), 6)
                pygame.draw.line(s, (185, 35, 30), (x - 13, y + 9), (x + 13, y - 9), 6)
        for c in self.crabs:
            x, y = sc(c["p"])
            if seen(x, y):
                leg = math.sin(t * 14 + x) * 2
                for side in (-1, 1):
                    for k in (-4, 0, 4):
                        pygame.draw.line(s, (150, 50, 30), (x, y + k // 2), (x + side * 11, y + k + leg), 1)
                    pygame.draw.circle(s, (215, 80, 45), (x + side * 9, y - 7), 3)
                pygame.draw.ellipse(s, (225, 90, 50), (x - 7, y - 4, 14, 10))

        # ombre di alberi e rocce
        for n, p in enumerate(self.trees):
            x, y = sc(p)
            if seen(x, y, 180):
                img, h = self.tree_shadow(0 if self.height(p) < 0.34 else 1)
                s.blit(img, (x - 75 - 100, y - int(h * 0.9)))
        for p, k in self.rocks:
            x, y = sc(p)
            if seen(x, y):
                self.ellipse_a((0, 0, 0, 85), (x - 18 * k + lean * 6, y - 4 * k, 38 * k + length * 4, 17 * k))

        sx, sy = sc(self.shrine)
        self.draw_temple(sx, sy, lean)

        def bob(p):
            return math.sin(t * 4 + p[0]) * 3

        for key, p in self.ammo_items:
            x, y = sc(p)
            if key not in self.taken and seen(x, y):
                self.ellipse_a((255, 240, 120, 90), (x - 24, y - 6, 48, 22))
                y += int(bob(p))
                for k in (-9, 0, 9):
                    pygame.draw.rect(s, (215, 165, 50), (x + k - 4, y - 6, 8, 15))
                    pygame.draw.circle(s, (190, 195, 205), (x + k, y - 6), 4)
                    pygame.draw.line(s, (255, 235, 150), (x + k - 2, y - 3), (x + k - 2, y + 6), 2)
        for f in self.fruits:
            x, y = sc(f)
            y += int(bob(f))
            pygame.draw.circle(s, (240, 110, 40), (x, y), 11)
            pygame.draw.circle(s, (255, 185, 100), (x - 4, y - 4), 4)
            pygame.draw.ellipse(s, (60, 165, 60), (x, y - 17, 13, 7))

        # oggetti ordinati per profondita
        things = [(p[1], 0, p) for p in self.trees] + [(p[1], 1, (p, k)) for p, k in self.rocks]
        things += [(p[1], 2, (key, p)) for key, p in self.chests if key not in self.taken]
        things += [(b["p"][1], 3, b) for b in self.barrels] + [(n["p"][1], 4, n) for n in self.natives]
        things += [(self.camp[1], 5, None), (self.pos[1], 6, None)]
        x, y = sc(self.pos)
        for _, kind, obj in sorted(things, key=lambda a: a[0]):
            if kind == 0:
                tx, ty = sc(obj)
                if seen(tx, ty):
                    v = 0 if self.height(obj) < 0.34 else 1
                    sway = int(math.sin(t * 1.6 + obj[0]) * 2)
                    s.blit(self.tree_sprite(v), (tx - (66 if v == 0 else 75) + sway, ty - 148))
            elif kind == 1:
                p, k = obj
                rx, ry = sc(p)
                if seen(rx, ry):
                    base = [(-20, 6), (-14, -10), (-2, -20), (12, -14), (20, 2), (8, 10), (-10, 11)]
                    pygame.draw.polygon(s, (105, 100, 96), [(rx + a * k, ry + b * k) for a, b in base])
                    pygame.draw.polygon(s, (158, 152, 142), [(rx + a * k, ry + b * k) for a, b in ((-18, 4), (-13, -9), (-2, -18), (2, -4), (-8, 6))])
                    pygame.draw.polygon(s, (74, 70, 70), [(rx + a * k, ry + b * k) for a, b in ((2, -4), (20, 2), (8, 10), (-8, 6))])
            elif kind == 2:
                px, py = sc(obj[1])
                if seen(px, py):
                    self.draw_chest(px, py)
            elif kind == 3:
                bx, by = sc(obj["p"])
                if seen(bx, by):
                    self.ellipse_a((0, 0, 0, 85), (bx - 14 + lean * 8, by + 4, 34, 14))
                    pygame.draw.rect(s, (140, 92, 48), (bx - 13, by - 20, 26, 34), border_radius=8)
                    pygame.draw.rect(s, (176, 122, 66), (bx - 10, by - 18, 8, 30), border_radius=4)
                    for k in (-13, 6):
                        pygame.draw.rect(s, (70, 72, 80), (bx - 14, by + k - 2, 28, 4))
            elif kind == 4:
                nx, ny = sc(obj["p"])
                if seen(nx, ny):
                    self.person(nx, ny, True, True, obj["spear"], 1 if obj["dir"][0] >= 0 else -1)
                    if obj["hp"] < 2:
                        pygame.draw.rect(s, RED, (nx - 14, ny - 56, 14, 5))
            elif kind == 5:
                fx, fy = sc(self.camp)
                for a in range(7):
                    pygame.draw.circle(s, (125, 120, 114), (int(fx + math.cos(a * 0.9) * 22), int(fy + math.sin(a * 0.9) * 11)), 6)
                for side in (-1, 1):
                    pygame.draw.line(s, (100, 66, 36), (fx - 16, fy + 6 * side), (fx + 16, fy - 6 * side), 7)
                for k, col in ((14, (230, 80, 25)), (9, (255, 150, 35)), (5, (255, 235, 120))):
                    h = k * 2.2 + math.sin(t * 13 + k) * 5
                    pygame.draw.polygon(s, col, [(fx - k, fy), (fx + math.sin(t * 9) * 4, fy - h), (fx + k, fy)])
            else:
                self.draw_hero(x, y, lean)
        for g in self.gulls:
            gx, gy = sc(g)
            if seen(gx, gy, 200):
                flap = math.sin(t * 8 + g[2]) * 9
                self.ellipse_a((0, 0, 0, 55), (gx + 40 + lean * 40, gy + 90, 26, 9))
                pygame.draw.lines(s, WHITE, False, [(gx - 17, gy - flap), (gx - 6, gy - 3), (gx, gy), (gx + 6, gy - 3), (gx + 17, gy - flap)], 3)

        flick = int(math.sin(t * 9) * 6)
        fx, fy = sc(self.camp)
        lights = [(x, y - 10, 220, (170, 150, 110)), (fx, fy - 10, 260 + flick * 4, (230, 140, 60)),
                  (sx - 110, sy - 10, 180, (220, 130, 50)), (sx + 110, sy - 10, 180, (220, 130, 50)),
                  (sx, sy - 10, 130, (40, 160, 170))]
        lights += [(b["p"][0] - cx, b["p"][1] - cy, 80, (200, 160, 80)) for b in self.bullets]
        self.lighting([(a, b, (r // 4) * 4, c) for a, b, r, c in lights
                       if -r < a < W + r and -r < b < H + r])
        arrow_y = y - 66 + int(math.sin(t * 5) * 3)
        arrow = [(x - 9, arrow_y - 8), (x + 9, arrow_y - 8), (x, arrow_y + 4)]
        pygame.draw.polygon(s, GOLD, arrow)
        pygame.draw.polygon(s, BLACK, arrow, 2)
        self.draw_shots(cx, cy, x, y)
        self.draw_parts(cx, cy)
        for px, py, text, color, _ in self.floats:
            self.text(text, px - cx + 2, py - cy + 2, 32, BLACK, center=True)
            self.text(text, px - cx, py - cy, 32, color, center=True)
        self.compass(sc(self.shrine), x, y)

    def compass(self, target, x, y):
        """Freccia verso il tempio quando e fuori dallo schermo."""
        if self.isle in self.seals or (0 < target[0] < W and 0 < target[1] < H):
            return
        dx, dy = norm(target[0] - x, target[1] - y)
        px, py = clamp(x + dx * 190, 40, W - 40), clamp(y + dy * 190, 90, H - 40)
        pygame.draw.polygon(self.screen, (80, 230, 240), [(px + dx * 20, py + dy * 20),
                            (px - dx * 8 - dy * 12, py - dy * 8 + dx * 12),
                            (px - dx * 8 + dy * 12, py - dy * 8 - dx * 12)])

    def draw_hero(self, x, y, lean):
        s = self.screen
        self.ellipse_a((0, 0, 0, 70), (x - 12 + lean * 14, y + 9, 40, 14))
        if self.dash_t > 0:
            for k in (1, 2):
                self.ellipse_a((255, 255, 255, 80 - k * 25),
                               (x - self.facing[0] * k * 24 - 12, y - self.facing[1] * k * 24 - 26, 24, 46))
        moving = self.joy != (0.0, 0.0)
        self.person(x, y, False, moving, face=1 if self.facing[0] >= 0 else -1)
        ax, ay = self.facing
        hand = (x + ax * 14, y - 4 + ay * 14)
        pygame.draw.line(s, (50, 50, 58), hand, (x + ax * 30, y - 4 + ay * 30), 6)
        pygame.draw.circle(s, (120, 75, 40), (int(hand[0]), int(hand[1])), 4)

    def draw_chest(self, x, y):
        s = self.screen
        self.ellipse_a((0, 0, 0, 90), (x - 24, y + 6, 58, 17))
        pygame.draw.rect(s, (135, 80, 38), (x - 21, y - 6, 42, 23), border_radius=3)
        pygame.draw.rect(s, (168, 104, 50), (x - 21, y - 20, 42, 17), border_radius=9)
        pygame.draw.rect(s, GOLD, (x - 21, y - 6, 42, 4))
        for k in (-15, 11):
            pygame.draw.rect(s, GOLD, (x + k, y - 20, 4, 37))
        pygame.draw.circle(s, (255, 235, 140), (x, y - 1), 5)
        if math.sin(self.time * 5 + x * 0.01) > 0.7:
            pygame.draw.line(s, WHITE, (x + 14, y - 30), (x + 14, y - 16), 2)
            pygame.draw.line(s, WHITE, (x + 7, y - 23), (x + 21, y - 23), 2)

    def draw_temple(self, x, y, lean):
        s, t = self.screen, self.time
        self.ellipse_a((0, 0, 0, 90), (x - 105 + lean * 30, y + 8, 230, 66))
        for k, w in enumerate((190, 164, 140)):
            top = y + 40 - k * 12
            pygame.draw.rect(s, (112 + k * 18, 112 + k * 18, 118 + k * 18), (x - w // 2, top, w, 14))
            pygame.draw.line(s, (200, 200, 205), (x - w // 2, top), (x + w // 2, top), 2)
        pygame.draw.rect(s, (38, 36, 48), (x - 58, y - 56, 116, 82))
        for col in (-66, -38, 26, 54):
            pygame.draw.rect(s, (188, 186, 180), (x + col, y - 56, 13, 80))
            pygame.draw.rect(s, (128, 126, 124), (x + col + 8, y - 56, 5, 80))
        pygame.draw.polygon(s, (178, 176, 172), [(x - 86, y - 54), (x, y - 122), (x, y - 54)])
        pygame.draw.polygon(s, (132, 130, 134), [(x, y - 122), (x + 86, y - 54), (x, y - 54)])
        pygame.draw.rect(s, (150, 148, 146), (x - 88, y - 60, 176, 10))
        for k in range(7):   # muschio
            pygame.draw.circle(s, (70, 122, 52), (x - 72 + k * 24, y - 58 + (k * 7) % 5), 4 + k % 3)
        gem = GOLD if self.isle in self.seals else (80, 230, 240)
        r = int(24 + math.sin(t * 4) * 5)
        self.ellipse_a(gem + (80,), (x - r, y - 16 - r, r * 2, r * 2))
        pygame.draw.polygon(s, gem, [(x, y - 34), (x + 13, y - 17), (x, y + 2), (x - 13, y - 17)])
        for side in (-110, 110):
            pygame.draw.rect(s, (90, 60, 35), (x + side - 5, y - 10, 10, 54))
            f = math.sin(t * 11 + side) * 3
            pygame.draw.polygon(s, (255, 130, 30), [(x + side - 10, y - 10), (x + side + f, y - 40), (x + side + 10, y - 10)])
            pygame.draw.circle(s, (255, 225, 90), (x + side, y - 15), 6)

    def round_button(self, c, r, label, color):
        def make():
            b = self.layer(r * 2 + 8, r * 2 + 8)
            m = r + 2
            pygame.draw.circle(b, (0, 0, 0, 90), (m + 3, m + 5), r)
            pygame.draw.circle(b, mix(color, BLACK, 0.35) + (225,), (m, m), r)
            pygame.draw.circle(b, color + (235,), (m, m - 3), r - 6)
            pygame.draw.ellipse(b, (255, 255, 255, 60), (m - r * 0.6, m - r * 0.78, r * 1.2, r * 0.6))
            pygame.draw.circle(b, (255, 225, 150), (m, m), r, 3)
            return b
        self.screen.blit(self.cached(("btn", r, color), make), (c[0] - r - 2, c[1] - r - 2))
        self.text(label, c[0] + 1, c[1] + 2, 28, BLACK, center=True)
        self.text(label, c[0], c[1], 28, center=True)

    def draw_hud(self):
        s = self.screen

        def panel():
            p = self.layer(680, 60)
            pygame.draw.rect(p, (35, 24, 16, 205), (0, 0, 680, 60), border_radius=16)
            pygame.draw.rect(p, (215, 170, 80), (0, 0, 680, 60), 3, border_radius=16)
            return p
        s.blit(self.cached("panel", panel), (8, 8))
        # cuore e nave
        for cx in (25, 35):
            pygame.draw.circle(s, RED, (cx, 22), 6)
        pygame.draw.polygon(s, RED, [(19, 24), (41, 24), (30, 35)])
        pygame.draw.polygon(s, (185, 130, 70), [(18, 47), (42, 47), (36, 58), (24, 58)])
        pygame.draw.polygon(s, WHITE, [(30, 37), (30, 46), (40, 46)])
        for y, v, col in ((19, self.hp, (225, 65, 65)), (44, self.hull, (210, 145, 60))):
            pygame.draw.rect(s, (20, 14, 10), (52, y, 180, 15), border_radius=7)
            if v > 0:
                pygame.draw.rect(s, col, (52, y, max(12, int(180 * v / 100)), 15), border_radius=7)
                pygame.draw.line(s, mix(col, WHITE, 0.45), (58, y + 3), (44 + max(12, int(180 * v / 100)), y + 3), 3)
        for k in (0, 10, 20):   # proiettili
            pygame.draw.rect(s, (215, 165, 50), (255 + k, 30, 7, 18))
            pygame.draw.circle(s, (200, 205, 215), (258 + k, 30), 4)
        self.text(self.ammo, 292, 28, 38, GOLD)
        pygame.draw.circle(s, (190, 140, 30), (377, 38), 15)
        pygame.draw.circle(s, GOLD, (375, 36), 13)
        self.text("$", 375, 37, 24, (130, 90, 10), center=True)
        self.text(self.gold, 398, 26, 38, GOLD)
        for k in range(len(ISLANDS)):
            c = (490 + k * 23, 26 + (k % 2) * 24)
            pygame.draw.circle(s, (80, 230, 240) if k < len(self.seals) else (75, 62, 50), c, 9)
        if self.state == "sea":
            pygame.draw.rect(s, (35, 24, 16), (700, 12, 120, 46), border_radius=12)
            self.text(self.weather, 760, 35, 26, center=True)
        self.button(self.B_MAP, "MAPPA", 30)

        def pad():
            p = self.layer(180, 180)
            pygame.draw.circle(p, (20, 20, 30, 80), (90, 90), 82)
            pygame.draw.circle(p, (255, 225, 150, 190), (90, 90), 82, 4)
            for a in range(4):
                c, sn = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2)
                pygame.draw.polygon(p, (255, 255, 255, 140), [
                    (90 + c * 74, 90 + sn * 74), (90 + c * 60 - sn * 10, 90 + sn * 60 + c * 10),
                    (90 + c * 60 + sn * 10, 90 + sn * 60 - c * 10)])
            return p
        s.blit(self.cached("pad", pad), (self.JOY[0] - 90, self.JOY[1] - 90))
        knob = (int(self.JOY[0] + self.joy[0] * 55), int(self.JOY[1] + self.joy[1] * 55))
        self.round_button(knob, 34, "", (150, 115, 70))
        self.round_button(self.B_FIRE, 58, "FUOCO", (200, 55, 45))
        self.round_button(self.B_BLADE, 45, "LAMA", (95, 110, 135))
        if self.state == "island":
            self.round_button(self.B_DASH, 40, "SCHIVA", (170, 125, 45))
        label = self.context()
        if label:
            self.round_button(self.B_ACT, 55, label, (50, 150, 70))

    def draw_menu(self):
        s = self.screen
        t = self.time
        s.blit(self.gradient((255, 140, 90), (80, 40, 110)), (0, 0))
        pygame.draw.circle(s, (255, 215, 120), (480, 290), 85)
        pygame.draw.rect(s, (22, 70, 112), (0, 290, W, 250))
        for k in range(26):
            y = 298 + k * 10
            w = max(10, 220 - k * 8 + math.sin(t * 2 + k) * 30)
            pygame.draw.line(s, (240, 170, 100) if k < 12 else (60, 120, 160), (480 - w / 2, y), (480 + w / 2, y), 3)
        for x, k in ((110, 1.9), (170, 1.3), (830, 2.1), (890, 1.4)):
            pygame.draw.ellipse(s, (35, 40, 50), (x - 90, 400, 180, 60))
            self.palm(s, x, 420, k, math.sin(t + x) * 4)
        self.facing = (1.0, 0.0)
        self.draw_ship(250 + math.sin(t * 0.5) * 30, 345 + math.sin(t * 2) * 4)
        self.text("ISOLE DEI SIGILLI", 484, 94, 92, (60, 25, 20), center=True)
        self.text("ISOLE DEI SIGILLI", 480, 90, 92, (255, 220, 110), center=True)
        self.wrapped("Esplora, risolvi gli enigmi e trova il tesoro del Re Perduto.", W // 2, 160, 700, 32)
        self.button(pygame.Rect(330, 260, 300, 70), "NUOVA PARTITA")
        self.button(pygame.Rect(330, 350, 300, 70), "CONTINUA")

    def draw(self):
        s = self.screen
        if self.state in ("sea", "island"):
            self.draw_sea() if self.state == "sea" else self.draw_island()
            self.draw_hud()
        elif self.state == "puzzle":
            self.puzzle.draw(s)
        elif self.state == "menu":
            self.draw_menu()
        elif self.state == "map":
            s.fill((150, 105, 60))
            pygame.draw.rect(s, (225, 200, 145), (14, 10, 932, 520), border_radius=24)
            for k in range(1, 8):
                pygame.draw.line(s, (205, 178, 122), (k * 120, 14), (k * 120, 525), 1)
            for k in range(1, 5):
                pygame.draw.line(s, (205, 178, 122), (18, k * 108), (942, k * 108), 1)
            self.text("MAPPA - tocca per chiudere", W // 2, 34, 36, BLACK, center=True)
            for i, (name, p, r, need, _) in enumerate(ISLANDS):
                x, y = int(p[0] / SEA_W * 880) + 40, int(p[1] / SEA_H * 440) + 60
                col = (240, 180, 40) if i in self.seals else GREEN if len(self.seals) >= need else GREY
                pygame.draw.polygon(s, (190, 160, 100), self.blob(x, y, r // 11 + 4, i))
                pygame.draw.polygon(s, col, self.blob(x, y, r // 11, i))
                self.text(name, x, y + 40, 24, BLACK, center=True)
            x, y = int(self.ship[0] / SEA_W * 880) + 40, int(self.ship[1] / SEA_H * 440) + 60
            pygame.draw.line(s, RED, (x - 11, y - 11), (x + 11, y + 11), 6)
            pygame.draw.line(s, RED, (x - 11, y + 11), (x + 11, y - 11), 6)
            self.text("Verde: aperta  Grigia: bloccata  Oro: completata  X: tu", W // 2, 510, 26, BLACK, center=True)
        elif self.state == "dead":
            s.blit(self.gradient((90, 20, 28), (20, 5, 10)), (0, 0))
            self.text(self.death_msg, W // 2, 200, 60, center=True)
            self.text("Perdi meta dell'oro. Tocca per ripartire.", W // 2, 290, 34, center=True)
        elif self.state == "win":
            s.blit(self.gradient((120, 85, 20), (40, 25, 5)), (0, 0))
            rng = random.Random(3)
            for _ in range(140):
                x, y = rng.randrange(W), int(rng.randrange(H) + self.time * 60) % H
                pygame.draw.circle(s, GOLD, (x, y), rng.randint(2, 7))
            self.text("HAI TROVATO IL TESORO DEL RE!", W // 2, 200, 58, WHITE, center=True)
            self.text(f"Oro finale: {self.gold + 1000}", W // 2, 280, 40, center=True)
            self.text("Tocca per tornare al menu", W // 2, 370, 32, center=True)
        if self.toast_t > 0 and self.state in ("sea", "island", "menu"):
            pygame.draw.rect(s, (35, 24, 16), (180, 75, 600, 40), border_radius=12)
            pygame.draw.rect(s, (215, 170, 80), (180, 75, 600, 40), 2, border_radius=12)
            self.text(self.toast, W // 2, 95, 28, center=True)

    # ---------- input
    def viewport(self):
        ww, wh = self.window.get_size()
        k = min(ww / W, wh / H)
        return k, (ww - W * k) / 2, (wh - H * k) / 2

    def to_logical(self, x, y):
        k, ox, oy = self.viewport()
        return (x - ox) / k, (y - oy) / k

    def set_joy(self, p):
        dx, dy = (p[0] - self.JOY[0]) / 55, (p[1] - self.JOY[1]) / 55
        d = math.hypot(dx, dy)
        if d < 0.2:
            self.joy = (0.0, 0.0)
        else:
            self.joy = (dx / max(d, 1), dy / max(d, 1))

    def press(self, fid, p):
        st = self.state
        if st == "menu":
            if pygame.Rect(330, 260, 300, 70).collidepoint(p):
                self.new_game()
                self.state = "sea"
                self.safe = 6
                self.say("Naviga fino a un'isola e premi SBARCA", 5)
            elif pygame.Rect(330, 350, 300, 70).collidepoint(p):
                if self.load():
                    self.state, self.safe = "sea", 5
                else:
                    self.say("Nessun salvataggio trovato")
        elif st in ("sea", "island"):
            if dist(p, self.JOY) < 130:
                self.fingers[fid] = "joy"
                self.set_joy(p)
            elif dist(p, self.B_FIRE) < 62:
                self.fire()
            elif dist(p, self.B_BLADE) < 50:
                self.blade()
            elif st == "island" and dist(p, self.B_DASH) < 44:
                self.dash()
            elif dist(p, self.B_ACT) < 60:
                self.action()
            elif self.B_MAP.collidepoint(p):
                self.back = st
                self.state = "map"
        elif st == "puzzle":
            if pygame.Rect(20, 20, 130, 50).collidepoint(p):
                self.state, self.puzzle, self.safe = "island", None, 2
            else:
                self.puzzle.tap(p)
                if self.puzzle and self.puzzle.solved:
                    self.solve_puzzle()
                    self.safe = 2
        elif st == "map":
            self.state = self.back
        elif st == "dead":
            self.state, self.safe = "sea", 5
        elif st == "win":
            self.state = "menu"
        if self.state not in ("sea", "island"):
            self.fingers.clear()
            self.joy = (0.0, 0.0)

    def move(self, fid, p):
        if self.fingers.get(fid) == "joy":
            self.set_joy(p)

    def release(self, fid):
        if self.fingers.pop(fid, None) == "joy":
            self.joy = (0.0, 0.0)

    def handle(self, e):
        if e.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
            ww, wh = self.window.get_size()
            p = self.to_logical(e.x * ww, e.y * wh)
            if e.type == pygame.FINGERDOWN:
                self.press(e.finger_id, p)
            elif e.type == pygame.FINGERMOTION:
                self.move(e.finger_id, p)
            else:
                self.release(e.finger_id)
        elif e.type == pygame.MOUSEBUTTONDOWN and not getattr(e, "touch", False):
            self.press("mouse", self.to_logical(*e.pos))
        elif e.type == pygame.MOUSEMOTION and not getattr(e, "touch", False):
            self.move("mouse", self.to_logical(*e.pos))
        elif e.type == pygame.MOUSEBUTTONUP and not getattr(e, "touch", False):
            self.release("mouse")
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_SPACE:
                self.fire()
            elif e.key == pygame.K_x:
                self.blade()
            elif e.key == pygame.K_z:
                self.dash()
            elif e.key == pygame.K_e:
                self.action()
            elif e.key == pygame.K_m and self.state in ("sea", "island"):
                self.back, self.state = self.state, "map"
            elif e.key in (pygame.K_ESCAPE, getattr(pygame, "K_AC_BACK", pygame.K_ESCAPE)):
                if self.state == "map":
                    self.state = self.back
                elif self.state == "puzzle":
                    self.state, self.puzzle = "island", None
                elif self.state in ("sea", "island"):
                    if self.state == "island":
                        self.leave_island()
                    self.save()
                    self.state = "menu"
                else:
                    self.quit()

    def quit(self):
        pygame.quit()
        sys.exit()

    def run(self):
        while True:
            dt = min(self.clock.tick(60) / 1000, 0.05)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.quit()
                self.handle(e)
            self.update(dt)
            self.draw()
            k, ox, oy = self.viewport()
            self.window.fill(BLACK)
            self.window.blit(pygame.transform.scale(self.screen, (int(W * k), int(H * k))), (ox, oy))
            pygame.display.flip()


if __name__ == "__main__":
    Game().run()

"""Prova con il pygame vero (senza schermo): menu, mare, isole, mappa, comandi PC."""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402
import main as m  # noqa: E402

os.makedirs("anteprime", exist_ok=True)
g = m.Game()


def frame(name=None, steps=10):
    for _ in range(steps):
        g.update(1 / 60)
        g.draw()
        g.present()
    if name:
        pygame.image.save(g.window, f"anteprime/{name}.png")


def key(k):
    g.handle(pygame.event.Event(pygame.KEYDOWN, key=k))


for res in g.resolutions:          # il pulsante gira tra tutte le risoluzioni
    g.press(1, g.B_RES.center)
    frame(steps=1)
while g.view != g.resolutions[-1]:
    g.press(1, g.B_RES.center)
frame("1_menu")
g.press(1, (480, 295))
assert g.state == "sea"
frame("2_mare")
g.click(1, (700, 270))
assert g.ammo == 5
g.click(3, (700, 270))
g.click(1, g.B_MAP.center)
assert g.state == "map"
frame("3_mappa")
key(pygame.K_ESCAPE)
assert g.state == "sea"
x, y = m.ISLANDS[0][1]
g.ship = [x - m.ISLANDS[0][2] - 30, y]
frame(steps=2)
assert g.context() == "SBARCA", g.context()
g.click(1, g.B_CONTEXT.center)
assert g.state == "island"
assert g.cache["solid"], "nessun riquadro di terra piena"
print("::notice::riquadri di terra piena:", len(g.cache["solid"]))
frame("4_isola", 60)
g.click(1, (700, 270))
key(pygame.K_LSHIFT)
key(pygame.K_F11)
frame(steps=3)
key(pygame.K_F11)
key(pygame.K_ESCAPE)
assert g.state == "menu"
try:
    g.press(1, g.B_EXIT.center)
except SystemExit:
    print("OK: gioco avviato, comandi PC e pulsante ESCI funzionano")
else:
    raise AssertionError("ESCI non chiude il gioco")

"""Looks at the bed with the camera after each ejection, and lets the series go on only when it is empty."""

from __future__ import annotations

TITLE = "Empty bed check"
TIP = "After each ejection, compares the picture of the camera with an empty bed. Empty: the series goes on by itself. Otherwise the printer stays paused and you are told. On the Printer page, under the camera."
ASKED = "Own idea: a part left on the bed is what ends an unattended series"
ORDER = 1
GROUP = "series"
PLUGIN = True

FRENCH = """
Empty bed check => Contrôle du plateau vide
After each ejection, compares the picture of the camera with an empty bed. Empty: the series goes on by itself. Otherwise the printer stays paused and you are told. On the Printer page, under the camera. => Après chaque éjection, compare l'image de la caméra à un plateau vide. Vide : la série continue toute seule. Sinon l'imprimante reste en pause et vous êtes prévenu. Sur la page Imprimante, sous la caméra.
Empty bed check… => Contrôle du plateau vide…
Connect a printer with a camera first => Connectez d'abord une imprimante avec une caméra
1. Draw the zone to watch on the picture: the bed only, nothing that moves behind it. => 1. Dessinez sur l'image la zone à surveiller : seulement le plateau, rien qui bouge derrière.
2. Bed empty, head parked as in a pause of the series: teach the empty bed. Again with another light. => 2. Plateau vide, tête garée comme dans une pause de la série : apprenez le plateau vide. Recommencez avec une autre lumière.
3. Put your smallest part on the bed, of the color that shows the least: it must be seen. => 3. Posez votre plus petite pièce sur le plateau, dans la couleur qui se voit le moins : elle doit être vue.
The bed is empty: learn it => Le plateau est vide : l'apprendre
A part is on the bed: try => Une pièce est sur le plateau : essayer
{0} picture(s) of the empty bed => {0} image(s) du plateau vide
Forget them => Les oublier
Learned. => Appris.
The part is seen: {0} % of the zone. => La pièce est vue : {0} % de la zone.
The part is not seen: add light, bring the camera closer or draw a smaller zone. => La pièce n'est pas vue : ajoutez de la lumière, approchez la caméra ou dessinez une zone plus petite.
Go on by itself when the bed is empty => Continuer tout seul quand le plateau est vide
Only once a part has been seen in step 3. The series must pause after every part: it is set with this switch. => Seulement quand une pièce a été vue à l'étape 3. La série doit faire une pause après chaque pièce : cet interrupteur le règle.
Only for Klipper printers: the others do not tell where they are in the file. => Seulement pour les imprimantes Klipper : les autres ne disent pas où elles en sont dans le fichier.
{0}: bed empty after part {1}, the series goes on => {0} : plateau vide après la pièce {1}, la série continue
{0}: bed empty after part {1}, the scale decides => {0} : plateau vide après la pièce {1}, la balance décide
{0}: something is on the bed after part {1}, the printer stays paused => {0} : il y a quelque chose sur le plateau après la pièce {1}, l'imprimante reste en pause
{0}: bed not checked after part {1}, the printer stays paused. {2} => {0} : plateau non contrôlé après la pièce {1}, l'imprimante reste en pause. {2}
Empty bed => Plateau vide
Picture of the bed => Image du plateau
This printer has a camera and ejects its parts => Cette imprimante a une caméra et éjecte ses pièces
"""


def suits(seen: dict) -> str | None:
    return "This printer has a camera and ejects its parts" if seen["camera"] and seen["config"]["eject_enable"] else None


NAME = "bed_check"
SIZE = (240, 180)           # pictures are compared at this size
BLOCK = 6                   # pixels
LEAST = 4                   # touching blocks that make something: about 1.5 cm² on a bed that fills the picture
MOST = 6                    # pictures of the empty bed that are kept
WAIT_MS = 6000              # the head goes to its place, the camera adjusts to the light


# ------------------------------------------------------------------ comparing
def _smooth(a):
    import numpy as np
    p = np.pad(a.astype(float), 1, mode="edge")
    return sum(p[i:i + a.shape[0], j:j + a.shape[1]] for i in range(3) for j in range(3)) / 9


def _residual(ref, now):
    """What is left once the light is made the same (gain and offset, from what did not change), and its usual size."""
    import numpy as np
    x, y = ref.ravel(), now.ravel()
    keep = np.ones(len(x), bool)
    a, b = 1.0, float(np.median(y) - np.median(x))
    for _ in range(6):
        r = y - (a * x + b)
        spread = 1.4826 * float(np.median(abs(r[keep] - np.median(r[keep]))))
        keep = abs(r) < max(2.5 * spread, 3.0)
        if keep.sum() < 0.1 * len(x):
            break
        mx, my = x[keep].mean(), y[keep].mean()
        var = float(((x[keep] - mx) ** 2).mean())
        a = min(3.0, max(0.33, float(((x[keep] - mx) * (y[keep] - my)).mean()) / var)) if var > 4 else 1.0
        b = my - a * mx
    r = abs(now - (a * ref + b))
    return r, 1.4826 * float(np.median(r))


def compare(refs: list, now, zone=(0.0, 0.0, 1.0, 1.0)):
    """(share of the zone taken by the largest change, map of the changed blocks). ``refs``, ``now``: grey pictures of SIZE."""
    import numpy as np
    h, w = now.shape
    x0, y0, x1, y1 = (int(round(v * n)) for v, n in zip(zone, (w, h, w, h)))
    cut = _smooth(now)[y0:y1, x0:x1]
    best, noise = None, 255.0
    for ref in refs:
        r, s = _residual(_smooth(ref)[y0:y1, x0:x1], cut)
        best, noise = r if best is None else np.minimum(best, r), min(noise, s)
    ny, nx = cut.shape[0] // BLOCK, cut.shape[1] // BLOCK
    if best is None or not nx or not ny:
        raise ValueError("no picture to compare")
    hit = best[:ny * BLOCK, :nx * BLOCK] > max(12.0, 4 * noise)
    blocks = hit.reshape(ny, BLOCK, nx, BLOCK).mean((1, 3)) >= 0.5
    left, largest = blocks.copy(), 0
    for j, i in zip(*np.nonzero(blocks)):
        if not left[j, i]:
            continue
        left[j, i], todo, n = False, [(j, i)], 0
        while todo:
            a, b = todo.pop()
            n += 1
            for c in range(max(0, a - 1), min(ny, a + 2)):
                for d in range(max(0, b - 1), min(nx, b + 2)):
                    if left[c, d]:
                        left[c, d] = False
                        todo.append((c, d))
        largest = max(largest, n)
    return (float(largest / blocks.size) if largest >= LEAST else 0.0), blocks


def to_text(gray) -> str:
    import base64
    import zlib
    return base64.b64encode(zlib.compress(gray.tobytes(), 9)).decode()


def from_text(text: str):
    import base64
    import zlib

    import numpy as np
    return np.frombuffer(zlib.decompress(base64.b64decode(text)), np.uint8).reshape(SIZE[1], SIZE[0])


def between(job, position: int | None) -> int | None:
    """Number of the part that has just been ejected, when the place in the file is one of the pauses between two parts."""
    if job is None or position is None:
        return None
    for k, end in enumerate(job.ends[:-1]):
        if -400 <= position - end <= 60:
            return job.numbers[k]
    return None


def grey(image):
    """Picture of the camera -> grey levels at SIZE."""
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    small = image.convertToFormat(QImage.Format.Format_Grayscale8).scaled(*SIZE, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    raw = np.frombuffer(small.constBits(), np.uint8).reshape(small.height(), small.bytesPerLine())
    return raw[:, :small.width()].copy()


# ------------------------------------------------------------------ window
def window(win) -> None:
    import extras
    from PySide6.QtCore import QRectF, Qt, QTimer, Signal
    from PySide6.QtGui import QColor, QPainter, QPen
    from PySide6.QtWidgets import QHBoxLayout, QSystemTrayIcon, QWidget

    from ui import dialogs
    from ui.i18n import tr
    from ui.printer_page import upright
    from ui.widgets import Button, SwitchRow, label
    page, data, seen = win.printer_page, extras.load(NAME), {}

    def of(link) -> dict:
        return {"zone": [0.0, 0.0, 1.0, 1.0], "refs": [], "proved": False, "on": False, "camera": 0, **data.get(link.id, {})}

    def store(link, values: dict) -> None:
        data[link.id] = values
        try:
            extras.save(NAME, data)
        except OSError as exc:
            win.snackbar.show_message(str(exc))

    def look(session, values: dict, then) -> None:
        """A picture of the camera, turned as declared: ``then(image, error)``."""
        driver, cameras = session.driver, session.cameras

        def work(_tick):
            found = cameras or driver.cameras()
            if not found:
                raise ValueError(tr("No camera is declared on this printer. Add it in Mainsail or Fluidd, then connect again."))
            camera = found[min(values["camera"], len(found) - 1)]
            return upright(driver.picture(camera), camera)
        session.run(work, then)

    class Bed(QWidget):
        """The picture, the zone to draw, what is seen as changed."""
        drawn = Signal()

        def __init__(self, zone):
            super().__init__()
            self.setFixedSize(480, 360)
            self.setCursor(Qt.CursorShape.CrossCursor)
            self.setAccessibleName("Picture of the bed")
            self.image, self.zone, self.blocks, self.start = None, list(zone), None, None

        def _at(self, event):
            return min(1.0, max(0.0, event.position().x() / self.width())), min(1.0, max(0.0, event.position().y() / self.height()))

        def mousePressEvent(self, event):  # noqa: N802
            self.start = self._at(event)

        def mouseMoveEvent(self, event):  # noqa: N802
            if self.start is not None:
                (a, b), (c, d) = self.start, self._at(event)
                if abs(a - c) > 0.1 and abs(b - d) > 0.1:
                    self.zone, self.blocks = [min(a, c), min(b, d), max(a, c), max(b, d)], None
                    self.update()

        def mouseReleaseEvent(self, _event):  # noqa: N802
            self.start = None
            self.drawn.emit()

        def paintEvent(self, _event):  # noqa: N802
            p, (w, h) = QPainter(self), (self.width(), self.height())
            try:
                p.fillRect(self.rect(), QColor("#202020"))
                if self.image is not None:
                    p.drawImage(self.rect(), self.image)
                x0, y0, x1, y1 = self.zone
                if self.blocks is not None:
                    bw, bh = BLOCK / SIZE[0] * w, BLOCK / SIZE[1] * h
                    for j, i in zip(*self.blocks.nonzero()):
                        p.fillRect(QRectF(x0 * w + i * bw, y0 * h + j * bh, bw, bh), QColor(214, 48, 48, 130))
                p.setPen(QPen(QColor("#FFFFFF"), 4))
                p.drawRect(QRectF(x0 * w, y0 * h, (x1 - x0) * w, (y1 - y0) * h))
                p.setPen(QPen(QColor("#202020"), 1.5))
                p.drawRect(QRectF(x0 * w, y0 * h, (x1 - x0) * w, (y1 - y0) * h))
            finally:
                p.end()

    def edit() -> None:
        s = page.now
        if s is None or not s.ready or not s.cameras:
            win.snackbar.show_message("Connect a printer with a camera first")
            return
        v = of(s.link)
        v["camera"] = max(0, page.camera_choice.currentIndex())
        dlg = dialogs.Dialog(win, "Empty bed check", "camera", width=560)
        dlg.body.addWidget(label("1. Draw the zone to watch on the picture: the bed only, nothing that moves behind it.", "Muted", wrap=True))
        bed = Bed(v["zone"])
        dlg.body.addWidget(bed, 0, Qt.AlignmentFlag.AlignHCenter)
        dlg.body.addWidget(label("2. Bed empty, head parked as in a pause of the series: teach the empty bed. Again with another light.", "Muted", wrap=True))
        row = QHBoxLayout()
        learn, forget, count = Button("The bed is empty: learn it", None, "outlined"), Button("Forget them", None, "text"), label("", "Muted")
        row.addWidget(learn)
        row.addWidget(count, 1)
        row.addWidget(forget)
        dlg.body.addLayout(row)
        dlg.body.addWidget(label("3. Put your smallest part on the bed, of the color that shows the least: it must be seen.", "Muted", wrap=True))
        attempt = Button("A part is on the bed: try", None, "outlined")
        said = label("", "Strong", wrap=True)
        row = QHBoxLayout()
        row.addWidget(attempt)
        row.addWidget(said, 1)
        dlg.body.addLayout(row)
        switch = SwitchRow("Go on by itself when the bed is empty", "Only once a part has been seen in step 3. The series must pause after every part: it is set with this switch.", v["on"])
        dlg.body.addWidget(switch)
        if s.link.kind != "moonraker":
            dlg.body.addWidget(label("Only for Klipper printers: the others do not tell where they are in the file.", "Muted", wrap=True))
        for b in (learn, forget, attempt):
            b.setAutoDefault(False)
        dlg.add_button("close", "Close", "filled")

        def show() -> None:
            count.setText(f"{len(v['refs'])} picture(s) of the empty bed" if v["refs"] else "")
            forget.setVisible(bool(v["refs"]))
            attempt.setEnabled(bool(v["refs"]))
            ready = v["proved"] and bool(v["refs"]) and s.link.kind == "moonraker"
            switch.setEnabled(ready)
            if not ready:
                v["on"] = False
                switch.switch.setChecked(False)
            store(s.link, v)

        def picture(then) -> None:
            for b in (learn, attempt):
                b.setEnabled(False)

            def end(image, error) -> None:
                learn.setEnabled(True)
                if error is not None:
                    said.setText(str(error))
                else:
                    bed.image = image
                    then(grey(image))
                bed.update()
                show()
            look(s, v, end)

        def learned(g) -> None:
            v["refs"] = [*v["refs"], to_text(g)][-MOST:]
            bed.blocks = None
            said.setText("Learned.")

        def tried(g) -> None:
            share, bed.blocks = compare([from_text(r) for r in v["refs"]], g, v["zone"])
            v["proved"] = bool(share > 0)
            said.setText(f"The part is seen: {100 * share:.1f} % of the zone." if share else "The part is not seen: add light, bring the camera closer or draw a smaller zone.")

        def zone() -> None:
            if v["zone"] != bed.zone:
                v["zone"], v["proved"] = list(bed.zone), False
                show()

        def forgotten() -> None:
            v["refs"], v["proved"], bed.blocks = [], False, None
            bed.update()
            show()

        def turned(on: bool) -> None:
            v["on"] = bool(on) and v["proved"]
            if v["on"]:
                win.sequence_page.pause_every = 1
                win.ws.project.pause_every = 1
            store(s.link, v)
        learn.clicked.connect(lambda: picture(learned))
        attempt.clicked.connect(lambda: picture(tried))
        forget.clicked.connect(forgotten)
        bed.drawn.connect(zone)
        switch.switch.toggled.connect(turned)
        picture(lambda _g: None)
        dlg.bed, dlg.learn, dlg.attempt, dlg.switch, dlg.said = bed, learn, attempt, switch, said
        dlg.exec()

    # ------------------------------------------------------------ during a series
    tray = QSystemTrayIcon(win.windowIcon(), win) if QSystemTrayIcon.isSystemTrayAvailable() else None

    def tell(text: str, loud: bool) -> None:
        win.snackbar.show_message(text)
        if loud and tray is not None:
            tray.show()
            tray.showMessage("CeleauSlicer", tr(text), win.windowIcon(), 60_000)

    def check(session, part: int, key, again: bool = True) -> None:
        name, v = session.link.name, of(session.link)

        def still() -> bool:
            return session.ready and session.state.state == "paused" and seen.get(session.link.id) == key

        def then(image, error) -> None:
            if not still():
                return                              # resumed or stopped by hand meanwhile
            if error is not None:
                tell(f"{name}: bed not checked after part {part}, the printer stays paused. {error}", True)
                return
            try:
                share, _blocks = compare([from_text(r) for r in v["refs"]], grey(image), v["zone"])
            except ValueError as exc:
                tell(f"{name}: bed not checked after part {part}, the printer stays paused. {exc}", True)
                return
            if share:
                tell(f"{name}: something is on the bed after part {part}, the printer stays paused", True)
            elif again:                             # two pictures must agree
                QTimer.singleShot(max(1, win.bed_check_wait // 3), win, lambda: still() and check(session, part, key, False))
            else:
                driver = session.driver
                go_on = getattr(driver, "bed_seen", None) or (lambda _part: driver.resume() or True)
                session.run(lambda _tick: go_on(part), lambda alone, failed: tell(f"{name}: bed not checked after part {part}, the printer stays paused. {failed}", True) if failed is not None
                            else tell(f"{name}: bed empty after part {part}, the series goes on" if alone else f"{name}: bed empty after part {part}, the scale decides", False))
        look(session, v, then)

    def follow(session) -> None:
        state, ident = session.state, session.link.id
        if not session.ready:
            return
        if state.state != "paused":
            seen.pop(ident, None)
            return
        if seen.get(ident) == (state.file, state.position) or not of(session.link)["on"] or session.link.kind != "moonraker":
            return                                  # the same pause; another one can follow so fast that nothing was seen in between
        import jobs
        part = between(jobs.find(state.file, state.size) if state.file else None, state.position)
        seen[ident] = key = (state.file, state.position)
        if part is not None:
            QTimer.singleShot(win.bed_check_wait, win, lambda: seen.get(ident) == key and check(session, part, key))
    win.bed_check_wait = WAIT_MS
    old_changed = page._changed

    def changed(session) -> None:
        old_changed(session)
        follow(session)
    page._changed = changed
    button = Button("Empty bed check…", "camera", "text")
    button.clicked.connect(edit)
    page.camera_card.body.addWidget(button)
    win.edit_bed_check = edit

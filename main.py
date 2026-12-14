"""EELS operator console. Run python main.py --help for camera and USB options."""
import argparse
import sys
from datetime import datetime
from pathlib import Path

from PySide6 import QtCore as Qt, QtGui as G, QtWidgets as W
from robot import Camera, Controller, MAX_ANGLE, MAX_SPEED, MODEL, now

STYLE = """
QWidget { background:#0c1117; color:#e7eced; font-family:'Inter','Helvetica Neue',sans-serif; font-size:14px }
QFrame#panel { background:#172029; border:1px solid #34404b; border-radius:10px }
QLabel, QStackedWidget, QStackedWidget > QWidget { background:transparent }
QLabel#brand {font-size:29px; font-weight:800; color:#f4f4e9}
QLabel#heading {font-size:19px; font-weight:650}
QLabel#muted {color:#a5b2bb; font-size:13px}
QLabel#tag {color:#b9cec9; background:#202e30; border:1px solid #385052; border-radius:5px; padding:5px 10px}
QLabel#eyebrow {color:#a9b9c4; font:600 12px 'Helvetica Neue',sans-serif}
QLabel#value {color:#ffb77c; font:600 13px 'Menlo','DejaVu Sans Mono',monospace}
QPushButton,QComboBox,QLineEdit {background:#242e38; border:1px solid #455260; border-radius:5px; padding:7px 10px}
QPushButton:hover {background:#34424f} QPushButton:pressed {background:#53616c}
QPushButton:checked {background:#385150; border-color:#76b6a7; color:white}
QPushButton:disabled, QComboBox:disabled {color:#818d97}
QPushButton#primary {background:#ffb77c; color:#172026; font-weight:700; padding:10px}
QPushButton#primary:disabled {background:#39444d; color:#a5b1b7}
QPushButton#stop {background:#4c252b; border:1px solid #a85259; color:#ffd6d6; font-weight:700; padding:9px}
QPushButton#stop:hover {background:#6b323a}
QPushButton#key {font:600 17px 'Menlo',monospace; padding:3px; background:#28343f}
QPushButton#key[held="true"] {background:#ffb77c; color:#151a20; border-color:#ffc592}
QSlider::groove:horizontal {height:5px; background:#354350; border-radius:2px}
QSlider::sub-page:horizontal {background:#df9f6b; border-radius:2px}
QSlider::handle:horizontal {width:13px; margin:-5px 0; background:#f4bf93; border-radius:6px}
QPlainTextEdit {background:#11191f; color:#cbd9d8; border:0; padding:6px; font:12px 'Menlo','DejaVu Sans Mono',monospace}
QCheckBox {background:transparent; font-size:12px}
QComboBox {padding:5px 10px; font-size:13px}
QLabel#tag {color:#90e1cd}
QPushButton#primary:hover {background:#ffcb9d}
QLineEdit:focus,QPlainTextEdit:focus {border:1px solid #e0a777}
"""


def label(text, role="muted"):
    item = W.QLabel(text)
    item.setTextFormat(Qt.Qt.TextFormat.PlainText)
    item.setObjectName(role)
    return item


def panel():
    frame = W.QFrame()
    frame.setObjectName("panel")
    box = W.QVBoxLayout(frame)
    box.setContentsMargins(16, 12, 16, 12)
    box.setSpacing(8)
    return frame, box


def row(layout, *items):
    line = W.QHBoxLayout()
    layout.addLayout(line)
    for item in items:
        if item is None:
            line.addStretch()
        else:
            line.addWidget(item)
    return line


class Propulsor(W.QWidget):
    """Top view of the two screw shells. Direction and bend follow acknowledged commands."""
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(66)
        self.values = (0, 0, 0)
        self.phase = [0., 0.]
        self.stamp = now()

    def paintEvent(self, event):
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.RenderHint.Antialiasing)
        p.translate(self.width()/2, self.height()/2)
        scale = min(self.width()/340, self.height()/76)
        p.scale(scale, scale)
        front, rear, angle = self.values
        t = now()
        for i, power in enumerate((rear, front)):
            self.phase[i] = (self.phase[i] + power*1.6*min(.1,t-self.stamp)) % 21
            p.save()
            if i:
                p.rotate(-angle / 8)
            p.translate(8 if i else -137, -16)
            shell = G.QPainterPath()
            shell.addRoundedRect(Qt.QRectF(0,0,129,32), 12, 12)
            p.fillPath(shell, G.QColor("#243e42"))
            p.setPen(G.QPen(G.QColor("#83c8b8"), 1.7))
            p.drawPath(shell)
            p.setClipPath(shell)
            for j in range(-1, 8):
                x = j*21+self.phase[i]
                p.drawLine(Qt.QPointF(x,0), Qt.QPointF(x+(16 if i else -16),32))
            p.restore()
        p.setPen(G.QPen(G.QColor("#b9c8ca"), 3))
        p.drawLine(-8,0,8,0)
        p.setBrush(G.QColor("#ffb77c"))
        p.drawEllipse(Qt.QPointF(0,0),5,5)
        self.stamp = t


class Monitor(W.QLabel):
    """Standby instrument drawn independently of the camera feed."""
    def paintEvent(self, event):
        if self.pixmap() and not self.pixmap().isNull():
            return super().paintEvent(event)
        import math
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), G.QColor("#0a1219"))
        p.translate(self.width()/2, self.height()/2)
        scale = min(self.width()/700, self.height()/410)
        p.scale(scale, scale)
        p.setPen(G.QColor("#1c3039"))
        for x in range(-600,601,20):
            for y in range(-400,401,20):
                p.drawPoint(x,y)
        for side in (-1,1):
            p.save()
            p.scale(side,side)
            for i in range(26):
                path = G.QPainterPath()
                for x in range(-600,601,4):
                    y = 120+i*8 + 51*math.sin(x/117+i*.04)+23*math.cos(x/61-i*.06)-.32*x
                    if x == -600:
                        path.moveTo(x,y)
                    else:
                        path.lineTo(x,y)
                p.setPen(G.QColor(54,118,122,40+i*2))
                p.drawPath(path)
            p.restore()
        glow = G.QRadialGradient(0,-18,285)
        glow.setColorAt(0,G.QColor("#102731"))
        glow.setColorAt(.7,G.QColor("#ed0a1219"))
        glow.setColorAt(1,G.QColor("#000a1219"))
        p.fillRect(Qt.QRectF(-300,-320,600,600),glow)
        p.translate(0,-35)
        p.setPen(G.QPen(G.QColor("#294850"),1))
        for radius in (88,96):
            p.drawEllipse(Qt.QPointF(0,0),radius,radius)
        for i in range(60):
            p.drawLine(0,97,0,104 if i%5==0 else 99)
            p.rotate(6)
        p.drawLine(-232,0,232,0)
        for side in (-1,1):
            p.save()
            p.scale(side,1)
            p.setPen(G.QPen(G.QColor("#6eb4ae"),1.3))
            p.setBrush(G.QColor("#142d37"))
            p.drawRoundedRect(10,-15,146,30,6,6)
            p.drawRoundedRect(159,-12,10,24,3,3)
            p.drawRoundedRect(174,-7,6,14,2,2)
            for x in range(20,143,19):
                p.drawPolygon(G.QPolygonF([Qt.QPointF(x-7,-21),Qt.QPointF(x,-21),
                    Qt.QPointF(x+14,21),Qt.QPointF(x+7,21)]))
            p.restore()
        p.setBrush(G.QColor("#ffb77c"))
        p.drawEllipse(Qt.QPointF(0,0),6,6)
        p.setPen(G.QColor("#87cfc2"))
        p.setFont(G.QFont("Monospace",10,G.QFont.Weight.DemiBold))
        p.drawText(Qt.QRectF(-300,117,600,24),Qt.Qt.AlignmentFlag.AlignCenter,"L A R P    /    S T A N D B Y")
        p.setFont(self.font())
        p.setPen(G.QColor("#abbfc7"))
        p.drawText(Qt.QRectF(-320,144,640,25),Qt.Qt.AlignmentFlag.AlignCenter,self.text())
        p.end()


class Window(W.QWidget):
    def __init__(self, source, port):
        super().__init__()
        self.camera = Camera(source)
        self.robot = Controller(self.camera, port)
        self.keys = set()
        self.manual_mode = False
        self.source = source
        self.setWindowTitle("EELS  /  LARP")
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(930)
        self.resize(1160, 766)
        root = W.QVBoxLayout(self)
        root.setContentsMargins(20, 15, 20, 15)
        root.setSpacing(12)
        self.state = label("Disarmed", "tag")
        self.link = W.QComboBox()
        self.link.addItems(["Simulation", "USB Pico"])
        self.link.setCurrentIndex(int(port is not None))
        self.port = port or "auto"
        self.inputs = W.QComboBox()
        self.inputs.addItems(["Camera off"] + [f"Camera {i}" for i in range(6)])
        if source.isdecimal() and int(source)<6:
            self.inputs.setCurrentIndex(int(source)+1)
        elif source != "off":
            self.inputs.addItem(Path(source).name)
            self.inputs.setCurrentIndex(7)
        self.original = source
        self.inputs.currentIndexChanged.connect(self.switch)
        row(root, label("EELS", "brand"), label("   /    LARP     •     Operator console"), None,
            self.inputs, self.link, self.state)

        grid = W.QGridLayout()
        grid.setSpacing(12)
        root.addLayout(grid, 1)
        camera, box = panel()
        grid.addWidget(camera, 0, 0)
        self.feed_info = label("Opening camera")
        row(box, label("Camera view", "heading"), None, self.feed_info)
        self.video = Monitor("Opening camera")
        self.video.setAlignment(Qt.Qt.AlignmentFlag.AlignCenter)
        self.video.setMinimumSize(250, 170)
        self.video.setSizePolicy(W.QSizePolicy.Policy.Ignored, W.QSizePolicy.Policy.Expanding)
        self.video.setStyleSheet("background:#090e12;color:#a5b2bb;border-radius:4px")
        box.addWidget(self.video, 1)
        self.status = label("Disarmed")
        self.status.setWordWrap(True)
        self.status.setMaximumHeight(38)
        box.addWidget(self.status)

        control, box = panel()
        control.setMinimumWidth(364)
        grid.addWidget(control, 0, 1)
        box.addWidget(label("Drive control", "heading"))
        self.tabs = [W.QPushButton("Manual"), W.QPushButton("Vision")]
        row(box, *self.tabs)
        self.pair = W.QComboBox()
        self.pair.addItems(["Rear +   /   Front −", "Rear −   /   Front +", "Rear +   /   Front +", "Rear −   /   Front −"])
        self.steer = W.QComboBox()
        self.steer.addItems(["Off", "Left increases", "Left decreases"])
        row(box, label("Forward pulses"), None, self.pair)
        row(box, label("Steering  ·  GP3"), None, self.steer)
        self.speed = self.slider(box, "Drive offset", MAX_SPEED, 100, " µs")
        self.angle = self.slider(box, "Steering offset", MAX_ANGLE, 60, " µs")
        self.pages = W.QStackedWidget()
        box.addWidget(self.pages, 1)
        for i, tab in enumerate(self.tabs):
            tab.setCheckable(True)
            tab.clicked.connect(lambda _, page=i: self.select(page))
        manual = W.QWidget()
        self.pages.addWidget(manual)
        controls = W.QVBoxLayout(manual)
        controls.setContentsMargins(0, 4, 0, 0)
        self.channel = W.QComboBox()
        self.channel.addItems(["Both screws", "Front only", "Rear only", "Steering only"])
        row(controls, label("Actuators"), None, self.channel)
        keys = W.QGridLayout()
        keys.setSpacing(4)
        keyrow = row(controls, label("Hold to drive\nRelease to stop"), None)
        keyrow.addLayout(keys)
        self.buttons = {}
        for k, y, x in (("W",0,1), ("A",1,0), ("S",1,1), ("D",1,2)):
            b = W.QPushButton(k)
            b.setObjectName("key")
            b.setFixedSize(44, 32)
            b.setFocusPolicy(Qt.Qt.FocusPolicy.NoFocus)
            b.pressed.connect(lambda key=k: self.key(key, True))
            b.released.connect(lambda key=k: self.key(key, False))
            keys.addWidget(b,y,x)
            self.buttons[k] = b
        self.hint = label("")
        self.hint.setAlignment(Qt.Qt.AlignmentFlag.AlignCenter)
        controls.addWidget(self.hint)
        controls.addStretch()
        self.drive = W.QPushButton("Arm manual drive")
        self.drive.clicked.connect(lambda: self.start(True))
        controls.addWidget(self.drive)

        autonomous = W.QWidget()
        self.pages.addWidget(autonomous)
        mission = W.QVBoxLayout(autonomous)
        mission.setContentsMargins(0,8,0,0)
        mission.addWidget(label("MISSION OBJECTIVE", "eyebrow"))
        self.goal = W.QPlainTextEdit("Move forward until you see a red STOP marker, then stop.")
        self.goal.setMaximumHeight(65)
        mission.addWidget(self.goal)
        mission.addWidget(label("Local   /   " + MODEL))
        self.result = label("Awaiting first frame", "tag")
        mission.addWidget(self.result)
        self.confirm = W.QCheckBox("Camera and drive directions verified")
        mission.addWidget(self.confirm)
        mission.addStretch()
        self.auto = W.QPushButton("Start mission")
        self.auto.clicked.connect(lambda: self.start(False))
        mission.addWidget(self.auto)
        for button in (self.drive, self.auto):
            button.setObjectName("primary")
        self.stop_btn = W.QPushButton("Emergency stop     [ Space ]")
        self.stop_btn.setObjectName("stop")
        self.stop_btn.clicked.connect(self.stop)
        box.addWidget(self.stop_btn)

        motors, motorbox = panel()
        grid.addWidget(motors, 1, 1)
        motorbox.addWidget(label("PWM commands   /   µs", "heading"))
        self.drawing = Propulsor()
        motorbox.addWidget(self.drawing, 1)
        self.values = label("Rear 0%     Front 0%     Joint 0°", "value")
        self.values.setAlignment(Qt.Qt.AlignmentFlag.AlignCenter)
        motorbox.addWidget(self.values)
        events, eventsbox = panel()
        grid.addWidget(events, 1, 0)
        eventsbox.addWidget(label("Activity", "heading"))
        self.history = W.QPlainTextEdit()
        self.history.setReadOnly(True)
        self.history.setMaximumBlockCount(100)
        self.history.setMaximumHeight(100)
        self.history.setPlaceholderText("Ready   /   Arm to drive or select Vision to set a goal.")
        eventsbox.addWidget(self.history)
        grid.setColumnStretch(0, 2)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(0, 4)
        grid.setRowStretch(1, 1)
        for dropdown in (self.link, self.inputs, self.pair, self.steer, self.channel):
            dropdown.currentIndexChanged.connect(lambda _: self.confirm.setChecked(False))
        self.select(0)
        W.QApplication.instance().installEventFilter(self)
        self.timer = Qt.QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(40)

    def switch(self, index):
        self.camera.done.set()
        self.camera.thread.join(.4)
        self.source = self.original if index == 7 else str(index-1) if index else "off"
        self.robot.camera = self.camera = Camera(self.source)

    def slider(self, layout, title, maximum, default, unit):
        value = label("", "value")
        row(layout, label(title), None, value)
        slider = W.QSlider(Qt.Qt.Orientation.Horizontal)
        slider.setFixedHeight(19)
        slider.setStyleSheet("background:transparent")
        slider.setRange(1, maximum)
        slider.valueChanged.connect(lambda n: value.setText(f"{n}{unit}"))
        slider.setValue(default)
        layout.addWidget(slider)
        return slider

    def select(self, page):
        self.pages.setCurrentIndex(page)
        for i, tab in enumerate(self.tabs):
            tab.setChecked(i == page)

    def key(self, key, down):
        if not self.active() or not self.manual_mode or self.robot.cancel.is_set():
            return
        if down:
            self.keys.add(key)
        else:
            self.keys.discard(key)
        self.manual_input()

    def start(self, manual):
        objective = self.goal.toPlainText().strip()
        if not manual and not objective:
            return
        self.keys.clear()
        self.manual_mode = manual
        self.setFocus()
        rear, front = [(1,-1),(-1,1),(1,1),(-1,-1)][self.pair.currentIndex()]
        steer = [0,1,-1][self.steer.currentIndex()]
        self.robot.port = self.port if self.link.currentIndex() else None
        if not manual and self.robot.port and not (self.camera.live_source and self.confirm.isChecked()):
            return
        self.robot.profile = front, rear, steer
        self.robot.speed = self.speed.value()
        self.robot.bend = self.angle.value()
        self.history.appendPlainText(self.link.currentText() + "   /   " + self.pair.currentText() + "   /   GP3 " + self.steer.currentText())
        self.robot.start(None if manual else objective)
        self.refresh()

    def stop(self):
        self.keys.clear()
        self.robot.stop()

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == Qt.QEvent.Type.ApplicationDeactivate or (kind == Qt.QEvent.Type.WindowDeactivate and obj is self):
            self.stop()
        if kind in (Qt.QEvent.Type.KeyPress, Qt.QEvent.Type.KeyRelease) and self.active():
            key = event.key()
            if key == Qt.Qt.Key.Key_Space:
                self.stop()
                return True
            if key in (65, 68, 83, 87):
                if self.manual_mode and not event.isAutoRepeat():
                    self.key(chr(key), kind == Qt.QEvent.Type.KeyPress)
                return True
        return super().eventFilter(obj, event)

    def active(self):
        return self.robot.thread is not None and self.robot.thread.is_alive()

    def manual_input(self):
        power = self.speed.value() * (("W" in self.keys)-("S" in self.keys))
        angle = self.angle.value() * (("A" in self.keys)-("D" in self.keys))
        channel = self.channel.currentIndex()
        f,r,a = self.robot.profile
        self.robot.manual = (power*f if channel in (0,1) else 0, power*r if channel in (0,2) else 0,
                             angle*a if channel in (0,3) else 0, now())

    def refresh(self):
        self.robot.heartbeat = now()
        active = self.active()
        if active and self.manual_mode:
            self.manual_input()
        for widget in (*self.tabs, self.drive, self.auto, self.goal, self.channel, self.inputs, self.link, self.pair, self.steer, self.confirm):
            widget.setEnabled(not active)
        self.confirm.setVisible(bool(self.link.currentIndex()))
        self.speed.setEnabled(not active or self.manual_mode)
        self.angle.setEnabled(bool(self.steer.currentIndex()) and self.speed.isEnabled())
        self.hint.setText("W / S   Drive      •      A / D   Steer" if self.steer.currentIndex()
                          else "Enable GP3 above to steer with A / D")
        self.result.setText(self.robot.decision)
        self.auto.setEnabled(not active and self.camera.frame is not None and
                             (not self.link.currentIndex() or (self.camera.live_source and self.confirm.isChecked())))
        for key, b in self.buttons.items():
            held = active and key in self.keys
            if b.property("held") != held:
                b.setProperty("held", held)
                b.style().unpolish(b)
                b.style().polish(b)
        status = self.robot.status
        self.state.setText(("Manual" if self.manual_mode else "Autonomous") if active else "Idle")
        self.status.setText(status)
        self.drive.setText("Manual drive active" if active and self.manual_mode else "Arm manual drive")
        while not self.robot.history.empty():
            stamp = datetime.now().strftime("%H:%M:%S")
            self.history.appendPlainText(stamp + "   " + self.robot.history.get())
        front, rear, angle, until = self.robot.command
        if now() >= until:
            front = rear = angle = 0
        f,r,a = self.robot.profile
        self.drawing.values = (front*f,rear*r,angle*a)
        self.drawing.update()
        joint = str(1500+angle) if self.robot.centered else "OFF"
        self.values.setText(f"GP2 {1450+rear}   GP4 {1450+front}   GP3 {joint}")
        frame = self.camera.frame
        if frame is None or now()-frame[0] > .8:
            self.feed_info.setText("STANDBY")
            self.video.setText(self.camera.status if frame is None else "Waiting for fresh video")
            return
        img = frame[1]
        h, w = img.shape[:2]
        name = f"USB / webcam {self.source}" if self.camera.live_source else Path(self.source).name
        self.feed_info.setText(f"{name}   ·   {w} × {h}")
        image = G.QImage(img.data, w, h, img.strides[0], G.QImage.Format.Format_BGR888)
        self.video.setPixmap(G.QPixmap.fromImage(image).scaled(self.video.size(),
            Qt.Qt.AspectRatioMode.KeepAspectRatio, Qt.Qt.TransformationMode.SmoothTransformation))

    def closeEvent(self, event):
        self.stop()
        self.timer.stop()
        W.QApplication.instance().removeEventFilter(self)
        self.camera.done.set()
        if self.robot.thread:
            self.robot.thread.join(2)
        self.camera.thread.join(.5)
        event.accept()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usb", nargs="?", const="auto", metavar="PORT",
                        help="Use the USB Pico. Optionally specify its serial port.")
    parser.add_argument("--camera", default="off", help="Camera index, image, or video path")
    args = parser.parse_args()
    app = W.QApplication(sys.argv[:1])
    window = Window(args.camera, args.usb)
    window.show()
    sys.exit(app.exec())

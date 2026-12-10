"""LARP operator console. Run python main.py --help for camera and USB options."""
import argparse
import sys
from datetime import datetime
from pathlib import Path

from PySide6 import QtCore as Qt, QtGui as G, QtWidgets as W
from robot import Camera, Controller, MAX_ANGLE, MAX_SPEED, MODEL, now

STYLE = """
QWidget { background:#10151b; color:#e7eced; font-family:'Inter','Helvetica Neue',sans-serif; font-size:14px }
QFrame#panel { background:#192129; border:1px solid #34404b; border-radius:10px }
QLabel, QStackedWidget, QStackedWidget > QWidget { background:transparent }
QLabel#brand {font-size:29px; font-weight:800; color:#f4f4e9}
QLabel#heading {font-size:19px; font-weight:650}
QLabel#muted {color:#a5b2bb; font-size:13px}
QLabel#tag {color:#b9cec9; background:#202e30; border:1px solid #385052; border-radius:5px; padding:5px 10px}
QLabel#eyebrow {color:#a9b9c4; font:600 12px 'Helvetica Neue',sans-serif}
QLabel#value {color:#f3b784; font:600 16px 'Menlo','DejaVu Sans Mono',monospace}
QPushButton,QComboBox,QLineEdit {background:#242e38; border:1px solid #455260; border-radius:5px; padding:7px 10px}
QPushButton:hover {background:#34424f} QPushButton:pressed {background:#53616c}
QPushButton:checked {background:#385150; border-color:#76b6a7; color:white}
QPushButton:disabled, QComboBox:disabled {color:#818d97}
QPushButton#primary {background:#f3b784; color:#172026; font-weight:700; padding:10px}
QPushButton#primary:disabled {background:#39444d; color:#a5b1b7}
QPushButton#stop {background:#4c252b; border:1px solid #a85259; color:#ffd6d6; font-weight:700; padding:9px}
QPushButton#stop:hover {background:#6b323a}
QPushButton#key {font:600 17px 'Menlo',monospace; padding:3px; background:#28343f}
QPushButton#key[held="true"] {background:#f3b784; color:#151a20; border-color:#ffc592}
QSlider::groove:horizontal {height:5px; background:#354350; border-radius:2px}
QSlider::sub-page:horizontal {background:#df9f6b; border-radius:2px}
QSlider::handle:horizontal {width:13px; margin:-5px 0; background:#f4bf93; border-radius:6px}
QPlainTextEdit {background:#11191f; color:#cbd9d8; border:0; padding:6px; font:12px 'Menlo','DejaVu Sans Mono',monospace}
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
            self.phase[i] = (self.phase[i] + power*110*min(.1,t-self.stamp)) % 21
            p.save()
            if i:
                p.rotate(-angle)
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
        p.setBrush(G.QColor("#f3b784"))
        p.drawEllipse(Qt.QPointF(0,0),5,5)
        self.stamp = t


class Window(W.QWidget):
    def __init__(self, source, port):
        super().__init__()
        self.camera = Camera(source)
        self.robot = Controller(self.camera, port)
        self.keys = set()
        self.manual_mode = False
        self.source = source
        self.setWindowTitle("LARP · Operator console")
        self.setStyleSheet(STYLE)
        self.resize(1060, 730)
        root = W.QVBoxLayout(self)
        root.setContentsMargins(20, 15, 20, 15)
        root.setSpacing(12)
        self.state = label("Disarmed", "tag")
        row(root, label("LARP", "brand"), label(" /   Operator console"), None,
            label("Simulated Pico" if port is None else "USB Pico", "tag"), self.state)

        grid = W.QGridLayout()
        grid.setSpacing(12)
        root.addLayout(grid, 1)
        camera, box = panel()
        grid.addWidget(camera, 0, 0)
        self.feed_info = label("Opening camera")
        row(box, label("Camera view", "heading"), None, self.feed_info)
        self.video = W.QLabel("Opening camera")
        self.video.setAlignment(Qt.Qt.AlignmentFlag.AlignCenter)
        self.video.setMinimumSize(250, 170)
        self.video.setSizePolicy(W.QSizePolicy.Policy.Ignored, W.QSizePolicy.Policy.Expanding)
        self.video.setStyleSheet("background:#090e12;color:#a5b2bb;border-radius:4px")
        box.addWidget(self.video, 1)
        self.status = label("Disarmed")
        self.status.setWordWrap(True)
        box.addWidget(self.status)

        control, box = panel()
        control.setMinimumWidth(310)
        grid.addWidget(control, 0, 1)
        box.addWidget(label("Control station", "heading"))
        self.tabs = [W.QPushButton("Manual"), W.QPushButton("Autonomous")]
        row(box, *self.tabs)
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
        self.speed = self.slider(controls, "Throttle", round(100*MAX_SPEED), 20, "%")
        self.angle = self.slider(controls, "Steering limit", MAX_ANGLE, 12, "°")
        keys = W.QGridLayout()
        keys.setSpacing(4)
        keyrow = row(controls, label("Hold to drive"), None)
        keyrow.addLayout(keys)
        self.buttons = {}
        for k, y, x in (("W",0,1), ("A",1,0), ("S",1,1), ("D",1,2)):
            b = W.QPushButton(k)
            b.setObjectName("key")
            b.setFixedSize(36, 29)
            b.setFocusPolicy(Qt.Qt.FocusPolicy.NoFocus)
            b.pressed.connect(lambda key=k: self.key(key, True))
            b.released.connect(lambda key=k: self.key(key, False))
            keys.addWidget(b,y,x)
            self.buttons[k] = b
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
        self.goal.setMaximumHeight(88)
        mission.addWidget(self.goal)
        mission.addWidget(label(MODEL))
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
        motorbox.addWidget(label("Actuator commands", "heading"))
        self.drawing = Propulsor()
        motorbox.addWidget(self.drawing, 1)
        self.values = label("Rear 0%     Front 0%     Joint 0°", "value")
        self.values.setAlignment(Qt.Qt.AlignmentFlag.AlignCenter)
        motorbox.addWidget(self.values)
        events, eventsbox = panel()
        grid.addWidget(events, 1, 0)
        eventsbox.addWidget(label("Command log", "heading"))
        self.history = W.QPlainTextEdit()
        self.history.setReadOnly(True)
        self.history.setMaximumBlockCount(100)
        self.history.setMaximumHeight(112)
        self.history.setPlaceholderText("Commands and model decisions appear here when you start.")
        eventsbox.addWidget(self.history)
        grid.setColumnStretch(0, 2)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(0, 4)
        grid.setRowStretch(1, 1)
        self.select(0)
        W.QApplication.instance().installEventFilter(self)
        self.timer = Qt.QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(40)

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
        self.robot.start(None if manual else objective)
        self.refresh()

    def stop(self):
        self.keys.clear()
        self.robot.stop()

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == Qt.QEvent.Type.ApplicationDeactivate and self.manual_mode:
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
        power = self.speed.value()/100 * (("W" in self.keys)-("S" in self.keys))
        angle = self.angle.value() * (("A" in self.keys)-("D" in self.keys))
        channel = self.channel.currentIndex()
        self.robot.manual = (power if channel in (0,1) else 0, power if channel in (0,2) else 0,
                             angle if channel in (0,3) else 0, now())

    def refresh(self):
        active = self.active()
        if active and self.manual_mode:
            self.manual_input()
        for widget in (*self.tabs, self.drive, self.auto, self.goal, self.channel):
            widget.setEnabled(not active)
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
        self.drawing.values = (front,rear,angle)
        self.drawing.update()
        self.values.setText(f"Rear {rear:.0%}     Front {front:.0%}     Joint {angle}°")
        frame = self.camera.frame
        if frame is None or now()-frame[0] > .8:
            self.feed_info.setText("No fresh frame")
            self.video.setText(self.camera.status)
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
    parser.add_argument("--camera", default="0", help="Camera index, image, or video path")
    args = parser.parse_args()
    app = W.QApplication(sys.argv[:1])
    window = Window(args.camera, args.usb)
    window.show()
    sys.exit(app.exec())

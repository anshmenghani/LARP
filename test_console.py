"""Run with python test_console.py. No USB, camera or local model required."""
import os
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import json
import unittest
import time
from unittest.mock import patch
import numpy as np
from PySide6.QtTest import QTest
from main import Window, W, Qt
from robot import Controller, validate, now
from pico.main import Endpoint, pulses

class Tests(unittest.TestCase):
    def test_pico(self):
        log = []
        t = [0]
        e = Endpoint(lambda *args: log.append(pulses(*args)), lambda: t[0])
        self.assertEqual(log[-1],(1450,1450,0))
        e.receive(dict(id=1,op='ping'))
        e.receive(dict(id=2,op='arm',steer=True,token=1))
        move = dict(id=3,op='move',front=-100,rear=100,steering=60,duration_ms=180,token=2)
        self.assertTrue(e.receive(move)['ok'])
        self.assertEqual(log[-1],(1350,1550,1560))
        t[0]=181
        e.tick()
        self.assertEqual(log[-1],(1450,1450,1500))
        t[0]=651
        e.tick()
        self.assertFalse(e.armed)
        self.assertEqual(log[-1],(1450,1450,0))
        self.assertFalse(e.receive(move)['ok'])

    def test_vision(self):
        class Camera:
            @property
            def frame(self):
                return now(),np.zeros((48,64,3),np.uint8)
        c = Controller(Camera(),None)
        def decision(a):
            return dict(action=a,reason="test",mission_complete=a=="STOP",certain=True)
        with patch("robot.ask_model",side_effect=[decision("FORWARD"),decision("STOP")]):
            c.start("test")
            for _ in range(60):
                c.heartbeat = now()
                time.sleep(.025)
                if not c.thread.is_alive():
                    break
            self.assertEqual(c.status,"Mission complete")
        with patch("robot.ask_model",return_value=decision("LEFT")):
            c.start("test")
            c.thread.join(1)
            self.assertIn("disabled",c.status)
        for invalid in (decision("REVERSE"),dict(decision("LEFT"),certain=False)):
            with self.assertRaises(ValueError):
                validate(json.dumps(invalid))

    def test_gui(self):
        app = W.QApplication.instance() or W.QApplication([])
        w=Window("off",None)
        w.show()
        def wait():
            for _ in range(14):
                app.processEvents()
                time.sleep(.01)
        wait()
        if os.getenv("PREVIEW"):
            w.grab().save(os.environ["PREVIEW"])
        w.steer.setCurrentIndex(1)
        w.drive.click()
        wait()
        for key, expected in zip("WASD",[(-100,100,0),(0,0,60),(100,-100,0),(0,0,-60)]):
            QTest.keyPress(w,ord(key))
            wait()
            self.assertEqual(w.robot.command[:3],expected)
            QTest.keyRelease(w,ord(key))
            wait()
            self.assertEqual(w.robot.command[:3],(0,0,0))
        QTest.keyPress(w,Qt.Qt.Key.Key_Space)
        wait()
        self.assertFalse(w.active())
        w.close()

if __name__ == "__main__":
    unittest.main()

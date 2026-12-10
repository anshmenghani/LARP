# LARP (Lightweight Articulated Robotic Propulsor)

LARP is an environmental robotics prototype inspired by NASA JPL’s Exobiology Extant Life Surveyor (EELS). Its two cylindrical modules have rotating screw shells with opposite thread directions for propulsion. A servo bends the joint between them to steer.

An operator can drive LARP with the keyboard while watching its forward-facing camera, or give it a goal such as “move forward until you see a red STOP marker.” In autonomous mode, Qwen runs locally on the Mac, examines a camera frame, and selects a short movement or a stop. The Mac sends each validated command over USB to a Raspberry Pi Pico 2 WH, which controls the three servos.

## Software layout

Run one desktop application. `main.py` draws the camera view and handles the keyboard. `robot.py` reads the camera, asks local Qwen for a decision, and sends bounded commands over USB. `pico/main.py` validates commands and drives the servos. The app imports the Pico validator for simulation, so keep the folder together.

## Install on your Mac

Extract the ZIP to Downloads. With Homebrew installed, run:

```bash
cd ~/Downloads/LARP
brew install python@3.12 ollama
"$(brew --prefix python@3.12)/bin/python3.12" -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
brew services start ollama
ollama pull qwen3-vl:4b-instruct
python main.py
```

For an existing install, activate its environment and run `python -m pip install -r requirements.txt`. Manual control works without Ollama running. Local model setup is required for missions.

## First drive

The window title identifies the endpoint. The default is **Simulated Pico**. Start there. In the **Manual** tab, click **Arm manual drive**, then hold W/S for propulsion and A/D for steering. Combine W+A to drive while turning. Release the keys to center and stop. Click **STOP** or press **Space** to disarm. Leaving the application also stops manual control. Choose front, rear, or steering only before arming for individual servo tests.

For autonomy, select **Autonomous**, enter an objective while disarmed and click **Start mission**. This explicitly arms the outputs. Qwen receives a recent camera image and the objective, and returns an action and short reason shown in the window. A validated action produces a single 240 ms movement, followed by a fresh observation. An uncertain STOP ends the run as incomplete. The UI shows source and acknowledged commanded values. Motor speed and joint position are unmeasured.

```bash
python main.py --camera 1                # Try your USB borescope in simulation
python main.py --camera scene.jpg        # Static test image in simulation
python main.py --usb --camera 1          # Real Pico and live camera
```

macOS lists your borescope as **HD Camera**. Its OpenCV index can change. Verify the view by moving an object in front of the lens. Select a live camera index for physical autonomous runs. Allow the launching application camera access in macOS settings.

## Load the Pico once

Disconnect servo power and the servo/buffer harness for flashing. On a new board, hold BOOTSEL while connecting Pico USB, then drag the **Pico 2 W** MicroPython UF2 onto its boot volume. An existing MicroPython board can go directly to the commands below. [Pico 2 W firmware](https://micropython.org/download/RPI_PICO2_W/)

```bash
python -m pip install mpremote
mpremote connect auto fs cp pico/main.py :main.py
mpremote connect auto reset
```

Close Thonny or mpremote before opening the control link. Start the desktop app with `--usb`. It opens the port when you arm or start a mission and closes it on stop. If detection fails, run `python -m serial.tools.list_ports -v` and pass the actual port, e.g. `python main.py --usb /dev/cu.usbmodem101 --camera 1`. Reconnect the cable and explicitly start a new session after a link failure.

## Bench wiring and calibration

USB powers the Pico. Leave VSYS (pin 39) and VBUS (pin 40) empty. Use the regulated external supply for the servos and buffer. Connect Pico ground to the supply's DC negative rail. Wire with both supplies disconnected. Support the screw shells clear of the bench for initial tests. Keep the servo power disconnect accessible and switch it off before unplugging Pico USB. A Pico without power cannot generate neutral pulses.

| Connection | Destination |
|---|---|
| Regulated external +5 V distribution | Each servo's positive power lead directly and buffer pin 14 (VCC). Leave Pico VSYS empty for USB power |
| External supply negative / common ground | Each servo ground directly, Pico GND (e.g. physical pin 3), buffer pin 7, and all enabled output-enable pins |
| Pico GP0, physical pin 1 | Buffer pin 2 (1A). Buffer pin 3 (1Y) to front FS90R signal |
| Pico GP1, physical pin 2 | Buffer pin 5 (2A). Buffer pin 6 (2Y) to rear FS90R signal |
| Pico GP2, physical pin 4 | Buffer pin 9 (3A). Buffer pin 8 (3Y) to MG92B signal |
| Buffer pins 1, 4, 10 | Ground to enable channels 1–3 |
| Unused buffer channel | Pin 13 to +5 V to disable. Pin 12 to ground. Leave pin 11 open |
| 100 nF ceramic | Across buffer pins 14 and 7, close to the IC |
| Second 100 nF ceramic | Across the logic supply and ground near the board entry |
| FIT0819 USB camera | MacBook USB port or data-capable adapter |

Use separate +5 V and ground distribution connectors with sufficient terminals for all branches. Use additional rated connectors as needed. Route servo supply and return currents through the distribution wiring. The breadboard carries logic wiring only. Keep 5 V away from Pico GPIO and 3V3. Check the supply voltage and polarity with a meter before connecting the board.

Start at low throttle with one actuator selected. Tune `NEUTRAL_US` for zero FS90R creep and a centered MG92B. Set each `DIRECTION` sign after checking actual thrust and left bend. The initial signs are provisional. Adjust `SPEED_SPAN_US` for drive response and `STEER_US_PER_DEG` and `MAX_ANGLE` to avoid mechanical binding. Reflash after changing calibration and restart the desktop app from the same folder.

## Limits

The Pico starts locked, requires an explicit arm per session, expires individual movements independently, and locks after 650 ms without valid communication. Stop and focus loss cancel manual renewal. A late model response cannot restart a canceled mission. Each mission is limited to 150 seconds. Loss of fresh frames, malformed responses, and expired observations stop autonomy. A substantial scene change prompts a new observation. The physical image-age budget is 12 seconds, and the simulation budget is 120 seconds to allow slow CPU testing.

If model startup takes too long, prewarm it before starting a mission:

```bash
curl -sS http://127.0.0.1:11434/api/generate -d '{"model":"qwen3-vl:4b-instruct","keep_alive":"10m","options":{"num_ctx":3072}}'
```

This minimal build uses raw video and Qwen. The timestamped command log is an in-window readout. The articulated schematic animates acknowledged screw and steering commands for their commanded duration. The WASD pad supports both the keyboard and click-and-hold. For a demo recording, capture the window on your Mac. [Qwen model](https://ollama.com/library/qwen3-vl:4b-instruct) · [Pico pinout and power](https://pip.raspberrypi.com/documents/RP-008304-DS) · [Buffer pinout](https://www.ti.com/lit/ds/symlink/cd74hct125.pdf)

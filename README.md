# LARP | Lightweight Articulated Robotic Propulsor

**Ansh Menghani · Aerospace Engineering, Georgia Tech · December 2026**

LARP is a two-segment robot that moves by rotating its outer shells. Each shell carries a helical thread, and the two threads wind in opposite directions. A joint between the segments lets the robot bend while it drives. A forward-facing USB borescope gives the operator and a local vision-language model the same view of the terrain.

I built LARP to explore a question inspired by NASA JPL’s Exobiology Extant Life Surveyor (EELS). How much of a screw-driven robot’s locomotion and perception can I reproduce with 3D-printed parts, three hobby servos, and a laptop?

The prototype has moved under its own screw drive on carpet. The harder problem is getting the same motion on every run. A shell can spin while the body rolls, the tread slips, or the tether pulls the nose off course. This README explains how to separate those effects from software and motor problems.

> **Scope** — LARP is an independent, tethered tabletop experiment. Its long-term motivation includes navigating confined spaces and exploring ideas for future endoscopic robots. This prototype is for external bench testing only. It has no clinical validation, force sensing, or independent collision detection.

[Quick start](#quick-start) · [Mechanics](#mechanics) · [Electronics](#electronics) · [First drive](#first-drive) · [Vision](#vision) · [Testing](#testing) · [Troubleshooting](#troubleshooting)

## Quick start

Use **EELS-1500.zip** for the instructions below. Extract it and open Terminal in the folder containing `Start.command`. The application opens in **Simulation** with the camera off. A Pico, camera, and model are all optional for the first manual test.

```bash
# Adjust this path if you extracted the archive elsewhere.
cd ~/Downloads/EELS
python3 --version
bash Start.command
```

Use Python 3.11 or 3.12 on macOS. The launcher creates `.venv`, installs the packages listed in `requirements.txt`, and runs the desktop application. The first installation requires an internet connection.

1. Leave **Simulation** selected and open **Manual**.
2. Click **Arm manual drive**. Hold **W**, release it, then try **S**.
3. Watch the front and rear pulse widths change in opposite directions. Release both keys to return to neutral.
4. Press **Space** to disarm. Confirm the console returns to idle.

Simulation runs the Pico’s command validator locally. It lets you inspect command timing and control logic. The schematic shows what the controller requested. It cannot predict travel, estimate traction, or show whether a gear is jammed.

### Choose the matching software

| Package | Controller and firmware | What changes |
|---|---|---|
| `EELS-1500.zip` | `EELS-2` | Rear neutral 1500 µs, front neutral 1450 µs. Reference build for this guide. |
| `EELS.zip` | `EELS-2` | Both drive neutrals are 1450 µs. This matches an earlier stationary bench test. |
| `robot_demo.py` | Optional desktop controller for `EELS-2` | Executes at most one movement per submission. See [Single-step demo](#single-step-demo). |
| `LARP.zip` | Earlier `LARP-USB-1` | Uses GP0, GP1, and GP2 with different command units. Keep this version separate. |

**Check the neutral values before powering the servos.** Both EELS builds pass the same USB handshake. That handshake cannot detect a calibration mismatch. Keep the desktop copy of `pico/main.py` identical to the one installed on the board.

## System architecture

```mermaid
flowchart TD
    C["USB borescope"] --> V["OpenCV camera capture"]
    V --> UI["Mac console"]
    V --> Q["Qwen3-VL via local Ollama"]
    UI -->|Mission objective| Q
    Q -->|Proposed action| R["Python controller"]
    UI -->|Manual input| R
    R -->|Simulation| S["Local Pico endpoint"]
    R -->|USB serial| P["Raspberry Pi Pico"]
    P -->|Acknowledgment| R
    P -->|50 Hz PWM| B["74AHCT125 buffer"]
    B --> D["Two drive servos"]
    B --> J["Steering servo"]
```

The Mac handles video, keyboard input, inference, and command selection. The Pico receives short commands and generates the servo signals. It can expire a movement even if the desktop application stops responding. The camera connects directly to the Mac.

| File | Responsibility |
|---|---|
| `Start.command` | Creates the Python environment and launches the console |
| `main.py` | PySide6 interface, camera selection, key handling, actuator settings, and activity log |
| `robot.py` | OpenCV capture, model requests, decision checks, USB sessions, and manual control |
| `pico/main.py` | MicroPython firmware, command validation, watchdog, and PWM output |
| `requirements.txt` | PySide6 Essentials, headless OpenCV, and pySerial |
| `test_console.py` | Offscreen interface tests, firmware checks, and scripted vision tests |

Keep the folder structure intact. The desktop application imports the same endpoint and calibration constants used by the Pico.

## Mechanics

Each drive servo turns a small pinion inside a cylindrical shell. The pinion engages an internal ring gear, and bearings support the rotating shell around a central spine. The spine carries the servo mounts and provides a passage for wiring. The steering servo changes the relative angle of the two modules.

### Design dimensions

These are nominal CAD values for the prototype. Check the printed parts and bearing fits before assembly.

| Feature | Design value |
|---|---|
| Shell length | 80 mm per module |
| Barrel diameter / outside diameter over threads | 64 mm / 80 mm |
| Helical pitch | 40 mm, opposite handedness front and rear |
| Internal ring gear | 54 teeth, module 1, 20° pressure angle |
| Drive pinion | 18 teeth, module 1, 20° pressure angle |
| Gear face width | 6 mm |
| Bearings | Four 6001-2RS bearings, 12 × 28 × 8 mm |
| Spine at bearing seat / nominal bore | 12 mm / 8 mm |

The 54-tooth ring and 18-tooth pinion give a **3:1 reduction**. With the spine held stationary, three pinion revolutions turn the shell once. Ideal output torque triples before friction and other losses. The helical pitch alone cannot predict distance traveled on carpet because the tread can slip.

### Why the body rolls

The opposite thread directions let counter-rotating shells push in the same axial direction. Their reaction torques can partially cancel. If one shell grips harder than the other, the remaining torque can rotate the spine and camera. Equal command offsets also do not guarantee equal shell speeds.

To diagnose this, put a visible reference mark on each shell and another on the spine. Record a short run from a fixed camera. Compare shell rotation relative to the spine, spine rotation relative to the floor, and forward displacement. Each observation answers a different question about the drivetrain.

## Electronics

| Qty. | Component | Role |
|---|---|---|
| 2 | FEETECH FS90R continuous-rotation servos | Front and rear drive |
| 1 | TowerPro MG92B positional servo | Joint articulation |
| 1 | Raspberry Pi Pico running MicroPython | USB command processing and PWM |
| 1 | 74AHCT125 buffer | Converts Pico logic signals to the servo signal level |
| 1 | 100 nF ceramic capacitor | Local buffer supply decoupling |
| 1 | Regulated external 5 V supply | Servo and buffer power |
| 1 | USB borescope | Forward video to the Mac |
| As needed | Distribution connectors, servo extensions, jumper wires, USB data cable | Power, signals, and tether |

### Signal mapping

The firmware uses **GPIO numbers**. The tuple order is **front, rear, steering**, even though the console usually displays rear first.

| Actuator | Pico GPIO | Physical header pin | EELS-1500 idle output |
|---|---|---|---|
| Front FS90R | GP4 | 6 | 1450 µs |
| Rear FS90R | GP2 | 4 | 1500 µs |
| MG92B steering | GP3 | 5 | Off when disarmed, 1500 µs when enabled and centered |

With power disconnected, trace each GPIO through one enabled buffer channel to the corresponding servo signal. On a 74AHCT125, each channel has an input A, an output Y, and an active-low output enable. Check the package orientation and the exact part marking before wiring.

- Power the Pico over USB. Use the external 5 V distribution rail for the servo positive leads and buffer VCC.
- Join the Pico ground, external supply negative, buffer ground, and all servo grounds. Keep the servo current path off the Pico and logic breadboard.
- Place the 100 nF capacitor across buffer VCC and ground near the chip. Keep external 5 V off Pico GPIO and 3V3.
- Connect the camera separately to the Mac. Leave enough tether slack for the joint to bend without pulling on the camera or gears.

## First drive

### Install the firmware

1. Disconnect servo power. Back up any program already on the Pico.
2. If needed, install the MicroPython firmware for the exact Pico model. Select the Pico MicroPython interpreter in Thonny.
3. Open **`pico/main.py`** from the extracted folder. Save it on the Pico as **`main.py`**. The top-level `main.py` stays on the Mac.
4. Close Thonny and any serial monitor. Reconnect Pico USB so the firmware starts.
5. Launch the console, select **USB Pico**, and leave steering **Off**. Support both shells clear of the surface. Arm manual drive and check the connection log before applying servo power.

> **Space requests a software stop.** Keep the external power disconnect within reach. If a shell creeps at idle, a motor buzzes without turning, or the joint binds, remove servo power. Disconnect servo power before unplugging the Pico.

### Calibrate one actuator at a time

Start with a small drive offset. Disarm before changing the actuator or direction settings.

1. **Neutral.** Confirm that both shells remain stationary while idle. If either creeps, recheck the corresponding entry in `NEUTRAL_US`. Update the firmware and desktop copy together, restart both, and repeat the check.
2. **Rear only.** Tap W and S. Record the direction from the camera end of the robot.
3. **Front only.** Repeat from the same viewpoint. Check that each shell moves independently.
4. **Both screws.** On a clear, level surface, tap W. If the robot travels backward, invert both signs. If it rolls in place, recheck the individual directions and try another sign pair. Verify S reverses the observed travel.
5. **Steering only.** Proceed only with a secure mount and freely moving linkage. Select **Left increases** and a small steering offset. Arming with steering enabled commands center immediately. Test A and D. Select **Left decreases** if the bend is reversed.

The console resets its direction settings on launch. Record the combination that works on the physical build.

### Manual controls

| Input | Behavior |
|---|---|
| W / S | Drive the selected screw or screws in opposite travel directions |
| A / D | Bend left or right when steering is enabled |
| W + A / W + D | Drive while bending with both screws selected |
| Release keys | Return drive to neutral and enabled steering to center |
| Space or Emergency stop | Request disarm. GP3 pulses turn off, so the joint may remain bent. |

The sliders set **pulse-width offsets in microseconds**. They do not report RPM or joint angle. For the default EELS-1500 pair, **Rear + / Front −**, the 100 µs drive offset gives these requests.

| Input | GP2 rear | GP4 front | GP3 with steering off |
|---|---:|---:|---|
| Idle | 1500 µs | 1450 µs | Off |
| W | 1600 µs | 1350 µs | Off |
| S | 1400 µs | 1550 µs | Off |

## Vision

### Set up local inference

Install and open [Ollama for macOS](https://ollama.com/download/mac). Download the model once.

```bash
ollama pull qwen3-vl:4b-instruct
ollama list
```

The controller sends an image and objective to `http://127.0.0.1:11434/api/chat`. No hosted API key is required. The controller resizes frames to at most 640 pixels wide and JPEG-encodes the selected frame for each decision.

1. Select **Simulation** and a camera number. Allow camera access in macOS. Cover the borescope lens briefly to verify the source. The device may appear as **HD Camera**.
2. Open **Vision** and place a red STOP marker in view. Try the objective below.
3. Click **Start mission**. Inspect the decision and reason. Repeat with the marker removed and the path visible. Check that the model responds to the change.
4. For a physical run, first verify manual travel and a live camera. Select **USB Pico**, check **Camera and drive directions verified**, and start the mission under supervision.

> Move forward one short step at a time while the path is clear. Stop when a red STOP marker is visible. If you cannot tell whether the path is clear, stop.

### How a mission runs

The standard controller observes while stationary. Qwen proposes one of `FORWARD`, `LEFT`, `RIGHT`, or `STOP`, along with a reason, certainty flag, and completion flag. The controller validates the response and checks whether the scene changed during inference. A substantial change triggers another observation.

An accepted movement runs for **240 ms**. The controller then waits for a fresh view before asking again. Left and right combine forward motion with a bend. A turn request with steering disabled ends the mission. Reverse is available manually. A stop can mean either completion or an incomplete mission, so read the status and reason together.

The model sees individual frames. It can miss an obstacle, misread a marker, or receive repeated frames from a frozen camera. It has no depth sensor or wheel odometry. Keep the test area clear and away from edges.

### Single-step demo

The separately supplied `robot_demo.py` changes the Vision tab to **one submission, at most one 240 ms step**. To try it, make a second copy of the extracted EELS folder. In that copy, back up `robot.py`, then copy `robot_demo.py` into its place under the name `robot.py`. Relaunch with `bash Start.command`. The GUI imports `robot.py` by name.

| Prompt | What the demo exercises |
|---|---|
| `Move forward one step.` | Qwen interprets a direct instruction. Blur alone may still permit movement. |
| `If a red marker is visible, stop. Otherwise move forward only if the path is clear.` | Qwen evaluates a visual condition. Repeat with and without the marker. |
| `demo forward` | Operator preset that bypasses Qwen. A fresh frame is still required. |

For a recorded vision demonstration, keep the camera view, prompt, Qwen reply, command acknowledgment, and physical robot visible together. A preset demonstrates the motor command path. A paired test with the same prompt and different scenes provides stronger evidence that the image influenced the decision.

## Testing

Run the bundled tests from the **standard** EELS folder after the first launch.

```bash
.venv/bin/python test_console.py
```

The three tests cover the simulated Pico, scripted vision responses, and the offscreen GUI. They do not run a live model or measure hardware performance.

### Timing and limits

| Check | Standard EELS controller |
|---|---|
| PWM frequency | 50 Hz |
| Maximum drive / steering offset | ±100 µs / ±150 µs |
| Manual pulse without renewal | 180 ms |
| Vision pulse | 240 ms |
| Maximum movement accepted by firmware | 350 ms |
| Arm or move token lifetime | 450 ms |
| Pico communication watchdog | 650 ms |
| Maximum age of the latest camera frame | 0.8 s |
| Decision image age limit | 12 s over USB, 120 s in simulation |
| Mission time budget | 150 s |

A USB acknowledgment means the Pico accepted a request. Confirm physical motion independently. For a repeatable test, mark a start line, use the same tether slack, and record several runs per surface. Measure forward displacement, sideways drift, and body roll over the same number of pulses. For vision trials, record the actual marker state and whether the robot stopped, continued, or timed out.

## Troubleshooting

| Symptom | First check |
|---|---|
| USB connection fails | Close Thonny, verify a data-capable cable, and check that the Pico reports `EELS-2`. |
| Wrong camera opens | Cover the borescope lens and cycle through camera indices. Close other camera applications. |
| Shell turns while idle | Remove servo power and compare the on-board neutral tuple with the desktop copy. |
| Shells spin but the robot rolls | Check the sign pair, spine rotation, tread contact, and tether drag. |
| Servo buzzes without gear motion | Remove power. Inspect mesh, bearing alignment, adhesive interference, and mount rigidity before retrying. |
| Steering does nothing | GP3 defaults to Off. Check the mount before enabling it and testing Steering only. |
| Vision times out on the first request | Confirm Ollama is running and the model is installed. Warm it up in simulation before using USB. |
| Mission stops after one step | Check whether the optional demo controller is installed. In the standard controller, inspect the next decision or timeout in the log. |

For multiple serial devices, list the ports and substitute the actual device name. A still image can also be used for a simulation-only vision check.

```bash
.venv/bin/python -m serial.tools.list_ports -v
bash Start.command --usb /dev/cu.usbmodemXXXX
bash Start.command --camera marker.jpg
```

## What comes next

- **Strengthen the steering mount.** Measure joint deflection under load and check that the camera cable stays clear throughout the bend.
- **Measure shell speed and body roll.** Add rotation sensing and an IMU, then test whether independent speed control reduces roll on uneven carpet.
- **Evaluate perception.** Compare marker detection across lighting, focus, and motion blur. Track missed stops separately from unnecessary stops.
- **Measure progress before miniaturizing.** Quantify travel per pulse, steering repeatability, and the effect of tether drag before scaling down the mechanism.

## Project references

- [NASA JPL’s EELS project](https://www.jpl.nasa.gov/robotics-at-jpl/eels/)
- [MicroPython firmware downloads](https://micropython.org/download/)
- [Qwen3-VL 4B Instruct on Ollama](https://ollama.com/library/qwen3-vl:4b-instruct)

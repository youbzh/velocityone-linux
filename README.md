# VelocityOne Linux · 2.4

> **AI-generated project.** ChatGPT generated the driver code, proposed control mappings and documentation. A human tester provided USB captures and tried the driver on physical hardware. Some mappings and recovery procedures remain unverified. Review the code before running it with elevated privileges.

Unofficial Linux userspace driver for Turtle Beach VelocityOne Flight in standard PC mode (10f5:7001) and VelocityOne Rudder (10f5:7012). It reads HID reports and creates three separate virtual joysticks for X-Plane 12 and Microsoft Flight Simulator 2020 under Proton.

| Device | Controls |
| --- | --- |
| V1 Virtual Yoke | Roll, pitch, combined triggers, 20 buttons, POV1 and eight POV2 directions as buttons |
| V1 Virtual Quadrant | Four levers, three push-pull controls, relative trim, ten buttons and four detents |
| V1 Virtual Rudder | Yaw and independent toe brakes |

## Try it on Ubuntu

Connect the quadrant to the yoke and plug the rudder into the PC separately. Select standard PC mode on the yoke. Stop any previous instance before starting this one. Review the script before running it with elevated privileges.

```bash
sudo apt install python3-evdev
python3 velocityone.py --test
sudo modprobe uinput
sudo /usr/bin/python3 -I velocityone.py --virtual
```

Wait for a valid report from each device, then open the simulator. Keep the terminal open. Press Ctrl+C after quitting the simulator to remove the virtual devices and release the physical inputs. No system service is installed.

## Configure the simulator

Bind only the virtual devices. The original devices may still appear in the list. [SEP.csv](SEP.csv) is a French reference for single-engine piston aircraft. It does not change your profiles. Calibrate axes in each simulator and verify their direction on the ground. In X-Plane, reverse the black throttle, blue propeller and red mixture axes if pushing them in reduces their values.

Trim starts at 512 out of 1023. The first wheel reading establishes the reference. Use `--native-pov` for two native hats if supported, or `--no-grab` for diagnosis when exclusive input access is unavailable.

## Known issues and workarounds

These observations come from one Ubuntu setup with VelocityOne Flight firmware 1.4.0, X-Plane 12 running natively and MSFS 2020 running through Proton. Some symptoms occurred with the original physical devices or earlier driver versions. The workarounds below describe what helped on that system.

### Yoke flashes after boot and the quadrant stops responding

**Workaround that worked repeatedly:** stop the driver, unplug the yoke USB cable from the PC, reconnect it after desktop login and restart the driver. Leave the quadrant connected to the yoke. Alternatively, switch the yoke from PC to Legacy 2 and back to standard PC before restarting the driver.

The yoke and rudder produced valid reports while the quadrant remained silent. USB captures showed repeated `-71` errors on interrupt endpoint 3 and the kernel logged repeated full-speed USB resets. The root cause is unknown.

Version 2.4 waits for a valid yoke report before opening the quadrant. If no valid quadrant report arrives within 800 ms, the driver exits to limit repeated resets. This safeguard does not repair the USB connection.

Delaying startup, launching at login or simulator startup, disabling and re-enabling the USB port, reapplying configuration 1 and trying `usbcore.quirks=10f5:7001:g` did not reliably resolve the issue. Moving the devices to separate USB buses helped with an earlier rudder detection error but the yoke could still flash.

### Controls and device detection

| Symptom | What to check |
| --- | --- |
| The first quadrant lever moves in raw USB reports but is missing in Linux joystick tools | On the tested device, the HID descriptor marks the last byte as constant. The driver reads that byte directly and exposes it as quadrant axis X. The SEP mapping uses the black push-pull control for throttle, leaving the lever axis unassigned. |
| MSFS shows only one POV hat | The second hat produced valid raw reports. The driver maps its eight directions to yoke buttons 21–28 by default. Switching to `--native-pov` changes the button layout and may require rebinding. |
| Physical and virtual controllers both appear, or moving an axis clicks menus | Clear physical controller bindings and use the three virtual devices. Exclusive input grabs helped with unwanted selections. Device names may remain visible. Close other programs holding exclusive grabs, including `evtest --grab`. |
| An extra joystick called `mouce-library-fake-mouse` appears | This was associated with RustDesk on the test PC. Leave it unassigned. |
| The physical rudder works in joystick tools but X-Plane ignores it | Check device permissions and whether udev classifies it as an accelerometer. The virtual rudder includes an unused button to help joystick detection. Select its Z axis for yaw and X/Y for toe brakes. Leave the yoke triggers unbound for yaw when using pedals. |
| Device numbers change after reboot or reconnection | The driver discovers HID interfaces dynamically. Avoid hard-coded `hidraw`, `event` and `js` numbers in local scripts. |

### Simulator settings

- **Reversed axes.** MSFS required reversing throttle, mixture and elevator trim on the test setup. X-Plane also showed reversed throttle response. Check all three push-pull controls separately in each simulator before applying inversion. Avoid reversing the same axis twice.
- **Unexpected pitch at the start of a flight.** Earlier versions applied the previous physical trim position. Relative trim now starts centered when the driver starts. Loading a new flight while the driver is running does not reset it. Check the aircraft trim indicator before takeoff.
- **X-Plane loses calibration or assignments after restart.** Back up `Output/preferences` with X-Plane closed. Check the active aircraft profile. On the test system, copying the calibrated `control profiles/User Profile - Joysticks.prf` to `X-Plane Joystick Settings.prf` before launch helped retain settings. Only use this workaround if the source profile is correct. It overwrites the main joystick settings.
- **MSFS has no sound.** The yoke became the default audio output and PipeWire routed the game there. Select the intended speakers or HDMI output and move any existing FlightSimulator.exe streams in the audio mixer. This driver does not change audio routing.

## Testing and reporting issues

The offline test checks report decoding and trim calculations. It cannot verify USB startup, simulator bindings or audio. When reporting an issue, include the Linux kernel version, yoke firmware, simulator, input mode and whether reconnecting after login helps. The optional `bash audit.sh` command lists local paths and devices. Remove usernames, serial numbers and other personal details before sharing output.

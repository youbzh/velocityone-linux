# VelocityOne Linux · 2.4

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

Trim starts at 512 out of 1023. The first wheel reading establishes the reference. Use --native-pov for two native hats if supported, or --no-grab for diagnosis when exclusive input access is unavailable.

## Known USB startup issue

On one Ubuntu setup with firmware 1.4.0, the quadrant sometimes sent no valid reports after boot. Version 2.4 opens the quadrant after receiving a valid yoke report and exits if the quadrant stays silent for 800 ms. If this happens, unplug the yoke from the PC, reconnect it after login and run the driver again.

The offline test checks decoding and trim calculations. Hardware and simulator assignments need separate testing. The optional audit.sh script lists local paths and devices. Remove personal details before sharing its output.

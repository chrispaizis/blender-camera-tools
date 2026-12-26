# Blender Camera Pan and Zoom

A small Blender add-on for interactively panning and zooming the active camera
from the 3D View. Panning adjusts the camera's horizontal and vertical shift;
zooming changes its sensor size while preserving the sensor ratio.

## Requirements

- Blender 3.6 or newer (the minimum version declared by the add-on).
- A scene with an active camera.

## Installation

1. In Blender 3.6, open **Edit > Preferences > Add-ons** and choose **Install**.
   Newer Blender releases may use a different interface for installing legacy
   add-ons.
2. Select [`camera_pan_zoom.py`](camera_pan_zoom.py), install it, and enable
   **Camera Pan and Zoom**.

## Use

1. In the 3D View, switch to the active camera's view.
2. Open the Sidebar with `N`, select the **Camera** tab, and click **Activate**.
3. Use the controls below. Click **Deactivate** or press Enter to finish and
   keep the changes.

| Input | Action |
| --- | --- |
| Left mouse drag | Pan the camera |
| Mouse wheel up/down | Zoom in/out by changing sensor size |
| Enter | Deactivate and keep changes |
| Esc | Cancel and restore the camera values from when this session was activated |

The panel also exposes the camera's horizontal and vertical shift and sensor
width. The sensor height is adjusted along with the width to preserve the
sensor ratio.

## Keep an Object Centered

1. Choose an object in **Center Object**.
2. Click **Start Tracking** to add drivers to the active camera's horizontal and
   vertical shift. The drivers follow the selected object's origin as it or the
   camera moves.
3. Click **Stop Tracking** to remove the drivers and helper object and restore
   the camera shifts saved when tracking started.

Tracking supports perspective and orthographic cameras. While it is active, the
shift and sensor fields and drag-panning are locked; mouse-wheel zoom remains
available. The tracking drivers are stored in the `.blend` file. Existing
drivers on either camera shift must be removed before tracking can be enabled.

The tracking expressions update for mouse-wheel zoom and **Reset to Original**.
If you change the camera lens, sensor fit, or render aspect elsewhere, stop and
restart tracking so the expressions use the new camera settings.

## Reset to Original

Click **Reset to Original** in the panel to restore the camera's shift and
sensor dimensions to the values saved when the add-on was first activated for
that camera. These saved values are stored with the camera data in the `.blend`
file. If tracking is active, this resets the tracked camera's base framing
without disabling tracking.

## Troubleshooting

- **Activate is unavailable:** Make sure the 3D View is in camera view and the
  scene has an active camera.
- **Can't find the controls:** Open the 3D View Sidebar with `N` and select its
  **Camera** tab.

## License

Copyright (C) 2026 Chris Paizis.

This project is licensed under the GNU General Public License, version 3 or
(at your option) any later version. See [LICENSE](LICENSE) for the full license
text.

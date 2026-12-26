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

## Reset to Original

Click **Reset to Original** in the panel to restore the camera's shift and
sensor dimensions to the values saved when the add-on was first activated for
that camera. These saved values are stored with the camera data in the `.blend`
file.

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

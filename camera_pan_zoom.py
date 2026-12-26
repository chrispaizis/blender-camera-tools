"""Interactive pan and sensor-size zoom for the active Blender camera."""

# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Chris Paizis

bl_info = {
    "name": "Camera Pan and Zoom",
    "author": "Chris Paizis",
    "version": (1, 0, 0),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar > Camera",
    "description": "Pan the camera with mouse dragging and zoom by changing sensor size",
    "category": "3D View",
}

import bpy


_active_pan_zoom_operator = None

ORIGINAL_VALUE_KEYS = {
    "shift_x": "original_shift_x",
    "shift_y": "original_shift_y",
    "sensor_width": "original_sensor_width",
    "sensor_height": "original_sensor_height",
}
LEGACY_ORIGINAL_VALUE_KEYS = {
    attribute: f"_camera_pan_zoom_{key}"
    for attribute, key in ORIGINAL_VALUE_KEYS.items()
}


def has_original_values(camera_data):
    return all(
        key in camera_data or LEGACY_ORIGINAL_VALUE_KEYS[attribute] in camera_data
        for attribute, key in ORIGINAL_VALUE_KEYS.items()
    )


def store_original_values(camera_data):
    for attribute, key in ORIGINAL_VALUE_KEYS.items():
        legacy_key = LEGACY_ORIGINAL_VALUE_KEYS[attribute]
        if key not in camera_data:
            if legacy_key in camera_data:
                camera_data[key] = camera_data[legacy_key]
            else:
                camera_data[key] = getattr(camera_data, attribute)
        if legacy_key in camera_data:
            del camera_data[legacy_key]


class VIEW3D_OT_camera_pan_zoom(bpy.types.Operator):
    """Drag to pan; use the wheel to zoom the camera."""

    bl_idname = "view3d.camera_pan_zoom"
    bl_label = "Activate Camera Pan/Zoom"
    bl_options = {"REGISTER"}

    _camera_data = None
    _area = None
    _view_region = None
    _panning = False
    _last_mouse = (0, 0)
    _initial_values = None
    _deactivate_requested = False

    @classmethod
    def poll(cls, context):
        if _active_pan_zoom_operator is not None:
            return context.area is not None and context.area.type == "VIEW_3D"
        return (
            context.area is not None
            and context.area.type == "VIEW_3D"
            and context.area.spaces.active.region_3d.view_perspective == "CAMERA"
            and context.scene.camera is not None
        )

    def invoke(self, context, event):
        global _active_pan_zoom_operator

        if _active_pan_zoom_operator is not None:
            _active_pan_zoom_operator._deactivate_requested = True
            _active_pan_zoom_operator._area.tag_redraw()
            return {"FINISHED"}

        self._camera_data = context.scene.camera.data
        store_original_values(self._camera_data)
        self._area = context.area
        self._view_region = next(
            region for region in context.area.regions if region.type == "WINDOW"
        )
        self._panning = False
        self._deactivate_requested = False
        self._initial_values = (
            self._camera_data.shift_x,
            self._camera_data.shift_y,
            self._camera_data.sensor_width,
            self._camera_data.sensor_height,
        )
        context.window_manager.modal_handler_add(self)
        _active_pan_zoom_operator = self
        self._area.tag_redraw()
        self.report(
            {"INFO"},
            "Drag with left mouse to pan, scroll to zoom, Enter to deactivate",
        )
        return {"RUNNING_MODAL"}

    def _finish(self):
        global _active_pan_zoom_operator
        if _active_pan_zoom_operator is self:
            _active_pan_zoom_operator = None
        self._area.tag_redraw()

    def modal(self, context, event):
        if self._deactivate_requested:
            self._finish()
            return {"FINISHED"}

        if event.type == "ESC":
            (
                self._camera_data.shift_x,
                self._camera_data.shift_y,
                self._camera_data.sensor_width,
                self._camera_data.sensor_height,
            ) = self._initial_values
            self._finish()
            return {"CANCELLED"}

        if event.type in {"RET", "NUMPAD_ENTER"}:
            self._finish()
            return {"FINISHED"}

        if event.type == "LEFTMOUSE":
            if context.region is None or context.region.type != "WINDOW":
                if event.value == "RELEASE":
                    self._panning = False
                return {"PASS_THROUGH"}
            if event.value == "PRESS":
                self._panning = True
                self._last_mouse = (event.mouse_x, event.mouse_y)
            elif event.value == "RELEASE":
                self._panning = False
            return {"RUNNING_MODAL"}

        if event.type == "MOUSEMOVE" and self._panning:
            region = self._view_region
            if region.width > 0 and region.height > 0:
                mouse_x = event.mouse_x
                mouse_y = event.mouse_y
                delta_x = mouse_x - self._last_mouse[0]
                delta_y = mouse_y - self._last_mouse[1]
                self._camera_data.shift_x -= delta_x / region.width
                self._camera_data.shift_y -= delta_y / region.height
                self._last_mouse = (mouse_x, mouse_y)
                self._area.tag_redraw()
            return {"RUNNING_MODAL"}

        if event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE"}:
            factor = 0.9 if event.type == "WHEELUPMOUSE" else 1.1
            scale = max(
                max(
                    1.0 / self._camera_data.sensor_width,
                    1.0 / self._camera_data.sensor_height,
                ),
                min(
                    factor,
                    min(
                        1000.0 / self._camera_data.sensor_width,
                        1000.0 / self._camera_data.sensor_height,
                    ),
                ),
            )
            self._camera_data.sensor_width *= scale
            self._camera_data.sensor_height *= scale
            self._area.tag_redraw()
            return {"RUNNING_MODAL"}

        return {"PASS_THROUGH"}


class VIEW3D_OT_camera_pan_zoom_reset(bpy.types.Operator):
    """Restore the camera values saved when pan/zoom was first started."""

    bl_idname = "view3d.camera_pan_zoom_reset"
    bl_label = "Reset to Original"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return (
            context.scene.camera is not None
            and has_original_values(context.scene.camera.data)
        )

    def execute(self, context):
        camera_data = context.scene.camera.data
        for attribute, key in ORIGINAL_VALUE_KEYS.items():
            setattr(camera_data, attribute, camera_data[key])
        if context.area is not None:
            context.area.tag_redraw()
        return {"FINISHED"}


class VIEW3D_PT_camera_pan_zoom(bpy.types.Panel):
    bl_label = "Camera Pan/Zoom"
    bl_idname = "VIEW3D_PT_camera_pan_zoom"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Camera"

    @classmethod
    def poll(cls, context):
        return (
            context.area is not None
            and context.area.type == "VIEW_3D"
            and (
                context.scene.camera is not None
                or _active_pan_zoom_operator is not None
            )
        )

    def draw(self, context):
        layout = self.layout
        camera = context.scene.camera.data if context.scene.camera else None

        layout.operator(
            VIEW3D_OT_camera_pan_zoom.bl_idname,
            text="Deactivate" if _active_pan_zoom_operator else "Activate",
            icon="PAUSE" if _active_pan_zoom_operator else "VIEW_CAMERA",
        )
        if camera is None:
            return

        help_column = layout.column(align=True)
        help_column.label(text="Drag to pan, wheel to zoom")
        help_column.label(text="Enter to deactivate, Esc to reset")
        layout.operator(
            VIEW3D_OT_camera_pan_zoom_reset.bl_idname,
            icon="FILE_REFRESH",
        )

        column = layout.column(align=True)
        column.prop(camera, "shift_x", text="Horizontal Shift")
        column.prop(camera, "shift_y", text="Vertical Shift")

        column = layout.column(align=True)
        column.prop(camera, "sensor_width", text="Sensor Width")
        column.label(text="Zoom preserves sensor ratio")


classes = (
    VIEW3D_OT_camera_pan_zoom,
    VIEW3D_OT_camera_pan_zoom_reset,
    VIEW3D_PT_camera_pan_zoom,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()

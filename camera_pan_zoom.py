"""Interactive pan and sensor-size zoom for the active Blender camera."""

# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Chris Paizis

bl_info = {
    "name": "Camera Pan and Zoom",
    "author": "Chris Paizis",
    "version": (1, 1, 0),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar > Camera",
    "description": "Pan and zoom the camera or keep an object centered in frame",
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
TRACKING_ACTIVE_KEY = "_camera_pan_zoom_tracking_active"
TRACKING_BASE_SHIFT_KEYS = {
    "shift_x": "_camera_pan_zoom_tracking_base_shift_x",
    "shift_y": "_camera_pan_zoom_tracking_base_shift_y",
}
TRACKING_HELPER_KEY = "_camera_pan_zoom_tracking_helper"
TRACKING_EXPRESSION_KEYS = {
    "x": "_camera_pan_zoom_tracking_expression_x",
    "y": "_camera_pan_zoom_tracking_expression_y",
}
TRACKING_SENSOR_PROPERTY_KEY = "_camera_pan_zoom_tracking_sensor_property"
TRACKING_CAMERA_TYPE_KEY = "_camera_pan_zoom_tracking_camera_type"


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


def find_driver(camera_data, data_path):
    animation_data = camera_data.animation_data
    if animation_data is None:
        return None
    return next(
        (
            fcurve
            for fcurve in animation_data.drivers
            if fcurve.data_path == data_path and fcurve.array_index == 0
        ),
        None,
    )


def tracking_expression(axis, base_shift, projection_scale, perspective):
    target_variable = f"cpz_target_{axis}"
    base_value = format(base_shift, ".17g")
    scale_value = format(projection_scale, ".17g")
    # Drivers on camera data cannot safely read other camera-data properties.
    if perspective:
        return (
            f"{base_value} + ({target_variable} * {scale_value} / "
            "(-cpz_target_z) "
            "if cpz_target_z < -0.000001 else 0.0)"
        )
    return f"{base_value} + {target_variable} * {scale_value}"


def is_tracking_driver(camera_data, fcurve, axis):
    if fcurve is None or fcurve.driver.type != "SCRIPTED":
        return False
    expected_expression = camera_data.get(TRACKING_EXPRESSION_KEYS[axis])
    return (
        expected_expression is not None
        and fcurve.driver.expression == expected_expression
        and any(
            variable.name == f"cpz_target_{axis}"
            for variable in fcurve.driver.variables
        )
    )


def is_tracking_active(camera_data):
    return bool(camera_data.get(TRACKING_ACTIVE_KEY)) and all(
        is_tracking_driver(
            camera_data,
            find_driver(camera_data, f"shift_{axis}"),
            axis,
        )
        for axis in ("x", "y")
    )


def get_tracking_helper(camera_data):
    fcurve = find_driver(camera_data, "shift_x")
    if fcurve is None:
        return None
    for variable in fcurve.driver.variables:
        if variable.name == "cpz_target_x":
            helper = variable.targets[0].id
            if isinstance(helper, bpy.types.Object):
                return helper
    return None


def add_transform_variable(driver, name, helper, transform_type):
    variable = driver.variables.new()
    variable.name = name
    variable.type = "TRANSFORMS"
    target = variable.targets[0]
    target.id = helper
    target.transform_type = transform_type
    target.transform_space = "LOCAL_SPACE"


def add_tracking_driver(
    camera_data,
    axis,
    helper,
    base_shift,
    projection_scale,
    perspective,
):
    shift_property = f"shift_{axis}"
    fcurve = camera_data.driver_add(shift_property)
    driver = fcurve.driver
    driver.type = "SCRIPTED"
    add_transform_variable(driver, f"cpz_target_{axis}", helper, f"LOC_{axis.upper()}")
    if perspective:
        add_transform_variable(driver, "cpz_target_z", helper, "LOC_Z")
    expression = tracking_expression(
        axis,
        base_shift,
        projection_scale,
        perspective,
    )
    driver.expression = expression
    camera_data[TRACKING_EXPRESSION_KEYS[axis]] = expression


def update_tracking_drivers(camera_data):
    perspective = camera_data[TRACKING_CAMERA_TYPE_KEY] == "PERSP"
    if perspective:
        sensor_property = camera_data[TRACKING_SENSOR_PROPERTY_KEY]
        projection_scale = camera_data.lens / getattr(camera_data, sensor_property)
    else:
        projection_scale = 1.0 / camera_data.ortho_scale

    for axis in ("x", "y"):
        shift_property = f"shift_{axis}"
        expression = tracking_expression(
            axis,
            camera_data[TRACKING_BASE_SHIFT_KEYS[shift_property]],
            projection_scale,
            perspective,
        )
        fcurve = find_driver(camera_data, shift_property)
        fcurve.driver.expression = expression
        camera_data[TRACKING_EXPRESSION_KEYS[axis]] = expression


def enable_tracking(context, camera_object, camera_data, target_object):
    sensor_fit = camera_data.sensor_fit
    if sensor_fit == "AUTO":
        render = context.scene.render
        frame_aspect = (
            render.resolution_y
            * render.pixel_aspect_y
            / (render.resolution_x * render.pixel_aspect_x)
        )
        sensor_fit = "VERTICAL" if frame_aspect > 1.0 else "HORIZONTAL"
    sensor_property = (
        "sensor_height" if sensor_fit == "VERTICAL" else "sensor_width"
    )
    perspective = camera_data.type == "PERSP"
    projection_scale = (
        camera_data.lens / getattr(camera_data, sensor_property)
        if perspective
        else 1.0 / camera_data.ortho_scale
    )

    for shift_property in TRACKING_BASE_SHIFT_KEYS:
        camera_data[TRACKING_BASE_SHIFT_KEYS[shift_property]] = getattr(
            camera_data, shift_property
        )
    camera_data[TRACKING_SENSOR_PROPERTY_KEY] = sensor_property
    camera_data[TRACKING_CAMERA_TYPE_KEY] = camera_data.type

    helper = None
    added_drivers = []
    complete = False
    try:
        helper = bpy.data.objects.new(
            f"{camera_object.name}_CameraPanZoomTarget",
            None,
        )
        helper[TRACKING_HELPER_KEY] = True
        context.collection.objects.link(helper)
        helper.parent = camera_object
        helper.hide_render = True
        helper.hide_select = True
        helper.hide_set(True)
        helper.empty_display_type = "PLAIN_AXES"
        helper.empty_display_size = 0.1

        constraint = helper.constraints.new("COPY_LOCATION")
        constraint.name = "Camera Pan/Zoom Target"
        constraint.target = target_object
        constraint.owner_space = "WORLD"
        constraint.target_space = "WORLD"

        context.view_layer.update()

        for axis in ("x", "y"):
            added_drivers.append(f"shift_{axis}")
            add_tracking_driver(
                camera_data,
                axis,
                helper,
                camera_data[TRACKING_BASE_SHIFT_KEYS[f"shift_{axis}"]],
                projection_scale,
                perspective,
            )

        camera_data[TRACKING_ACTIVE_KEY] = True
        complete = True
    finally:
        if not complete:
            for data_path in added_drivers:
                if find_driver(camera_data, data_path) is not None:
                    camera_data.driver_remove(data_path)
            for key in TRACKING_BASE_SHIFT_KEYS.values():
                if key in camera_data:
                    del camera_data[key]
            for key in TRACKING_EXPRESSION_KEYS.values():
                if key in camera_data:
                    del camera_data[key]
            for key in (TRACKING_SENSOR_PROPERTY_KEY, TRACKING_CAMERA_TYPE_KEY):
                if key in camera_data:
                    del camera_data[key]
            if helper is not None:
                bpy.data.objects.remove(helper, do_unlink=True)


def disable_tracking(camera_data):
    drivers = {
        axis: find_driver(camera_data, f"shift_{axis}")
        for axis in ("x", "y")
    }
    if not all(
        is_tracking_driver(camera_data, drivers[axis], axis)
        for axis in ("x", "y")
    ):
        raise RuntimeError("Camera tracking drivers are missing or were modified")

    helper = get_tracking_helper(camera_data)
    if helper is None or not helper.get(TRACKING_HELPER_KEY):
        raise RuntimeError("Camera tracking helper object is missing")

    base_shifts = {
        shift_property: camera_data[key]
        for shift_property, key in TRACKING_BASE_SHIFT_KEYS.items()
    }
    for shift_property in TRACKING_BASE_SHIFT_KEYS:
        camera_data.driver_remove(shift_property)
        setattr(camera_data, shift_property, base_shifts[shift_property])
    for key in TRACKING_BASE_SHIFT_KEYS.values():
        del camera_data[key]
    for key in TRACKING_EXPRESSION_KEYS.values():
        del camera_data[key]
    del camera_data[TRACKING_SENSOR_PROPERTY_KEY]
    del camera_data[TRACKING_CAMERA_TYPE_KEY]
    del camera_data[TRACKING_ACTIVE_KEY]
    bpy.data.objects.remove(helper, do_unlink=True)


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
            "Drag to pan, scroll to zoom, Enter to deactivate",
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
            tracking_active = is_tracking_active(self._camera_data)
            if not tracking_active:
                self._camera_data.shift_x = self._initial_values[0]
                self._camera_data.shift_y = self._initial_values[1]
            self._camera_data.sensor_width = self._initial_values[2]
            self._camera_data.sensor_height = self._initial_values[3]
            if tracking_active:
                update_tracking_drivers(self._camera_data)
            self._finish()
            return {"CANCELLED"}

        if event.type in {"RET", "NUMPAD_ENTER"}:
            self._finish()
            return {"FINISHED"}

        if event.type == "LEFTMOUSE":
            if is_tracking_active(self._camera_data):
                self._panning = False
                return {"PASS_THROUGH"}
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
            if is_tracking_active(self._camera_data):
                self._panning = False
                return {"PASS_THROUGH"}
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
            if is_tracking_active(self._camera_data):
                update_tracking_drivers(self._camera_data)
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
        tracking_active = is_tracking_active(camera_data)
        for attribute, key in ORIGINAL_VALUE_KEYS.items():
            if attribute in TRACKING_BASE_SHIFT_KEYS and tracking_active:
                camera_data[TRACKING_BASE_SHIFT_KEYS[attribute]] = camera_data[key]
            else:
                setattr(camera_data, attribute, camera_data[key])
        if tracking_active:
            update_tracking_drivers(camera_data)
        if context.area is not None:
            context.area.tag_redraw()
        return {"FINISHED"}


class VIEW3D_OT_camera_pan_zoom_tracking(bpy.types.Operator):
    """Drive the camera shifts to center the selected object's origin."""

    bl_idname = "view3d.camera_pan_zoom_tracking"
    bl_label = "Track Object"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.scene is not None and context.scene.camera is not None

    def execute(self, context):
        camera_object = context.scene.camera
        camera_data = camera_object.data

        if camera_data.get(TRACKING_ACTIVE_KEY):
            if not is_tracking_active(camera_data):
                self.report(
                    {"ERROR"},
                    "Tracking drivers are missing or were modified",
                )
                return {"CANCELLED"}
            try:
                disable_tracking(camera_data)
            except RuntimeError as error:
                self.report({"ERROR"}, str(error))
                return {"CANCELLED"}
            self.report({"INFO"}, "Object tracking disabled")
            return {"FINISHED"}

        target_object = camera_data.camera_pan_zoom_target
        if target_object is None:
            self.report({"ERROR"}, "Select an object to track first")
            return {"CANCELLED"}
        if target_object == camera_object:
            self.report({"ERROR"}, "The active camera cannot track itself")
            return {"CANCELLED"}
        if target_object.name not in context.scene.objects:
            self.report({"ERROR"}, "The target object must be in the active scene")
            return {"CANCELLED"}
        if camera_data.type not in {"PERSP", "ORTHO"}:
            self.report(
                {"ERROR"},
                "Object tracking supports perspective and orthographic cameras",
            )
            return {"CANCELLED"}
        if camera_object.library is not None or camera_data.library is not None:
            self.report({"ERROR"}, "The active camera must be editable")
            return {"CANCELLED"}
        if any(
            find_driver(camera_data, f"shift_{axis}") is not None
            for axis in ("x", "y")
        ):
            self.report(
                {"ERROR"},
                "Remove existing camera shift drivers before enabling tracking",
            )
            return {"CANCELLED"}

        store_original_values(camera_data)
        enable_tracking(context, camera_object, camera_data, target_object)
        self.report({"INFO"}, f"Tracking {target_object.name}")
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

        tracking_active = is_tracking_active(camera)
        target_row = layout.row()
        target_row.enabled = not tracking_active
        target_row.prop(camera, "camera_pan_zoom_target", text="Center Object")
        layout.operator(
            VIEW3D_OT_camera_pan_zoom_tracking.bl_idname,
            text="Stop Tracking" if tracking_active else "Start Tracking",
        )

        help_column = layout.column(align=True)
        help_column.label(
            text="Tracking enabled; drag-pan is locked"
            if tracking_active
            else "Drag to pan, wheel to zoom"
        )
        help_column.label(text="Enter to deactivate, Esc to reset")
        layout.operator(
            VIEW3D_OT_camera_pan_zoom_reset.bl_idname,
            icon="FILE_REFRESH",
        )

        column = layout.column(align=True)
        column.enabled = not tracking_active
        column.prop(camera, "shift_x", text="Horizontal Shift")
        column.prop(camera, "shift_y", text="Vertical Shift")

        column = layout.column(align=True)
        column.enabled = not tracking_active
        column.prop(camera, "sensor_width", text="Sensor Width")
        column.label(text="Zoom preserves sensor ratio")


classes = (
    VIEW3D_OT_camera_pan_zoom,
    VIEW3D_OT_camera_pan_zoom_reset,
    VIEW3D_OT_camera_pan_zoom_tracking,
    VIEW3D_PT_camera_pan_zoom,
)


def register():
    bpy.types.Camera.camera_pan_zoom_target = bpy.props.PointerProperty(
        name="Center Object",
        description="Object whose origin should remain centered in the camera frame",
        type=bpy.types.Object,
    )
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    del bpy.types.Camera.camera_pan_zoom_target


if __name__ == "__main__":
    register()

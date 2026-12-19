"""Candidate C correction for disposable V4.4 hybrid builds."""
import bpy


def apply_absolute_adapter(context, source, control):
    """Upgrade the existing hybrid layout; discard build on any exception."""
    root = source.pose.bones["root"]
    assert not root.constraints and root.parent is None
    assert len(source.data.bones) == 163 and len(control.data.bones) == 594

    def update():
        control.update_tag()
        source.update_tag()
        context.view_layer.update()

    def world(rig, name):
        return (rig.matrix_world @ rig.pose.bones[name].matrix).copy()

    def calibrated(owner, target_name):
        c = owner.constraints.new("CHILD_OF")
        c.influence = 0
        c.target = control
        c.subtarget = target_name
        c.owner_space = c.target_space = "WORLD"
        c.inverse_matrix = world(control, target_name).inverted()
        c.influence = 1
        update()
        return c

    for name in ("eye.L", "eye.R"):
        eye = source.pose.bones[name]
        assert sorted(c.type for c in eye.constraints if not c.mute) == ["CHILD_OF", "COPY_LOCATION"]
        assert all(c.target == control and c.subtarget == "QR-" + name for c in eye.constraints)
    calibrated(root, "root").name = "FIGDEN Calibrated Root"
    helpers = []
    # Reproduce candidate B's rest calibration before replacing eye stacks.
    for name in ("eye.L", "eye.R"):
        for c in source.pose.bones[name].constraints:
            c.mute = c.type == "CHILD_OF"
    update()
    for name in ("eye.L", "eye.R"):
        eye = source.pose.bones[name]
        rest = world(source, name)
        for c in eye.constraints:
            c.mute = True
        helper = bpy.data.objects.new("FIGDEN_Absolute_" + name, None)
        context.scene.collection.objects.link(helper)
        helpers.append(helper)
        helper.empty_display_size = .005
        helper.hide_render = True
        helper.matrix_world = rest
        update()
        calibrated(helper, "QR-" + name)
        assert max(abs(helper.matrix_world[r][c]-rest[r][c]) for r in range(4) for c in range(4)) <= 1e-5
        c = eye.constraints.new("COPY_TRANSFORMS")
        c.name = "FIGDEN Absolute Eye"
        c.target = helper
        c.owner_space = c.target_space = "WORLD"
        c.mix_mode = "REPLACE"
        c.influence = 1
        update()
    return helpers

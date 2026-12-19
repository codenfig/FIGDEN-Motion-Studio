"""Read-only structural diagnostics for the pinned V4.6 character."""
def validate_anatomical(scene, rig, mesh=None):
    control=scene.objects.get(scene.get("FIGDEN_CONTROL_RIG",""))
    source=scene.objects.get("Human.rig")
    human=scene.objects.get("Human")
    def require(condition,message):
        if not condition:
            raise ValueError(message)
    require(scene.get("FIGDEN_VERSION")=="4.6","Expected V4.6 anatomical scene")
    require(control and source and control!=source and rig in (control,source),"Missing anatomical rig pair")
    require(control.type==source.type=="ARMATURE","Invalid rig types")
    require(len(control.data.bones)==594 and len(source.data.bones)==163,"Unexpected skeleton size")
    require(control.animation_data and len(control.animation_data.drivers)==74,"Expected 74 native drivers")
    require(human and human.type=="MESH" and mesh in (None,human),"Select anatomical Human mesh")
    require(len(human.data.vertices)==19158 and human.data.shape_keys and len(human.data.shape_keys.key_blocks)==5,"Unexpected mesh or shape keys")
    require(any(m.type=="ARMATURE" and m.object==source and m.show_viewport for m in human.modifiers),"Missing enabled native armature modifier")
    def link(owner,kind,target,bone):
        return any(c.type==kind and not c.mute and c.influence>0.999 and c.target==target and c.subtarget==bone and c.owner_space==c.target_space=="WORLD" for c in owner.constraints)
    require(link(source.pose.bones["root"],"CHILD_OF",control,"root"),"Missing calibrated root link")
    for name in ("eye.L","eye.R"):
        helper=scene.objects.get("FIGDEN_Absolute_"+name)
        require(helper and link(source.pose.bones[name],"COPY_TRANSFORMS",helper,"") and link(helper,"CHILD_OF",control,"QR-"+name),"Missing calibrated eye link: "+name)
    deform={b.name for b in source.data.bones if b.use_deform}
    indices={g.index for g in human.vertex_groups if g.name in deform}
    weighted=sum(any(g.group in indices and g.weight>0 for g in v.groups) for v in human.data.vertices)
    require(weighted>0,"No native deform weights")
    return f"Anatomical structure: control=594; source=163; drivers=74; modifier=True; weighted {weighted}/19158; shape keys=5"

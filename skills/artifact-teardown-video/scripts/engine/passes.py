"""在与主画面相同的 Cycles 采样中记录漫射、反射与透射。"""
import bpy

layer=bpy.context.scene.view_layers[0]
for kind in ("diffuse","glossy","transmission"):
    for component in ("direct","indirect","color"):
        setattr(layer,"use_pass_"+kind+"_"+component,True)
layer.use_pass_emit=True

WEB_DIRECTORY = "js"

from .nodes import CableManVideoCombine, CableManWanSampler, CableManWanSamplerTest, CablemanPreview, CablemanSave

NODE_CLASS_MAPPINGS = {
    "CableManSave": CablemanSave,
    "CableManPreview": CablemanPreview,
    "CableManVideoCombine": CableManVideoCombine,
    "CableManWanSamplerTest": CableManWanSamplerTest,
    "CableManWanSampler": CableManWanSampler,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "CableManSave": "➿CableMan Save",
    "CableManPreview": "➿CableMan Preview",
    "CableManVideoCombine": "➿CableMan Video Combine",
    "CableManWanSamplerTest": "➿CableMan WAN Sampler Test",
    "CableManWanSampler": "➿CableMan WAN Sampler",
}

__all__ = [
    "WEB_DIRECTORY",
    "NODE_CLASS_MAPPINGS",
    "NODE_DISPLAY_NAME_MAPPINGS",
]

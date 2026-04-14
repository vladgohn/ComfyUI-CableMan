import json
import os
from datetime import datetime

import folder_paths
import numpy as np
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from args import args


class WireSaveImage:
    def __init__(self):
        self.output_dir = folder_paths.get_output_directory()
        self.type = "output"
        self.compress_level = 4

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "samples": ("LATENT", {"tooltip": "Latent samples to decode and save."}),
                "wire": ("VAE", {"tooltip": "WIRE/VAE decoder used to turn latents into images."}),
                "fileName": (
                    "STRING",
                    {
                        "default": "Render",
                        "tooltip": "User prefix for the saved file. The node appends date and time automatically.",
                    },
                ),
            },
            "hidden": {
                "prompt": "PROMPT",
                "extra_pnginfo": "EXTRA_PNGINFO",
            },
        }

    RETURN_TYPES = ()
    FUNCTION = "save"
    OUTPUT_NODE = True

    CATEGORY = "CableMan/Output"
    DESCRIPTION = "Decodes LATENT with WIRE/VAE internally and saves the result without a separate decode node."

    def save(self, samples, wire, fileName="Render", prompt=None, extra_pnginfo=None):
        latent = samples["samples"]
        if getattr(latent, "is_nested", False):
            latent = latent.unbind()[0]

        images = wire.decode(latent)
        if len(images.shape) == 5:
            images = images.reshape(-1, images.shape[-3], images.shape[-2], images.shape[-1])

        prefix = (fileName or "").strip() or "Render"
        timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
        save_name = f"{prefix}_{timestamp}"

        full_output_folder, filename, counter, subfolder, _ = folder_paths.get_save_image_path(
            save_name,
            self.output_dir,
            images[0].shape[1],
            images[0].shape[0],
        )

        results = []
        for batch_number, image in enumerate(images):
            i = 255.0 * image.cpu().numpy()
            img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))

            metadata = None
            if not args.disable_metadata:
                metadata = PngInfo()
                if prompt is not None:
                    metadata.add_text("prompt", json.dumps(prompt))
                if extra_pnginfo is not None:
                    for key, value in extra_pnginfo.items():
                        metadata.add_text(key, json.dumps(value))

            filename_with_batch_num = filename.replace("%batch_num%", str(batch_number))
            file = f"{filename_with_batch_num}_{counter:05}_.png"
            img.save(
                os.path.join(full_output_folder, file),
                pnginfo=metadata,
                compress_level=self.compress_level,
            )
            results.append(
                {
                    "filename": file,
                    "subfolder": subfolder,
                    "type": self.type,
                }
            )
            counter += 1

        return {"ui": {"images": results}}


NODE_CLASS_MAPPINGS = {
    "CableManSaveImage": WireSaveImage,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "CableManSaveImage": "Cableman Save",
}

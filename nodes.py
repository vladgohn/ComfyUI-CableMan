import importlib
import sys
import gc
from pathlib import Path
from datetime import datetime

import comfy.samplers
import comfy.model_management as mm
from comfy_extras import nodes_wan as comfy_wan_nodes

comfy_nodes = importlib.import_module("nodes")
_VHS_NODES_MODULE = None


def get_vhs_nodes_module():
    global _VHS_NODES_MODULE
    if _VHS_NODES_MODULE is None:
        vhs_root = Path(__file__).resolve().parent.parent / "comfyui-videohelpersuite"
        vhs_root_str = str(vhs_root)
        if vhs_root_str not in sys.path:
            sys.path.insert(0, vhs_root_str)
        _VHS_NODES_MODULE = importlib.import_module("videohelpersuite.nodes")
    return _VHS_NODES_MODULE


class CablemanSave:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "samples": ("LATENT", {"tooltip": "Latent samples to decode and save."}),
                "VAE": ("VAE", {"tooltip": "VAE decoder used to turn latents into images."}),
                "fileName": (
                    "STRING",
                    {
                        "default": "Render",
                        "tooltip": "User prefix. The node appends date and time automatically.",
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

    def save(self, samples, VAE, fileName="Render", prompt=None, extra_pnginfo=None):
        latent = samples["samples"]
        if getattr(latent, "is_nested", False):
            latent = latent.unbind()[0]

        images = VAE.decode(latent)
        if len(images.shape) == 5:
            images = images.reshape(-1, images.shape[-3], images.shape[-2], images.shape[-1])

        prefix = (fileName or "").strip() or "Render"
        timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
        save_name = f"{prefix}_{timestamp}"
        saver = comfy_nodes.SaveImage()
        return saver.save_images(images, filename_prefix=save_name, prompt=prompt, extra_pnginfo=extra_pnginfo)


class CablemanPreview(CablemanSave):
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "samples": ("LATENT", {"tooltip": "Latent samples to decode and preview."}),
                "VAE": ("VAE", {"tooltip": "VAE decoder used to turn latents into images."}),
            },
            "hidden": {
                "prompt": "PROMPT",
                "extra_pnginfo": "EXTRA_PNGINFO",
            },
        }

    FUNCTION = "preview"
    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)

    def preview(self, samples, VAE, prompt=None, extra_pnginfo=None):
        latent = samples["samples"]
        if getattr(latent, "is_nested", False):
            latent = latent.unbind()[0]

        images = VAE.decode(latent)
        if len(images.shape) == 5:
            images = images.reshape(-1, images.shape[-3], images.shape[-2], images.shape[-1])

        preview = comfy_nodes.PreviewImage()
        ui = preview.save_images(images, prompt=prompt, extra_pnginfo=extra_pnginfo)
        return {"ui": ui["ui"], "result": (images,)}


class CableManVideoCombine:
    @staticmethod
    def _clear_vram():
        gc.collect()
        mm.unload_all_models()
        mm.soft_empty_cache()

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE",),
                "frame_rate": ("FLOAT", {"default": 16, "min": 1, "step": 1}),
                "loop_count": ("INT", {"default": 0, "min": 0, "max": 100, "step": 1}),
                "filename": ("STRING", {"default": "WAN_"}),
                "format": (["video/h264-mp4"], {"default": "video/h264-mp4"}),
                "pix_fmt": (["yuv420p", "yuv420p10le"], {"default": "yuv420p"}),
                "crf": ("INT", {"default": 14, "min": 0, "max": 100, "step": 1}),
                "trim_to_audio": ("BOOLEAN", {"default": False}),
                "pingpong": ("BOOLEAN", {"default": False}),
                "save_output": ("BOOLEAN", {"default": True}),
                "Done": ("BOOLEAN", {"default": True}),
            },
            "optional": {
                "audio": ("AUDIO",),
                "meta_batch": ("VHS_BatchManager",),
            },
            "hidden": {
                "prompt": "PROMPT",
                "extra_pnginfo": "EXTRA_PNGINFO",
                "unique_id": "UNIQUE_ID",
            },
        }

    RETURN_TYPES = ("VHS_FILENAMES",)
    RETURN_NAMES = ("Filenames",)
    OUTPUT_NODE = True
    FUNCTION = "combine_video"
    CATEGORY = "CableMan/Output"

    def combine_video(
        self,
        images,
        frame_rate,
        loop_count,
        filename,
        format,
        pix_fmt,
        crf,
        trim_to_audio,
        pingpong,
        save_output,
        Done,
        audio=None,
        meta_batch=None,
        prompt=None,
        extra_pnginfo=None,
        unique_id=None,
    ):
        vhs_nodes = get_vhs_nodes_module()
        combine = vhs_nodes.VideoCombine()
        prefix = (filename or "").strip() or "WAN_"
        timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
        save_name = f"{prefix}_{timestamp}"

        result = combine.combine_video(
            images=images,
            frame_rate=frame_rate,
            loop_count=loop_count,
            filename_prefix=save_name,
            format=format,
            pingpong=pingpong,
            save_output=save_output,
            prompt=prompt,
            extra_pnginfo=extra_pnginfo,
            audio=audio,
            unique_id=unique_id,
            meta_batch=meta_batch,
            pix_fmt=pix_fmt,
            crf=crf,
            save_metadata=save_output,
            trim_to_audio=trim_to_audio,
        )
        if not Done:
            return result

        self._clear_vram()

        if isinstance(result, dict):
            ui = dict(result.get("ui", {}))
            ui["rf_done"] = [1]
            return {"ui": ui, "result": result.get("result", ())}

        return {"ui": {"rf_done": [1]}, "result": result}


class CableManWanSamplerTest:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model_H": ("MODEL", {"tooltip": "High-noise expert model."}),
                "model_L": ("MODEL", {"tooltip": "Low-noise expert model."}),
                "positive": ("CONDITIONING",),
                "negative": ("CONDITIONING",),
                "VAE": ("VAE", {"tooltip": "VAE used by the internal Wan image-to-video prep stage."}),
                "width": ("INT", {"default": 832, "min": 16, "max": comfy_nodes.MAX_RESOLUTION, "step": 16}),
                "height": ("INT", {"default": 480, "min": 16, "max": comfy_nodes.MAX_RESOLUTION, "step": 16}),
                "length": ("INT", {"default": 81, "min": 1, "max": comfy_nodes.MAX_RESOLUTION, "step": 4}),
                "batch_size": ("INT", {"default": 1, "min": 1, "max": 4096}),
                "boundary": ("FLOAT", {"default": 0.875, "min": 0.0, "max": 1.0, "step": 0.001, "round": 0.001}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff, "control_after_generate": True}),
                "steps": ("INT", {"default": 20, "min": 1, "max": 10000}),
                "cfg_high_noise": ("FLOAT", {"default": 4.0, "min": 0.0, "max": 100.0, "step": 0.1, "round": 0.01}),
                "cfg_low_noise": ("FLOAT", {"default": 3.0, "min": 0.0, "max": 100.0, "step": 0.1, "round": 0.01}),
                "sampler_name": (comfy.samplers.KSampler.SAMPLERS, {"tooltip": "The algorithm used when sampling."}),
                "scheduler": (comfy.samplers.KSampler.SCHEDULERS, {"tooltip": "The scheduler controls how noise is removed."}),
                "sigma_shift": ("FLOAT", {"default": 8.0, "min": 0.0, "max": 100.0, "step": 0.01}),
                "denoise": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.01}),
            },
            "optional": {
                "clip_vision": ("CLIP_VISION_OUTPUT", {"tooltip": "CLIP vision conditioning input."}),
                "start_image": ("IMAGE", {"tooltip": "Input image used for image-to-video conditioning."}),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "sample"
    CATEGORY = "CableMan/Test"

    def sample(self, **kwargs):
        import torch

        image = torch.zeros((1, 64, 64, 3), dtype=torch.float32)
        return (image,)


class CableManWanSampler:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model_H": ("MODEL", {"tooltip": "High-noise expert model."}),
                "model_L": ("MODEL", {"tooltip": "Low-noise expert model."}),
                "positive": ("CONDITIONING",),
                "negative": ("CONDITIONING",),
                "VAE": ("VAE", {"tooltip": "VAE used by the internal Wan image-to-video prep stage."}),
                "width": ("INT", {"default": 832, "min": 16, "max": comfy_nodes.MAX_RESOLUTION, "step": 16}),
                "height": ("INT", {"default": 480, "min": 16, "max": comfy_nodes.MAX_RESOLUTION, "step": 16}),
                "length": ("INT", {"default": 81, "min": 1, "max": comfy_nodes.MAX_RESOLUTION, "step": 4}),
                "batch_size": ("INT", {"default": 1, "min": 1, "max": 4096}),
                "boundary": ("FLOAT", {"default": 0.875, "min": 0.0, "max": 1.0, "step": 0.001, "round": 0.001}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff, "control_after_generate": True}),
                "steps": ("INT", {"default": 20, "min": 1, "max": 10000}),
                "cfg_high_noise": ("FLOAT", {"default": 4.0, "min": 0.0, "max": 100.0, "step": 0.1, "round": 0.01}),
                "cfg_low_noise": ("FLOAT", {"default": 3.0, "min": 0.0, "max": 100.0, "step": 0.1, "round": 0.01}),
                "sampler_name": (comfy.samplers.KSampler.SAMPLERS, {"tooltip": "The algorithm used when sampling, this can affect the quality, speed, and style of the generated output."}),
                "scheduler": (comfy.samplers.KSampler.SCHEDULERS, {"tooltip": "The scheduler controls how noise is gradually removed to form the image."}),
                "sigma_shift": ("FLOAT", {"default": 8.0, "min": 0.0, "max": 100.0, "step": 0.01}),
                "denoise": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.01}),
            },
            "optional": {
                "clip_vision": ("CLIP_VISION_OUTPUT", {"tooltip": "CLIP vision conditioning input."}),
                "start_image": ("IMAGE", {"tooltip": "Input image used for image-to-video conditioning."}),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "sample"
    CATEGORY = "CableMan/WAN"

    def sample(
        self,
        model_H,
        model_L,
        positive,
        negative,
        VAE,
        width,
        height,
        length,
        batch_size,
        boundary,
        seed,
        steps,
        cfg_high_noise,
        cfg_low_noise,
        sampler_name,
        scheduler,
        sigma_shift,
        denoise,
        clip_vision=None,
        start_image=None,
    ):
        i2v_result = comfy_wan_nodes.WanImageToVideo.execute(
            positive,
            negative,
            VAE,
            width,
            height,
            length,
            batch_size,
            start_image=start_image,
            clip_vision_output=clip_vision,
        )
        prepared_positive, prepared_negative, latent_image = i2v_result

        sampler = WanMoeKSamplerExact()
        latent_result = sampler.sample(
            model_H,
            model_L,
            boundary,
            seed,
            steps,
            cfg_high_noise,
            cfg_low_noise,
            sampler_name,
            scheduler,
            sigma_shift,
            prepared_positive,
            prepared_negative,
            latent_image,
            denoise,
        )
        latent = latent_result[0]["samples"]
        if getattr(latent, "is_nested", False):
            latent = latent.unbind()[0]

        images = VAE.decode(latent)
        if len(images.shape) == 5:
            images = images.reshape(-1, images.shape[-3], images.shape[-2], images.shape[-1])

        return (images,)


def wan_ksampler_exact(model_high_noise, model_low_noise, seed, steps, cfgs, sampler_name, scheduler, positive, negative, latent, boundary=0.875, denoise=1.0, disable_noise=False, start_step=None, last_step=None, force_full_denoise=False):
    import torch
    import comfy.sample
    import comfy.samplers
    import comfy.utils
    import latent_preview

    latent_image = latent["samples"]
    if disable_noise:
        noise = torch.zeros(latent_image.size(), dtype=latent_image.dtype, layout=latent_image.layout, device="cpu")
    else:
        batch_inds = latent["batch_index"] if "batch_index" in latent else None
        noise = comfy.sample.prepare_noise(latent_image, seed, batch_inds)

    noise_mask = None
    if "noise_mask" in latent:
        noise_mask = latent["noise_mask"]
    disable_pbar = not comfy.utils.PROGRESS_BAR_ENABLED

    assert start_step is None or start_step < steps
    assert last_step is None or last_step >= start_step

    if start_step is None:
        start_step = 0
    if last_step is None:
        last_step = 9999

    sampling = model_high_noise.get_model_object("model_sampling")
    sigmas = comfy.samplers.calculate_sigmas(sampling, scheduler, steps)
    timesteps = [sampling.timestep(sigma) / 1000 for sigma in sigmas.tolist()]

    switching_step = steps
    for (i, t) in enumerate(timesteps[1:]):
        if t < boundary:
            switching_step = i
            break

    start_with_high = start_step < switching_step
    end_wth_low = last_step >= switching_step
    if start_with_high:
        callback = latent_preview.prepare_callback(model_high_noise, steps)
        end_step = min(last_step, switching_step)
        latent_image = comfy.sample.fix_empty_latent_channels(model_high_noise, latent_image)
        latent_image = comfy.sample.sample(model_high_noise, noise, steps, cfgs[0], sampler_name, scheduler, positive, negative, latent_image,
                                           denoise=denoise, disable_noise=end_wth_low or disable_noise, start_step=start_step, last_step=end_step,
                                           force_full_denoise=end_wth_low or force_full_denoise, noise_mask=noise_mask, callback=callback, disable_pbar=disable_pbar, seed=seed)

    if end_wth_low:
        callback = latent_preview.prepare_callback(model_low_noise, steps)
        begin_step = max(start_step, switching_step)
        latent_image = comfy.sample.fix_empty_latent_channels(model_low_noise, latent_image)
        latent_image = comfy.sample.sample(model_low_noise, noise, steps, cfgs[1], sampler_name, scheduler, positive, negative, latent_image,
                                           denoise=denoise, disable_noise=disable_noise, start_step=begin_step, last_step=last_step,
                                           force_full_denoise=force_full_denoise, noise_mask=noise_mask, callback=callback, disable_pbar=disable_pbar, seed=seed)

    out = latent.copy()
    out["samples"] = latent_image
    return (out,)


def set_shift_exact(model, sigma_shift):
    import comfy.model_sampling

    model_sampling = model.get_model_object("model_sampling")
    if not model_sampling:
        sampling_base = comfy.model_sampling.ModelSamplingDiscreteFlow
        sampling_type = comfy.model_sampling.CONST

        class ModelSamplingAdvanced(sampling_base, sampling_type):
            pass

        model_sampling = ModelSamplingAdvanced(model.model.model_config)
        model_sampling.set_parameters(shift=sigma_shift, multiplier=1000)
        model.add_object_patch("model_sampling", model_sampling)
    return model


class WanMoeKSamplerExact:
    def sample(self, model_high_noise, model_low_noise, boundary, seed, steps, cfg_high_noise, cfg_low_noise, sampler_name, scheduler, sigma_shift, positive, negative, latent_image, denoise=1.0):
        model_high_noise = set_shift_exact(model_high_noise, sigma_shift)
        model_low_noise = set_shift_exact(model_low_noise, sigma_shift)
        return wan_ksampler_exact(model_high_noise, model_low_noise, seed, steps, (cfg_high_noise, cfg_low_noise), sampler_name, scheduler, positive, negative, latent_image, boundary=boundary, denoise=denoise)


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

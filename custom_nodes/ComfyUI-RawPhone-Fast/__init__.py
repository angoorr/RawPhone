"""Minimal nodes for RawPhone Fast. Uses the installed ComfyUI core."""
import folder_paths


class RawPhoneLoRAStack:
    """Three optional model-only style LoRAs; no file is opened for a disabled slot."""
    def __init__(self):
        self._loaders = [None, None, None]

    @classmethod
    def INPUT_TYPES(cls):
        choices = ['None'] + [x for x in folder_paths.get_filename_list('loras') if x != 'None']
        def choice():
            return (choices, {'default': 'None'})
        def strength(default):
            return ('FLOAT', {'default': default, 'min': -2.0, 'max': 2.0, 'step': 0.05})
        return {'required': {
            'model': ('MODEL',),
            'snapshot_v2': choice(),
            'snapshot_strength': strength(0.65),
            'rawgirl_spicy_v4': choice(),
            'rawgirl_strength': strength(0.35),
            'smartphone_slider': choice(),
            'smartphone_strength': strength(0.65),
        }}

    RETURN_TYPES = ('MODEL',)
    RETURN_NAMES = ('MODEL',)
    FUNCTION = 'apply'
    CATEGORY = 'RawPhone Fast'
    DESCRIPTION = 'Optional model-only style LoRAs. None or zero strength skips a slot; installed filenames are selectable.'

    def apply(self, model, snapshot_v2, snapshot_strength, rawgirl_spicy_v4,
              rawgirl_strength, smartphone_slider, smartphone_strength):
        from nodes import LoraLoaderModelOnly
        pairs = ((snapshot_v2, snapshot_strength), (rawgirl_spicy_v4, rawgirl_strength),
                 (smartphone_slider, smartphone_strength))
        selected = [name for name, strength in pairs if name != 'None' and strength != 0]
        if len(selected) != len(set(selected)):
            raise ValueError('RawPhone: the same LoRA is selected more than once. Use one slot per file.')
        for i, (name, strength) in enumerate(pairs):
            if name == 'None' or strength == 0:
                self._loaders[i] = None
                continue
            if self._loaders[i] is None:
                self._loaders[i] = LoraLoaderModelOnly()
            model = self._loaders[i].load_lora_model_only(model, name, float(strength))[0]
        return (model,)


class RawPhoneUpscaleChoice:
    """Only request the selected image branch (native ComfyUI lazy-input contract)."""
    MODES = {'AI 2x': 'ai_2x', 'Lanczos 2x': 'lanczos_2x', 'Native / preview': 'native'}

    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'mode': (list(cls.MODES), {'default': 'AI 2x'}),
            'native': ('IMAGE', {'lazy': True}),
            'ai_2x': ('IMAGE', {'lazy': True}),
            'lanczos_2x': ('IMAGE', {'lazy': True}),
        }}

    RETURN_TYPES = ('IMAGE',)
    RETURN_NAMES = ('IMAGE',)
    FUNCTION = 'select'
    CATEGORY = 'RawPhone Fast'
    DESCRIPTION = 'AI 2x, Lanczos 2x or original size. Only the selected branch is requested.'

    def check_lazy_status(self, mode, native=None, ai_2x=None, lanczos_2x=None):
        key = self.MODES[mode]
        return [key] if {'native': native, 'ai_2x': ai_2x, 'lanczos_2x': lanczos_2x}[key] is None else []

    def select(self, mode, native=None, ai_2x=None, lanczos_2x=None):
        image = {'native': native, 'ai_2x': ai_2x, 'lanczos_2x': lanczos_2x}[self.MODES[mode]]
        if image is None:
            raise RuntimeError('RawPhone: selected output branch has no image.')
        return (image,)


NODE_CLASS_MAPPINGS = {'RawPhoneLoRAStack': RawPhoneLoRAStack, 'RawPhoneUpscaleChoice': RawPhoneUpscaleChoice}
NODE_DISPLAY_NAME_MAPPINGS = {'RawPhoneLoRAStack': 'RawPhone · Optional LoRAs', 'RawPhoneUpscaleChoice': 'RawPhone · Output Mode'}


class RawPhoneSocialExport:
    """CPU-only image delivery. Never alters sampling or adds photographic effects."""
    MODES = ['All social', 'Universal JPEG', 'Instagram 4:5', 'Pinterest 2:3',
             'Story 9:16', 'Master only']
    PROFILES = {'Universal JPEG': None, 'Instagram 4:5': (1080, 1350),
                'Pinterest 2:3': (1000, 1500), 'Story 9:16': (1080, 1920)}
    SLUGS = {'Universal JPEG': 'universal', 'Instagram 4:5': 'instagram',
             'Pinterest 2:3': 'pinterest', 'Story 9:16': 'story'}
    LIMIT = 4_500_000  # conservative decimal bytes, below X's published 5 MB limit

    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'images': ('IMAGE',),
            'filename_prefix': ('STRING', {'default': 'RawPhone_Fast/RawPhone'}),
            'export_mode': (cls.MODES, {'default': 'All social'}),
            'save_master': ('BOOLEAN', {'default': True}),
            'jpeg_quality': ('INT', {'default': 95, 'min': 80, 'max': 100}),
            'crop_x': ('FLOAT', {'default': 0.5, 'min': 0.0, 'max': 1.0, 'step': 0.05}),
            'crop_y': ('FLOAT', {'default': 0.5, 'min': 0.0, 'max': 1.0, 'step': 0.05}),
        }, 'hidden': {'prompt': 'PROMPT', 'extra_pnginfo': 'EXTRA_PNGINFO'}}

    RETURN_TYPES = ()
    FUNCTION = 'save'
    OUTPUT_NODE = True
    CATEGORY = 'RawPhone Fast'
    DESCRIPTION = 'Save full-size PNG plus selected upload-ready sRGB JPEGs. All social = universal, Instagram and Pinterest. Crop sliders affect fixed-ratio copies only. No extra diffusion.'

    @staticmethod
    def render_profile(image, size, crop_x, crop_y):
        from PIL import Image, ImageOps
        if size is None:
            result = image.copy()
            result.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
            return result
        return ImageOps.fit(image, size, method=Image.Resampling.LANCZOS,
                            centering=(crop_x, crop_y))

    @classmethod
    def encode_jpeg(cls, image, quality, icc):
        import io
        from PIL import Image
        exif = Image.Exif()
        exif[270] = 'AI-generated image; exported by RawPhone Fast.'
        exif[305] = 'RawPhone Fast / ComfyUI'
        # No repeated re-compression: every attempt starts from the same RGB image.
        # Keep dimensions fixed; lower quality only if necessary to meet the cap.
        for q in range(int(quality), 59, -1):
            buf = io.BytesIO()
            image.save(buf, format='JPEG', quality=q, subsampling=0,
                       optimize=False, icc_profile=icc, exif=exif)
            if buf.tell() <= cls.LIMIT:
                return buf.getvalue(), q
        raise ValueError('RawPhone export: JPEG cannot meet the 4.5 MB limit at quality 60. Use a smaller profile.')

    def save(self, images, filename_prefix, export_mode, save_master, jpeg_quality,
             crop_x, crop_y, prompt=None, extra_pnginfo=None):
        import json, os, uuid
        import numpy as np
        from PIL import Image, ImageCms, PngImagePlugin
        from comfy.cli_args import args
        if export_mode not in self.MODES:
            raise ValueError('Unknown RawPhone export mode')
        if not (0 <= crop_x <= 1 and 0 <= crop_y <= 1):
            raise ValueError('Crop anchor must be between 0 and 1')
        profiles = (list(self.PROFILES)[:3] if export_mode == 'All social' else
                    [] if export_mode == 'Master only' else [export_mode])
        do_master = bool(save_master) or export_mode == 'Master only'
        icc = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
        if len(images.shape) != 4 or images.shape[-1] != 3 or images.shape[0] < 1:
            raise ValueError('RawPhone export expects nonempty BHWC RGB images')
        output = folder_paths.get_output_directory()
        full, filename, _, subfolder, _ = folder_paths.get_save_image_path(
            filename_prefix, output, int(images.shape[2]), int(images.shape[1]))
        previews = []
        for tensor in images:
            pixels = tensor.detach().float().cpu().numpy()
            if not np.isfinite(pixels).all():
                raise ValueError('RawPhone export: image contains NaN or infinity')
            image = Image.fromarray(np.rint(np.clip(pixels, 0, 1)*255).astype(np.uint8), 'RGB')
            stem = f'{filename}_{uuid.uuid4().hex[:12]}'
            manifest = {'ai_generated': True, 'source_dimensions': list(image.size),
                        'export_mode': export_mode, 'crop_anchor': [crop_x, crop_y], 'files': []}
            if do_master:
                name = stem + '_master.png'
                info = PngImagePlugin.PngInfo()
                info.add_text('Description', 'AI-generated image; exported by RawPhone Fast.')
                if not args.disable_metadata:
                    if prompt is not None:
                        info.add_text('prompt', json.dumps(prompt))
                    for key, value in (extra_pnginfo or {}).items():
                        if key not in ('Description', 'prompt'):
                            info.add_text(key, json.dumps(value))
                path = os.path.join(full, name)
                image.save(path, pnginfo=info, icc_profile=icc, compress_level=3)
                manifest['files'].append({'name': name, 'dimensions': list(image.size), 'bytes': os.path.getsize(path)})
                if not profiles:
                    previews.append({'filename': name, 'subfolder': subfolder, 'type': 'output'})
            for profile in profiles:
                copy = self.render_profile(image, self.PROFILES[profile], crop_x, crop_y)
                encoded, actual_q = self.encode_jpeg(copy, jpeg_quality, icc)
                name = stem + '_' + self.SLUGS[profile] + '.jpg'
                with open(os.path.join(full, name), 'xb') as f:
                    f.write(encoded)
                manifest['files'].append({'name': name, 'dimensions': list(copy.size),
                                          'bytes': len(encoded), 'jpeg_quality': actual_q})
                previews.append({'filename': name, 'subfolder': subfolder, 'type': 'output'})
            with open(os.path.join(full, stem + '_exports.json'), 'x', encoding='utf-8') as f:
                json.dump(manifest, f, indent=2)
        return {'ui': {'images': previews}}


NODE_CLASS_MAPPINGS['RawPhoneSocialExport'] = RawPhoneSocialExport
NODE_DISPLAY_NAME_MAPPINGS['RawPhoneSocialExport'] = 'RawPhone · Social Export'


class RawPhoneEnhancerChoice:
    """Return the untouched LoRA-patched model or request the enhanced branch only."""
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "enabled": ("BOOLEAN", {"default": False}),
            "original": ("MODEL", {"lazy": True}),
            "enhanced": ("MODEL", {"lazy": True}),
        }}

    RETURN_TYPES = ("MODEL",)
    RETURN_NAMES = ("MODEL",)
    FUNCTION = "select"
    CATEGORY = "RawPhone Fast"
    DESCRIPTION = "OFF passes the original LoRA-patched model unchanged; ON requests only the advanced enhancer branch."

    def check_lazy_status(self, enabled, original=None, enhanced=None):
        if enabled:
            return ["enhanced"] if enhanced is None else []
        return ["original"] if original is None else []

    def select(self, enabled, original=None, enhanced=None):
        model = enhanced if enabled else original
        if model is None:
            raise RuntimeError("RawPhone: selected model branch has no model.")
        return (model,)


NODE_CLASS_MAPPINGS["RawPhoneEnhancerChoice"] = RawPhoneEnhancerChoice
NODE_DISPLAY_NAME_MAPPINGS["RawPhoneEnhancerChoice"] = "RawPhone · Enhancer Switch"

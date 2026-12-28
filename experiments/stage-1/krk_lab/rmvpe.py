"""Pinned RMVPE CPU adapter shared by calibration and isolated desktop workers."""

import importlib.util
import math
import sys
import types
from pathlib import Path

from .storage import digest

RMVPE_WEIGHT_SHA256 = "6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193"
RMVPE_RVC_COMMIT = "81eed5e8f68b6bed1789f682fe78cdd324495afc"
RMVPE_RVC_SOURCE_SHA256 = "074171aec63e4b68f04d8691c62af50a1d99b9bc6dc56c4d6749fad4ba64853a"
RMVPE_SOURCE_URL = (
    "https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/"
    f"blob/{RMVPE_RVC_COMMIT}/infer/rmvpe.py"
)


def verify(source_path, weights_path):
    if digest(source_path) != RMVPE_RVC_SOURCE_SHA256:
        raise ValueError("RMVPE source file does not match the pinned RVC commit")
    if digest(weights_path) != RMVPE_WEIGHT_SHA256:
        raise ValueError("RMVPE checkpoint SHA-256 does not match the pinned artifact")


def _load_rmvpe(source_path, weights_path, torch):
    verify(source_path, weights_path)
    # RVC imports a CUDA graph helper on CPU; use a call-through shim and the
    # restricted PyTorch state-dictionary unpickler for this verified file.
    tools = types.ModuleType("tools")
    tools.__path__ = []
    cuda_graph = types.ModuleType("tools.cuda_graph")
    cuda_graph.run_cuda_graph = lambda model, name, function, *args, **kwargs: function(*args, **kwargs)
    old_tools, old_cuda = sys.modules.get("tools"), sys.modules.get("tools.cuda_graph")
    original_load = torch.load
    sys.modules["tools"], sys.modules["tools.cuda_graph"] = tools, cuda_graph
    torch.load = lambda *args, **kwargs: original_load(*args, weights_only=True, **kwargs)
    try:
        spec = importlib.util.spec_from_file_location("krk_pinned_rmvpe_rvc", source_path)
        if spec is None or spec.loader is None:
            raise ValueError("Unable to import the pinned RMVPE source")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.RMVPE(str(weights_path), False, device="cpu")
    finally:
        torch.load = original_load
        if old_tools is None:
            sys.modules.pop("tools", None)
        else:
            sys.modules["tools"] = old_tools
        if old_cuda is None:
            sys.modules.pop("tools.cuda_graph", None)
        else:
            sys.modules["tools.cuda_graph"] = old_cuda


class PitchDetector:
    """16 kHz mono input, 10 ms output. Discard context at each chunk seam."""

    def __init__(self, directory, threads):
        import torch

        torch.set_num_threads(threads)
        directory = Path(directory)
        self.model = _load_rmvpe(directory / "rmvpe_rvc.py", directory / "rmvpe.pt", torch)

    def detect(self, audio):
        import torch

        rate, hop = 16000, 160
        chunk, context = 30 * rate, 3 * rate
        frames = []
        for offset in range(0, len(audio), chunk):
            right = min(offset + chunk, len(audio))
            left = max(0, offset - context)
            signal = audio[left : right + context].copy()
            with torch.inference_mode():
                mel = self.model.extract_mel(signal, center=True)
                hidden = self.model.mel2hidden(mel).squeeze(0).cpu().numpy()
                salience = hidden.max(axis=1)
                pitch = self.model.decode(hidden, thred=0.03)
            for sample in range(offset, right, hop):
                index = (sample - left) // hop
                hz, score = float(pitch[index]), float(salience[index])
                if not math.isfinite(hz) or not 0 <= score <= 1:
                    raise ValueError("Invalid RMVPE output")
                frames.append({"t": sample / rate, "f0": hz if hz > 0 else None, "confidence": score})
        return frames

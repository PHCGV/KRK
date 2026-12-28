"""CPU inference for the fixed HTDemucs vocal estimate used by phrase refinement."""
from fractions import Fraction

import numpy as np
import torch

from .storage import digest

MODEL_FILE = '955717e8-8726e21a.th'
MODEL_SHA256 = '8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4'


def estimate_vocals(mix, weights, threads):
    from audio_separator.separator.uvr_lib_v5.demucs.apply import apply_model
    from audio_separator.separator.uvr_lib_v5.demucs.htdemucs import HTDemucs
    from audio_separator.separator.uvr_lib_v5.demucs.states import load_model

    if not weights.is_file() or digest(weights) != MODEL_SHA256:
        raise ValueError('HTDemucs model missing or checksum mismatch')
    torch.set_num_threads(threads)
    permitted = [(HTDemucs, 'demucs.htdemucs.HTDemucs'), Fraction, np.dtype,
                 np.core.multiarray.scalar, type(np.dtype('float32')), type(np.dtype('float64')),
                 type(np.dtype('int32')), type(np.dtype('int64'))]
    with torch.serialization.safe_globals(permitted):
        model = load_model(torch.load(weights, map_location='cpu', weights_only=True)).eval()
    if model.samplerate != 44100 or model.audio_channels != 2 or 'vocals' not in model.sources:
        raise ValueError('HTDemucs configuration does not provide the expected vocal stem')
    tensor = torch.from_numpy(mix.T.copy())
    mono = tensor.mean(0)
    scale = mono.std(unbiased=False)
    if scale < 1e-7:
        return np.zeros_like(mix)
    with torch.inference_mode():
        stems = apply_model(model, ((tensor - mono.mean()) / scale)[None],
                            shifts=0, split=True, overlap=.25, device='cpu')
    return (stems[0, model.sources.index('vocals')] * scale).T.numpy()

"""Rebuild the local transition model from calibration observations only."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import torch
from diagnose_studio_support import (
    CACHE,
    EXPECTED,
    GROUPS,
    check_training_excerpts,
    inventory,
)
from target_pitch import PitchTrack
from torch import nn
from transition_evidence import DILATIONS, features
from vocal_presence import acoustic
from voicing import vocal_activity


def examples(extra=None):
    paths = [p for g in GROUPS["additional"] for p in sorted((CACHE / g).glob("*-1.json"))]
    if len(paths) != EXPECTED["additional"] or len({p.name for p in paths}) != len(paths):
        raise ValueError("Expected 125 distinct calibration stems")
    if extra is not None:
        additions = sorted(extra.glob("*-1.json"))
        previous = [p for key in GROUPS if key != "additional" for p in inventory(key, "*-1.json")]
        check_training_excerpts(additions, paths, previous)
        paths.extend(additions)
    for p in paths:
        if p.name.split("_")[0] in ("leon", "stool", "tammy", "titon", "yifen"):
            raise ValueError("Reserved voice")
        _, frames, _, witness, raw, ref = json.loads(p.read_text())
        signal = np.asarray(raw, dtype="float32")
        track = PitchTrack(witness, frames, signal)
        audio = acoustic(signal, track.clock, vocal_activity(signal, witness))
        x = features(signal, track, audio)
        target = np.full(len(x), -1, dtype="float32")
        indices = np.arange(1, len(ref) + 1) * 2
        if not np.allclose(np.array(track.clock)[indices], indices * 0.01, rtol=0, atol=1e-6):
            raise ValueError("Incompatible reference clock")
        target[indices] = np.asarray(ref) > 0
        yield np.c_[x, target]


def export(model, mean, scale, path):
    arrays = {"mean": mean, "scale": scale}
    for j in range(len(DILATIONS)):
        conv, bn = model[4 * j], model[4 * j + 1]
        factor = bn.weight / torch.sqrt(bn.running_var + bn.eps)
        arrays[f"w{j}"] = (
            (conv.weight * factor[:, None, None]).permute(2, 1, 0).contiguous().detach().numpy()
        )
        arrays[f"b{j}"] = ((conv.bias - bn.running_mean) * factor + bn.bias).detach().numpy()
    arrays["out"] = model[-1].weight.flatten().detach().numpy()
    arrays["bias"] = model[-1].bias.detach().numpy()
    with path.open("xb") as f:
        np.savez(f, **arrays)
    print(hashlib.sha256(path.read_bytes()).hexdigest())


def train(data, path):
    torch.set_num_threads(2)
    torch.manual_seed(15)
    total = np.vstack(data)[:, :-1]
    mean, scale = total.mean(0), total.std(0)
    x = nn.utils.rnn.pad_sequence(
        [torch.tensor((r[:, :-1] - mean) / scale) for r in data], batch_first=True
    ).transpose(2, 1)
    y = nn.utils.rnn.pad_sequence(
        [torch.tensor(r[:, -1]) for r in data], batch_first=True, padding_value=-1
    )
    layers = []
    channels = len(mean)
    for d in DILATIONS:
        layers.extend(
            [
                nn.Conv1d(channels, 32, 3, padding=d, dilation=d),
                nn.BatchNorm1d(32),
                nn.SiLU(),
                nn.Dropout1d(0.10),
            ]
        )
        channels = 32
    model = nn.Sequential(*layers, nn.Conv1d(channels, 1, 1))
    opt = torch.optim.AdamW(model.parameters(), lr=0.004)
    for epoch in range(28):
        model.train()
        for idx in torch.randperm(len(data)).split(10):
            out = model(x[idx])[:, 0]
            mask = y[idx] >= 0
            loss = nn.functional.binary_cross_entropy_with_logits(out[mask], y[idx][mask])
            opt.zero_grad()
            loss.backward()
            opt.step()
    export(model.eval(), mean, scale, path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument(
        "--extra-training",
        type=Path,
        help="Optional observations from unused excerpts of existing training recordings.",
    )
    args = cli.parse_args()
    train(list(examples(args.extra_training)), args.output)

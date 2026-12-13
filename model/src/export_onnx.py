"""Convert the trained ensemble to one ONNX file that the backend runs with ONNX Runtime.

The ONNX file takes a batch of normalized 260x260 images and returns the
average class probabilities of the three networks. The backend creates the
four flipped versions itself and averages the result.

Run:  python export_onnx.py
"""

import argparse
import os

import torch
import torch.nn as nn
import torch.nn.functional as F

from common import IMG_SIZE, load_ensemble


class EnsembleForExport(nn.Module):
    def __init__(self, models):
        super().__init__()
        self.models = nn.ModuleList(models)

    def forward(self, images):
        probabilities = [F.softmax(model(images), dim=1) for model in self.models]
        return torch.stack(probabilities).mean(dim=0)


def main():
    parser = argparse.ArgumentParser(description="Export the SkinSight ensemble to ONNX")
    parser.add_argument("--checkpoint", default="skin_lesion_ensemble_final.pth")
    parser.add_argument("--output", default="skin_lesion_ensemble.onnx")
    args = parser.parse_args()

    ensemble = EnsembleForExport(list(load_ensemble(args.checkpoint).values())).eval()
    example = torch.randn(1, 3, IMG_SIZE, IMG_SIZE)

    torch.onnx.export(
        ensemble,
        example,
        args.output,
        input_names=["image"],
        output_names=["probabilities"],
        dynamic_axes={"image": {0: "batch"}, "probabilities": {0: "batch"}},
        opset_version=17,
    )

    size_mb = os.path.getsize(args.output) / (1024 * 1024)
    print(f"Saved {args.output} ({size_mb:.0f} MB)")
    print("Upload it to the GitHub Release so the backend Dockerfile can download it.")


if __name__ == "__main__":
    main()

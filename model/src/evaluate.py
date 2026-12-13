"""Measure the trained ensemble on the test split that training never saw.

Each photo is shown to the three networks in four versions (original, flipped
horizontally, vertically and both) and the answers are averaged.

Run:  python evaluate.py --data /path/to/HAM10000
"""

import argparse

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    roc_auc_score,
)

from common import CLASS_NAMES, load_ensemble, load_splits, make_eval_loader


def four_flip_views(images):
    return [
        images,
        torch.flip(images, dims=[3]),
        torch.flip(images, dims=[2]),
        torch.flip(images, dims=[2, 3]),
    ]


def ensemble_probabilities(models, loader, device):
    """Average of the softmax outputs of all networks over the four views."""
    all_probs, all_labels = [], []
    with torch.no_grad():
        for images, labels in loader:
            images = images.to(device)
            per_model = []
            for model in models:
                views = [F.softmax(model(view), dim=1) for view in four_flip_views(images)]
                per_model.append(torch.stack(views).mean(dim=0))
            all_probs.append(torch.stack(per_model).mean(dim=0).cpu().numpy())
            all_labels.append(labels.numpy())
    return np.concatenate(all_probs), np.concatenate(all_labels)


def main():
    parser = argparse.ArgumentParser(description="Evaluate the SkinSight ensemble on the test split")
    parser.add_argument("--data", required=True, help="folder with HAM10000_metadata.csv and the two image folders")
    parser.add_argument("--checkpoint", default="skin_lesion_ensemble_final.pth")
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    _, _, test_df = load_splits(args.data)
    models = [model.to(device).eval() for model in load_ensemble(args.checkpoint).values()]

    probs, labels = ensemble_probabilities(models, make_eval_loader(test_df), device)
    predictions = probs.argmax(axis=1)

    print(f"Test images: {len(labels)}")
    print(f"Accuracy          : {accuracy_score(labels, predictions):.4f}")
    print(f"Balanced accuracy : {balanced_accuracy_score(labels, predictions):.4f}")
    print(f"Macro F1          : {f1_score(labels, predictions, average='macro'):.4f}")
    print(f"Macro ROC-AUC     : {roc_auc_score(labels, probs, multi_class='ovr', average='macro'):.4f}\n")
    print(classification_report(labels, predictions, target_names=CLASS_NAMES, digits=4))
    print("Confusion matrix (rows = true class, columns = predicted class)")
    print(pd.DataFrame(confusion_matrix(labels, predictions), index=CLASS_NAMES, columns=CLASS_NAMES))


if __name__ == "__main__":
    main()

"""Train the three networks on HAM10000 and save one ensemble checkpoint.

Each network is trained in two stages:
  1. the new classifier head only (the pretrained backbone is frozen)
  2. the head plus the last blocks of the backbone, with a smaller learning rate

Run:  python train.py --data /path/to/HAM10000
"""

import argparse

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import balanced_accuracy_score
from torch.optim import AdamW
from torch.optim.lr_scheduler import CosineAnnealingLR
from torch.utils.data import DataLoader, WeightedRandomSampler
from torchvision import transforms

from common import (
    BATCH_SIZE,
    DISPLAY_NAMES,
    HIGH_RISK_CLASSES,
    IMG_SIZE,
    LABEL_MAP,
    MODEL_CLASSES,
    NORMALIZE,
    SkinDataset,
    load_splits,
    make_eval_loader,
)

STAGE_SETTINGS = {
    "b4": {"head_epochs": 10, "finetune_epochs": 20, "backbone_lr": 1e-4, "head_lr": 2e-4, "weight_decay": 1e-4},
    "convnext": {"head_epochs": 10, "finetune_epochs": 20, "backbone_lr": 5e-5, "head_lr": 1e-4, "weight_decay": 1e-3},
    "densenet": {"head_epochs": 6, "finetune_epochs": 20, "backbone_lr": 8e-5, "head_lr": 1.5e-4, "weight_decay": 5e-4},
}
PATIENCE = 6
BLOCKS_TO_UNFREEZE = 4


class FocalLoss(nn.Module):
    """Cross-entropy that pays more attention to examples the model gets wrong, which helps with rare classes."""

    def __init__(self, class_weights, gamma=2.0):
        super().__init__()
        self.class_weights = class_weights
        self.gamma = gamma

    def forward(self, outputs, targets):
        plain_loss = F.cross_entropy(outputs, targets, reduction="none")
        weighted_loss = F.cross_entropy(outputs, targets, weight=self.class_weights, reduction="none")
        confidence = torch.exp(-plain_loss)
        return (((1 - confidence) ** self.gamma) * weighted_loss).mean()


def make_train_loader(train_df):
    """Augmented images, with rare classes shown more often so the model does not only learn 'nevus'."""
    train_transform = transforms.Compose([
        transforms.Resize((300, 300)),
        transforms.RandomCrop((IMG_SIZE, IMG_SIZE)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(30),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.15, hue=0.02),
        transforms.ToTensor(),
        NORMALIZE,
        transforms.RandomErasing(p=0.1),
    ])
    counts = train_df["label"].value_counts().sort_index().values
    sample_weights = train_df["label"].map(lambda label: 1.0 / np.sqrt(counts[label])).values
    sampler = WeightedRandomSampler(torch.tensor(sample_weights, dtype=torch.float), len(sample_weights), replacement=True)
    dataset = SkinDataset(train_df, train_transform)
    return DataLoader(dataset, batch_size=BATCH_SIZE, sampler=sampler, num_workers=2)


def run_epoch(model, loader, criterion, device, optimizer=None):
    training = optimizer is not None
    model.train(training)
    predictions, labels, total_loss = [], [], 0.0
    with torch.set_grad_enabled(training):
        for images, targets in loader:
            images, targets = images.to(device), targets.to(device)
            outputs = model(images)
            loss = criterion(outputs, targets)
            if training:
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
            total_loss += loss.item()
            predictions.extend(outputs.argmax(dim=1).cpu().numpy())
            labels.extend(targets.cpu().numpy())
    return total_loss / len(loader), balanced_accuracy_score(labels, predictions)


def fit(model, optimizer, epochs, train_loader, val_loader, criterion, device, title):
    """Train for several epochs, keep the best weights on the validation set, stop early if it stops improving."""
    scheduler = CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-7)
    best_score, best_weights, epochs_without_gain = 0.0, None, 0
    for epoch in range(1, epochs + 1):
        train_loss, train_score = run_epoch(model, train_loader, criterion, device, optimizer)
        val_loss, val_score = run_epoch(model, val_loader, criterion, device)
        scheduler.step()
        print(f"{title} | epoch {epoch}/{epochs} | train loss {train_loss:.4f} bal.acc {train_score:.4f} "
              f"| val loss {val_loss:.4f} bal.acc {val_score:.4f}")
        if val_score > best_score:
            best_score, epochs_without_gain = val_score, 0
            best_weights = {key: value.clone() for key, value in model.state_dict().items()}
        else:
            epochs_without_gain += 1
            if epochs_without_gain >= PATIENCE:
                print(f"{title} | no improvement for {PATIENCE} epochs, stopping early")
                break
    model.load_state_dict(best_weights)
    return best_score


def train_model(name, train_loader, val_loader, criterion, device):
    settings = STAGE_SETTINGS[name]
    model = MODEL_CLASSES[name]().to(device)

    for parameter in model.backbone.parameters():
        parameter.requires_grad = False
    for parameter in model.head().parameters():
        parameter.requires_grad = True
    head_optimizer = AdamW(model.head().parameters(), lr=1e-3, weight_decay=1e-4)
    fit(model, head_optimizer, settings["head_epochs"], train_loader, val_loader, criterion, device, f"{name} stage 1")

    blocks = list(model.backbone.features.children())[-BLOCKS_TO_UNFREEZE:]
    for block in blocks:
        for parameter in block.parameters():
            parameter.requires_grad = True
    finetune_optimizer = AdamW(
        [
            {"params": [p for block in blocks for p in block.parameters()], "lr": settings["backbone_lr"]},
            {"params": model.head().parameters(), "lr": settings["head_lr"]},
        ],
        weight_decay=settings["weight_decay"],
    )
    score = fit(model, finetune_optimizer, settings["finetune_epochs"], train_loader, val_loader, criterion, device, f"{name} stage 2")
    return model.cpu(), score


def main():
    parser = argparse.ArgumentParser(description="Train the SkinSight ensemble")
    parser.add_argument("--data", required=True, help="folder with HAM10000_metadata.csv and the two image folders")
    parser.add_argument("--output", default="skin_lesion_ensemble_final.pth")
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    train_df, val_df, test_df = load_splits(args.data)
    print(f"Device {device} | train {len(train_df)} | val {len(val_df)} | test {len(test_df)}")

    counts = train_df["label"].value_counts().sort_index().values.astype(float)
    class_weights = torch.tensor(1.0 / counts, dtype=torch.float)
    class_weights = (class_weights / class_weights.sum() * len(counts)).to(device)
    criterion = FocalLoss(class_weights)

    train_loader = make_train_loader(train_df)
    val_loader = make_eval_loader(val_df)

    checkpoint = {}
    for name in MODEL_CLASSES:
        model, score = train_model(name, train_loader, val_loader, criterion, device)
        print(f"{name} finished with validation balanced accuracy {score:.4f}")
        checkpoint[f"{name}_state_dict"] = model.state_dict()

    checkpoint.update({
        "label_map": LABEL_MAP,
        "display_names": DISPLAY_NAMES,
        "high_risk_classes": HIGH_RISK_CLASSES,
        "img_size": IMG_SIZE,
    })
    torch.save(checkpoint, args.output)
    print(f"Saved {args.output}. Next: python evaluate.py --data {args.data}")


if __name__ == "__main__":
    main()

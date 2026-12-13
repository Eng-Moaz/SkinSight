"""Shared pieces for train.py, evaluate.py and export_onnx.py: classes, data split and the three models."""

import os

import pandas as pd
import torch
import torch.nn as nn
import torchvision.models as models
from PIL import Image
from sklearn.model_selection import GroupShuffleSplit
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms

IMG_SIZE = 260
BATCH_SIZE = 32
SEED = 42
LABEL_MAP = {"nv": 0, "mel": 1, "bkl": 2, "bcc": 3, "akiec": 4, "vasc": 5, "df": 6}
CLASS_NAMES = list(LABEL_MAP)
DISPLAY_NAMES = {
    "nv": "Melanocytic nevus",
    "mel": "Melanoma",
    "bkl": "Benign keratosis",
    "bcc": "Basal cell carcinoma",
    "akiec": "Actinic keratosis",
    "vasc": "Vascular lesion",
    "df": "Dermatofibroma",
}
HIGH_RISK_CLASSES = ["Melanoma", "Basal cell carcinoma", "Actinic keratosis"]
NORMALIZE = transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])


def load_splits(data_dir):
    """Read HAM10000 and split 70/15/15 by lesion_id, so one lesion never appears in two splits."""
    df = pd.read_csv(os.path.join(data_dir, "HAM10000_metadata.csv"))
    paths = {}
    for part in ("HAM10000_images_part_1", "HAM10000_images_part_2"):
        folder = os.path.join(data_dir, part)
        for name in os.listdir(folder):
            paths[name.replace(".jpg", "")] = os.path.join(folder, name)
    df["image_path"] = df["image_id"].map(paths)
    df["label"] = df["dx"].map(LABEL_MAP)

    first = GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=SEED)
    train_idx, rest_idx = next(first.split(df, groups=df["lesion_id"]))
    train, rest = df.iloc[train_idx], df.iloc[rest_idx]

    second = GroupShuffleSplit(n_splits=1, test_size=0.50, random_state=SEED)
    val_idx, test_idx = next(second.split(rest, groups=rest["lesion_id"]))
    return train, rest.iloc[val_idx], rest.iloc[test_idx]


class SkinDataset(Dataset):
    def __init__(self, dataframe, transform):
        self.df = dataframe.reset_index(drop=True)
        self.transform = transform

    def __len__(self):
        return len(self.df)

    def __getitem__(self, index):
        row = self.df.iloc[index]
        image = Image.open(row["image_path"]).convert("RGB")
        return self.transform(image), torch.tensor(row["label"], dtype=torch.long)


def eval_transform():
    return transforms.Compose([transforms.Resize((IMG_SIZE, IMG_SIZE)), transforms.ToTensor(), NORMALIZE])


def make_eval_loader(dataframe):
    return DataLoader(SkinDataset(dataframe, eval_transform()), batch_size=BATCH_SIZE, shuffle=False, num_workers=2)


def make_head(in_features, activation, dropout=0.4):
    return nn.Sequential(
        nn.Dropout(dropout),
        nn.Linear(in_features, 256),
        activation,
        nn.Dropout(dropout / 2),
        nn.Linear(256, len(LABEL_MAP)),
    )


class EfficientNetB4(nn.Module):
    def __init__(self, pretrained=True):
        super().__init__()
        self.backbone = models.efficientnet_b4(weights="IMAGENET1K_V1" if pretrained else None)
        self.backbone.classifier = make_head(self.backbone.classifier[1].in_features, nn.ReLU())

    def forward(self, x):
        return self.backbone(x)

    def head(self):
        return self.backbone.classifier


class ConvNeXtTiny(nn.Module):
    def __init__(self, pretrained=True):
        super().__init__()
        weights = models.ConvNeXt_Tiny_Weights.IMAGENET1K_V1 if pretrained else None
        self.backbone = models.convnext_tiny(weights=weights)
        self.backbone.classifier[2] = make_head(self.backbone.classifier[2].in_features, nn.GELU())

    def forward(self, x):
        return self.backbone(x)

    def head(self):
        return self.backbone.classifier


class DenseNet201(nn.Module):
    def __init__(self, pretrained=True):
        super().__init__()
        self.backbone = models.densenet201(weights="IMAGENET1K_V1" if pretrained else None)
        self.backbone.classifier = make_head(self.backbone.classifier.in_features, nn.ReLU())

    def forward(self, x):
        return self.backbone(x)

    def head(self):
        return self.backbone.classifier


MODEL_CLASSES = {
    "b4": EfficientNetB4,
    "convnext": ConvNeXtTiny,
    "densenet": DenseNet201,
}


def load_ensemble(checkpoint_path):
    """Rebuild the three models from the final checkpoint saved by train.py."""
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    ensemble = {}
    for name, model_class in MODEL_CLASSES.items():
        model = model_class(pretrained=False)
        model.load_state_dict(checkpoint[f"{name}_state_dict"])
        ensemble[name] = model.eval()
    return ensemble

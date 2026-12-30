import os
import glob
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader

DATA_DIR = r"C:\Users\Administrator\Desktop\\Jarvis\\bots\data\geometry_dash"
DATASET_PATH = os.path.join(DATA_DIR, "gd_dataset.npz")
MODEL_PATH = os.path.join(DATA_DIR, "gd_model.pt")

class FastGDCNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(2, 16, kernel_size=5, stride=2, padding=2),
            nn.ReLU(),
            nn.Conv2d(16, 32, kernel_size=3, stride=2, padding=1),
            nn.ReLU(),
            nn.Conv2d(32, 64, kernel_size=3, stride=2, padding=1),
            nn.ReLU(),
            nn.Flatten(),
            nn.Linear(64 * 8 * 10, 64),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(64, 1)
        )

    def forward(self, x):
        return self.net(x).squeeze(1)

class GDDataset(Dataset):
    def __init__(self, X, y, indices):
        self.X = X
        self.y = y
        self.indices = indices

    def __len__(self):
        return len(self.indices)

    def __getitem__(self, i):
        idx = self.indices[i]
        x = np.stack([self.X[idx - 1], self.X[idx]], axis=0)
        return torch.from_numpy(x), torch.tensor(self.y[idx], dtype=torch.float32)

def status():
    sessions = sorted(glob.glob(os.path.join(DATA_DIR, "session_*.npz")))
    has_dataset = os.path.exists(DATASET_PATH)
    has_model = os.path.exists(MODEL_PATH)
    return {
        "sessions_count": len(sessions),
        "has_dataset": has_dataset,
        "has_model": has_model,
        "latest_session": os.path.basename(sessions[-1]) if sessions else None
    }

def prep_data(cut_before_death=25):
    files = sorted(glob.glob(os.path.join(DATA_DIR, "session_*.npz")))
    if not files:
        return "Nu am gasit sesiuni noi in folder."

    all_frames, all_actions = [], []
    for f in files:
        data = np.load(f)
        frames = data["frames"]
        actions = data["actions"]
        deaths = data["deaths"] if "deaths" in data else []
        jump = ((actions[:, 4] == 1) | (actions[:, 5] == 1)).astype(np.uint8)
        keep = np.ones(len(frames), dtype=bool)
        for d in deaths:
            keep[max(0, int(d) - cut_before_death):min(len(frames), int(d) + 1)] = False
        all_frames.append(frames[keep])
        all_actions.append(jump[keep])

    X = np.concatenate(all_frames, axis=0)
    y = np.concatenate(all_actions, axis=0)
    np.savez_compressed(DATASET_PATH, frames=X, jump=y)
    return f"Dataset actualizat: {len(X)} cadre din {len(files)} sesiuni (jump=1: {y.mean()*100:.1f}%)."

def train_model(epochs=8):
    if not os.path.exists(DATASET_PATH):
        prep_data()

    torch.set_num_threads(8)
    data = np.load(DATASET_PATH)
    frames_small = data["frames"][:, ::2, ::2].astype(np.float32) / 255.0
    jump = data["jump"]

    all_idx = np.arange(1, len(frames_small))
    np.random.seed(42)
    np.random.shuffle(all_idx)
    split = int(0.85 * len(all_idx))
    train_idx, val_idx = all_idx[:split], all_idx[split:]

    train_loader = DataLoader(GDDataset(frames_small, jump, train_idx), batch_size=64, shuffle=True)
    val_loader = DataLoader(GDDataset(frames_small, jump, val_idx), batch_size=128, shuffle=False)

    model = FastGDCNN()
    criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor([2.5]))
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

    best_f1 = 0.0
    best_acc = 0.0
    for _ in range(epochs):
        model.train()
        for bx, by in train_loader:
            optimizer.zero_grad()
            loss = criterion(model(bx), by)
            loss.backward()
            optimizer.step()

        model.eval()
        correct = tp = fp = fn = 0
        with torch.no_grad():
            for bx, by in val_loader:
                preds = (torch.sigmoid(model(bx)) > 0.5).float()
                correct += (preds == by).sum().item()
                tp += ((preds == 1) & (by == 1)).sum().item()
                fp += ((preds == 1) & (by == 0)).sum().item()
                fn += ((preds == 0) & (by == 1)).sum().item()

        acc = correct / len(val_idx) * 100
        f1 = (2 * tp) / (2 * tp + fp + fn + 1e-8)
        if f1 >= best_f1:
            best_f1, best_acc = f1, acc
            torch.save(model.state_dict(), MODEL_PATH)

    return f"Model antrenat si salvat. Best Val Acc: {best_acc:.1f}%, Best F1: {best_f1:.3f}."

if __name__ == "__main__":
    print(status())

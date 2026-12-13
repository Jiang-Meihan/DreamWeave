"""Half-hour historical averages, dynamic correction and simulated live queues."""
import numpy as np
from rules.data_loader import SLOTS, MINUTES

def fit_profiles(arr, weekdays):
    fallback = np.nanmean(arr, axis=0)
    allride = np.nanmean(arr, axis=(0, 2))[:, None]
    fallback = np.where(np.isfinite(fallback), fallback, allride)
    base = np.array([np.nanmean(arr[weekdays == d], axis=0) for d in range(8)])
    return np.where(np.isfinite(base), base, fallback)

def forecast(base, released, rho, k):
    """k=number of completed half-hour slots. No access to later observations."""
    pred = base.copy()
    residual = np.zeros(14)
    last = np.full(14, -1)
    for j in range(k):
        ok = np.isfinite(released[:, j])
        pred[ok, j] = released[ok, j]
        residual[ok] = released[ok, j] - base[ok, j]
        last[ok] = j
    for j in range(k, 21):
        valid = last >= 0
        pred[valid, j] += residual[valid] * rho ** (j - last[valid])
    return np.clip(pred, 0, 180)

def minute_curve(points):
    return np.array([np.ceil(np.interp(MINUTES, SLOTS, row)).astype(int) for row in points])

def fit_noise(train, weekdays, base):
    residual = train - base[weekdays]
    good = np.isfinite(residual).sum(axis=(1, 2)) >= 100
    return (np.nan_to_num(residual[good], nan=0.0), float(np.nanstd(residual)))

def random_day(base, bank, scale, seed):
    rng = np.random.default_rng(seed)
    template = bank[rng.integers(len(bank))]
    common = np.zeros(21)
    individual = np.zeros((14, 21))
    for j in range(21):
        common[j] = (0.7 * common[j - 1] if j else 0) + rng.normal(0, scale * 0.1)
        individual[:, j] = (0.6 * individual[:, j - 1] if j else 0) + rng.normal(0, scale * 0.12, 14)
    return np.clip(np.round(base + template + common + individual, 2), 0, 180)

class SimulationClock:

    def __init__(self, points):
        self.__points = points
        self.__minutes = minute_curve(points)

    def released(self, now):
        k = max(0, min(20, (now - 600) // 30))
        return (self.__points[:, :k].copy(), k)

    def predict(self, base, rho, now):
        seen, k = self.released(now)
        return minute_curve(forecast(base, seen, rho, k))

    def actual(self):
        return self.__minutes

if __name__ == '__main__':
    # Fit the historical forecast only; route-risk models are trained separately.
    from validation.prediction_validation import prepare, OUT
    ctx, _, _, _ = prepare()
    _, base, bank, scale, rho = ctx
    np.savez(OUT / 'forecast_model.npz', base=base, bank=bank, scale=scale, rho=rho)
    print('Saved output/forecast_model.npz')

"""Section edges from self-similarity novelty (Foote), the module's one section-edge estimator.

The track's timbre (MFCC) and harmony (chroma) are pooled into ~0.37 s blocks,
compared with each other in a recurrence matrix, and a checkerboard kernel of
±12 s slides down its diagonal (`librosa.segment.recurrence_novelty`, librosa
1.1+): the curve peaks where what came before stops resembling what comes
after. Peaks at least 6 s apart with a prominence of 0.05 (curve scaled to 1)
are the edges.

Measured on a catalogue of rendered songs (47 with Suno's own section list):
against word-timed section starts it found 60% of the edges at 42% precision,
where the `agglomerative(k=8)` split it replaced found 22% at 37%; inside
instrumental stretches it found 2 of 3 of Suno's section edges. It fires about
twice per real edge, so an edge is a candidate for the ear, and `strength`
(the peak's height, 0-1) says how sharp the change is.

Needs librosa>=1.1 (Python 3.13).
"""

BLOCK_HOP = 2048
BLOCK_POOL = 4
KERNEL_S = 24.0
MIN_GAP_S = 6.0
PROMINENCE = 0.05


def novelty_edges(y, sr, *, prominence=PROMINENCE, min_gap_s=MIN_GAP_S, kernel_s=KERNEL_S):
    """[{"time_s", "strength"}] section-edge candidates for mono audio `y`, in time order.

    A track shorter than the kernel, silence, or one unchanging sound has no edges and returns [].
    """
    import librosa
    import numpy as np
    from scipy.signal import find_peaks

    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, hop_length=BLOCK_HOP)
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=BLOCK_HOP)
    n = min(mfcc.shape[1], chroma.shape[1])
    block_s = BLOCK_HOP * BLOCK_POOL / sr
    kernel = int(round(kernel_s / block_s)) | 1
    feats = np.vstack([librosa.util.normalize(mfcc[:, :n], axis=1), chroma[:, :n]])
    feats = librosa.util.sync(feats, np.arange(0, n, BLOCK_POOL), aggregate=np.median)
    if feats.shape[1] <= kernel:
        return []
    try:
        rec = librosa.segment.recurrence_matrix(feats, mode="affinity", metric="cosine", self=True)
    except librosa.util.exceptions.ParameterError:  # silence or one unchanging sound: nothing to compare
        return []
    curve = librosa.segment.recurrence_novelty(rec, n=kernel)
    peak = float(np.max(curve))
    if peak <= 0:
        return []
    curve = curve / peak
    peaks, _ = find_peaks(curve, distance=max(1, int(round(min_gap_s / block_s))), prominence=prominence)
    return [{"time_s": round(float(p * block_s), 2), "strength": round(float(curve[p]), 2)} for p in peaks]


def edges_between(edges, start_s, end_s, margin_s=1.0):
    """The edges strictly inside (start_s + margin, end_s - margin)."""
    return [e for e in edges if start_s + margin_s < e["time_s"] < end_s - margin_s]

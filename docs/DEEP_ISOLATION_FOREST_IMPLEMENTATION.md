# Deep Isolation Forest implementation
The research CPU implementation uses an ensemble of independent, optimization-free random multilayer networks, followed by isolation trees and deviation-enhanced path scoring. It follows the author's non-CERE representation-ensemble option: no autoencoder, gradient training or single ReLU-layer substitution.

Default networks have hidden widths 32 and 16 with tanh hidden activations and a 12-dimensional linear representation; four independently randomized representations are used. Each representation's mean/scale is fitted on training data and frozen before tanh normalization. Isolation tree counts are distributed across representations. Inference multiplies isolation path score by mean absolute split deviation, then averages members.

The reference implementation refits normalization on transferred batches; this implementation intentionally freezes it to avoid inference-batch dependence/leakage. It does not claim CERE acceleration, GPU execution or bit-for-bit PyTorch equivalence. Tests verify independent members, three network layers, reproducibility, batch invariance and score direction.

Source/paper: https://github.com/xuhongzuo/deep-iforest ; https://arxiv.org/abs/2206.06602


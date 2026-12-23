# Adapter-off baseline

Forge Neo 2900d594 (PyTorch 2.14.0+cu130) and ComfyUI 2c75dc1 (2.14.1+cu130) used the same local MOSS Base INT8 ConvRot, Qwen3.5 9B INT8 ConvRot and Flux2 VAE. Both rendered one prompt on two seeds without LoRAs, reference conditioning or SnapRef.

Use CPU noise, 768 × 1024, batch 1, Euler Simple, 28 steps, shift 5, CFG 4 and SLG single block 22 throughout. Disable discard penultimate sigma in Forge for a matched schedule. The test applied per-request settings and verified restoration.

| Seed | MAE | RMSE | Pixels within 8 | MAE with discard enabled | One-step decoded MAE |
|---|---:|---:|---:|---:|---:|
| 197162 | 3.44 | 12.47 | 89.70% | 4.91 | 1.01 |
| 8701426 | 8.89 | 28.19 | 75.70% | 7.00 | 1.48 |

Run `python tools/compare_rgb.py left.png right.png` with NumPy and Pillow. Metrics compare decoded RGB samples on a 0–255 scale. Within 8 counts pixels where every channel differs by at most eight levels. This is descriptive, not an acceptance threshold.

## Interpretation

- Similar pose and face on both seeds, with visible differences in jacket construction and badge details on 8701426. No cross-engine pixel match.
- Both ComfyUI replays reproduced archived RGB outputs exactly. The Forge repeat of 8701426 matched its first render exactly.
- Separate offline probes of installed sampling functions agreed on CPU noise for both seeds (1, 128, 64, 48) and all 29 sigmas. Tokenizer checks agreed on 125 positive and 32 negative IDs. These checks do not trace live inference tensors.
- One-step decoded images already differ. This includes VAE and image conversion. The cause remains open. For numerical diagnosis capture actual noise, sigmas, hidden conditioning, first denoiser output and pre-decode latent in isolated processes.
- Compare future adapter runs to the off/off pair for the same seed. Check pose, expression and design drift visually. One prompt cannot establish a general tolerance.

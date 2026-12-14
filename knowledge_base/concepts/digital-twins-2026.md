# Digital twins provided for Microscopy Hackathon 3 (2026)

Updated: 2026-12-14. Sources: https://kaliningroup.github.io/mic_hackathon_3/digital_twins/ (read 2026-12-14),
DTMicroscope repo `pycroscopy/DTMicroscope` commit `17245ba` (2025-12-17), local test run 2026-12-14.

## The four twins (official page)
| Twin | Instrument | Access | Relevant to us |
|---|---|---|---|
| DTMicroscope (UTK) | AFM + STEM; **STM is a stub** (`base/stm.py` is one comment line) | Python + Pyro5 server; Colab notebooks | AFM: yes |
| Seeing with Electrons / TEM-view (Northwestern) | TEM/STEM | MCP, Python, https://advanced-em.github.io/TEM-view/ | no |
| EDMORE (HU Berlin) | TEM/STEM, SEM | Desktop app + MCP | no |
| Virtual SEM Simulator (INL) | SEM | Web API, automated scoring, hidden ground truth | no |
The page states no registration, API keys or usage rules. The 2026 challenges are only on the Miro board
(access from 2026-12-14). No public challenge text was found.

## How DTMicroscope works
- **It replays real data; it does not simulate physics.** The server loads a pre-acquired HDF5 (sidpy/NSID)
  dataset and returns crops, lines, paths or spectra from it, optionally corrupted by artefact models.
- Server: `DTMicroscope/server/server_afm.py`, a Pyro5 object `microscope.server` on port **9092**
  (STEM: 9091). The client is `Pyro5.api.Proxy("PYRO:microscope.server@localhost:9092")`.
- Arrays come back as `(list, shape, dtype)`. Rebuild them with `np.array(a, dtype=dtype).reshape(shape)`.
- Sample dataset: `DTMicroscope/test/datasets/dset_spm1.h5`, `Compound_Dataset_1`, 5 x 5 um, 256 x 256.
  - Channels: HeightRetrace, Amplitude1/2Retrace, Phase1/2Retrace, FrequencyRetrace.
  - Plus a "Response" point cloud with 198-point spectra and 8 signals.
  - More AFM data (PTO, PZT, PMN-PT, BEPS) in `data/AFM/*.h5`; STM data in `data/STM/stm_datasets*.h5`
    (contents not inspected).

## API (verified by local run 2026-12-14)
- `initialize_microscope("AFM", data_path=...)` and `setup_microscope(data_source="Compound_Dataset_1")` load data.
- `get_dataset_info()` lists channels, signals and units.
- `x_min`, `x_max`, `y_min`, `y_max`: scan extent in m.
- `get_scan(channels=[...], modification=None|[...], direction="horizontal"|"vertical", trace="forward"|"backward")`
  returns a full image.
- `scan_individual_line(direction, coord=<m>, channels=[...], modification=...)` returns one line at a real
  coordinate.
- `scan_arbitrary_path(path_points=[[x, y], ...], channels=[...])` returns the response along a polyline.
- `scanning_emulator(scanning_rate=...)` is a line-by-line generator.
- `go_to(x, y)`, then `get_spectrum()`, returns the spectrum at the probe position.
- Artefacts (`modification`, list of `{"effect": ..., "kwargs": {...}}`, from `base/afm_artefacts.py`):
  - `real_tip`: `r_tip`, `center`. Blunt or offset tip by convolution.
  - `tip_doubling`: `r_tip` list, `center` list, `length_coef`.
  - `real_PID`: `I`, `P`, `dz` (0 = contact, > 0 = tapping), `sample_rate`, `scan_rate`. Integral-gain feedback
    lag: low I blurs, high I rings.
  - Only the first effect in the list is applied (`_apply_modification` returns inside the loop), so they
    don't stack. Not verified as intended.
  - No noise, drift, creep or hysteresis models.

### What the parameters mean (from `afm_artefacts.py`, checked by test run 2026-12-14)
- **Tip models are in kernel units, not metres.**
  - The tip is a 25 x 25 px Gaussian kernel on a 0..1 grid. On the 256 px / 5 um sample that window is about
    0.5 um, independent of scan size.
  - The Gaussian width is `w = 2*r_tip`, so `r_tip` 0.05 is sharp, 0.2 moderate, and 0.6 very blunt.
  - `center` is the apex position inside the window (default `[0.5, 0.5]`). Moving it shifts the whole image.
  - The image goes through grey-scale dilation on the 0..1-normalised image, with the kernel height scaled to
    the image's z range, then is rescaled back to metres.
- **`tip_doubling`** sums the Gaussians (`r_tip[i]`, `center[i]`), weighted by `length_coef[i]` and normalised.
  The ghost is faint in the image, but it shifts features (RMSE 27-51 nm vs clean on the sample). The bottom
  edge shows a padding artefact.
- **`real_PID`:**
  - Each line is resampled to `sample_rate/scan_rate` points (defaults 2000 Hz / 0.5 lines/s).
  - Integral memory is `buffer_length` (40), with an effective gain of `I/1e4`, scaled to match Asylum
    Research's I.
  - The tip never goes below the surface (`max(trace, ...)`). `dz` in metres adds a constant offset.
  - Sample RMSE vs clean: I=1 8.7 nm (lag), I=10 5.3 nm (best), I=50 7.4 nm (ringing). Raising `scan_rate` to
    3 Hz pushes I=10 to 8.4 nm.
- **Stacking workaround:** import `scanning`, `tip_doubling`, `real_tip`, `real_PI` from
  `DTMicroscope.base.afm_artefacts` and chain them on the clean `get_scan()` array on the client side.
  Add noise yourself.

## Starter tasks in the notebooks (`notebooks/AFM/`, Colab badges)
- 0: basic functionality.
- 1: imperfect probe. Recover the true image from tip artefacts; the clean scan is the ground truth.
- 2: PID tuning. Identify and tune the I gain from trace/retrace.
- 3: sparse scanning. Scan every n-th line or a path, then reconstruct (biharmonic inpainting baseline).
- 4: deep kernel learning, structure-property (active learning).
- `notebooks/Static Problems/`: loop fitting, SHO fitting, cathodoluminescence (static datasets).
These match 2024 starter challenges. Whether 2026 reuses them is Not verified (see Miro).

## Running locally on Windows
- Deps: `pyro5 sidpy pynsid scifireaders numba` plus the repo (`pip install <clone>` or
  `pip install git+https://github.com/pycroscopy/DTMicroscope.git`). In `environment.yml` since 2026-12-14 (pinned `17245ba`).
- **Gotcha:** the `run_server_afm` entry point shells out to `nohup ... &`, which fails on Windows. Start
  the server with `python -m DTMicroscope.server.server_afm` in its own terminal.
- Pass an absolute `data_path`. The notebooks' relative path only works from inside the repo.
- Tested 2026-12-14 in a throwaway venv (Python 3.12, numba 0.68.1, sidpy 0.12.9): load, all scan types,
  spectra and all three artefacts worked.

## Implications (proposal)
- The AFM twin is a fair test bench for control and analysis code; swap the real Naio in behind the
  same calls later.
- No STM twin is provided. That gap matches our STM simulation background; see
  [digital twin research](../sources/2026-12-11-research-digital-twins.md).

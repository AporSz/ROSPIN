# Science Framing & Methodology

## 1. Objective

Dr. Equator investigates transient single-pixel radiometric anomalies ("detector snow" caused by energetic particle single-event upsets, SEUs) in geostationary meteorological imagers during intense Solar Proton Events (SPEs) of Solar Cycle 25. By pairing native-resolution GOES-16 ($75.2^\circ\text{W}$) and GOES-18 ($137.2^\circ\text{W}$) ABI Level-1b full-disk radiance scans (`ABI-L1b-RadF`) with 1-minute GOES Space Weather Prediction Center (SWPC / NCEI L2) X-ray (`XRS`) and energetic proton (`SGPS`) fluxes, the pipeline tests:

1. Whether operational Level-1b Data Quality Flags (`DQF != 0`) capture all proton-induced pixel hits or leave unflagged bright spikes in `DQF == 0` science pixels.
2. How unflagged $>5\hat{\sigma}_{\text{MAD}}$ single-pixel outlier rates scale with $>10\text{ MeV}$, $>50\text{ MeV}$, and penetrating $>100\text{ MeV}$ integral proton fluxes across two co-observing geostationary platforms.

### Proton Penetration & Shielding Physics

The optical assembly, stray-light baffles, and cryostat/focal-plane enclosure of the GOES-16/18 Advanced Baseline Imager (ABI) present an effective shielding thickness of roughly **$2\text{–}4\text{ mm}$ aluminum equivalent** ($\approx 0.5\text{–}1.1\ \text{g cm}^{-2}$). Under standard proton stopping-power (Bethe–Bloch / CSDA range) scaling in aluminum, protons require kinetic energies of **$\gtrsim 30\text{–}50\text{ MeV}$** to penetrate through the instrument housing and reach the active detector arrays—specifically the silicon (Si) VNIR focal-plane module (`C02`, $0.64\ \mu\text{m}$) and the cooled HgCdTe longwave infrared focal-plane module (`C13`, $10.3\ \mu\text{m}$).

This shielding threshold directly explains the physical asymmetry built into our experimental controls:
- **Soft X-ray flare photons (`control_flare`, non-SPE `X4.5`):** Photons in the GOES `XRS-B` band ($0.1\text{–}0.8\ \text{nm}$, $\sim 1.5\text{–}12\text{ keV}$) have micrometer-scale attenuation lengths in optical coatings and metallic structures; they are completely absorbed by the front scan mirror, telescope optics, and spectral bandpass filters and therefore cannot generate direct focal-plane "snow."
- **Penetrating SPE protons (`event_1`–`event_3`):** Hard $>50\text{ MeV}$ and relativistic $>100\text{ MeV}$ solar energetic protons traverse the optical housing omnidirectionally and deposit localized ionizing charge tracks (single-pixel spikes at normal incidence or short multi-pixel streaks at oblique incidence) directly inside active detector depletion volumes.

---

## 2. Empirical Diagnostic: Off-Disk Space Masking (Plan B Guardrail)

### Initial Hypothesis vs. Level-1b Ground Processing Reality
An intuitive baseline for isolating pure focal-plane readout and radiation noise is to sample deep-space pixels outside Earth's limb in full-disk (`RadF`) frames. Direct inspection of GOES-16 `ABI-L1b-RadF` scans from May 10, 2024 (`2024/131/03/`, `03:00 UTC`) across Band 13 (`C13`, $10.3\ \mu\text{m}$ IR) and Band 2 (`C02`, $0.64\ \mu\text{m}$ VNIR) demonstrated that off-disk space pixels contain **no usable detector noise** in published L1b products:

- **Decoded (`mask_and_scale=True`):** 100% of off-disk corner pixels (`Rad[0:50, 0:50]`) decode to `NaN`, with `DQF = NaN`.
- **Raw unscaled (`mask_and_scale=False`):** 100% of off-disk corner pixels hold integer sentinel `_FillValue = 4095` (`int16`) and `DQF = -1` (`_FillValue = -1`).

Because NOAA's operational L1b ground segment deterministically masks off-disk space views prior to dissemination, deep-space corners cannot be used to monitor radiation-induced dark-current or SEU rates.

### Dual-Band On-Disk Dark-Target Strategy
To replace off-disk space views without introducing false positives from sharp cloud or coastline gradients, we adopt a complementary **dual-band open-ocean dark-target design**:

| Channel | Wavelength & Type | Native Grid (Full Disk) | Role in Anomaly Detection |
| :--- | :--- | :--- | :--- |
| **`C02`** (Band 2) | $0.64\ \mu\text{m}$ Visible/VNIR | $0.5\text{ km}$ $(21696 \times 21696)$ | **Primary nightside dark target.** Nightside is now classified from scan-time solar zenith angle at the stored ROI center (`SZA > 90°`); radiance standard deviation is retained as a diagnostic only. This avoids treating a low-contrast daytime scene as night based on spatial dispersion alone. |
| **`C13`** (Band 13) | $10.3\ \mu\text{m}$ Clean IR Window | $2.0\text{ km}$ $(5424 \times 5424)$ | **Continuous 24-hour thermal reference.** Provides uninterrupted 10-minute cadence across both daytime and nighttime intervals over thermally uniform tropical ocean, where smooth sea-surface temperature (SST) gradients are removed by local spatial high-pass filtering. |

---

## 3. Native-Grid Preservation, DQF Accounting, and Spike Detection

### Multi-Resolution Handling
`C02` ($0.5\text{ km}$) has $4\times$ higher linear spatial resolution—and **$16\times$ more pixels per geographic degree**—than `C13` ($2.0\text{ km}$). Cropped ROI subsets are stored and analyzed strictly on their **native ABI fixed-grid `(y, x)` scan-angle coordinates** without spatial regridding or resampling, preventing $4 \times 4$ averaging from diluting single-detector-element SEU spikes in `C02`.

### Data Quality Flag (`DQF`) Partitioning
For each cropped scan:
1. **Off-disk exclusion:** Pixels without finite radiance, finite `DQF`, or with `DQF < 0` (`-1` space fill) are excluded; joint-valid pixels define on-disk count $N_{\text{valid}}$.
2. **Operational flag tracking:** The overall flagged fraction (`dqf_nonzero_frac`) and individual flag-code fractions (`dqf_1_frac` through `dqf_4_frac`, covering conditionally usable, out-of-range, no-value, and focal-plane temperature threshold exceedance codes) are recorded over $N_{\text{valid}}$.
3. **Pre-filter masking:** Only finite `DQF == 0` pixels ($N_{\text{good}}$) are eligible for unflagged snow detection. Before applying the $3 \times 3$ spatial filter, non-`DQF == 0` pixels are filled with the scan's `DQF == 0` scene median so saturated or flagged defects cannot bleed across $3 \times 3$ neighborhoods.

### Robust $3 \times 3$ Median High-Pass & $>5\hat{\sigma}_{\text{MAD}}$ Threshold
On the median-filled radiance array $\tilde{R}$, we compute the local residual against a $3 \times 3$ neighborhood median filter:

$$r_{i,j} = \tilde{R}_{i,j} - \operatorname{Median}_{3 \times 3}(\tilde{R})_{i,j}$$

Restricting $r$ to `DQF == 0` pixels ($r_{\text{good}}$) with median $\tilde{r} = \operatorname{median}(r_{\text{good}})$, background high-frequency sensor/scene noise is estimated via the normalized Median Absolute Deviation (MAD):

$$\hat{\sigma}_{\text{MAD}} = 1.4826 \times \operatorname{median}\!\left(|r_{\text{good}} - \tilde{r}|\right)$$

Positive radiation-induced spikes are counted where $r_{\text{good}} - \tilde{r} > 5\,\hat{\sigma}_{\text{MAD}}$ (`outlier_count_5sig`). To compare `C02` ($16\times$ denser pixel grid) directly against `C13` and across slightly differing satellite viewing footprints, counts are normalized to parts per million (ppm) of unflagged pixels:

$$\text{Outlier Rate (ppm)} = \frac{N_{>5\sigma}}{N_{\text{good}}} \times 10^6$$

---

## 4. Region of Interest (ROI) & Viewing Geometry Symmetry

The geographic ROI is locked in `config/config.yaml` to **`lat: [-5.0°, +5.0°], lon: [-110.0°, -100.0°]`** in the eastern-central equatorial Pacific:

- **Landmass and island avoidance:** Shifting west of $[-95^\circ, -85^\circ]$ excludes the Galápagos Archipelago ($1.4^\circ\text{S}–1.7^\circ\text{N}$, $92.0^\circ\text{W}–89.2^\circ\text{W}$), volcanic orographic cloud wakes, and South American coastal upwelling fronts, keeping every pixel $>1{,}000\text{ km}$ from land.
- **Symmetric geostationary viewing geometry & slant path:** Centered at $(0^\circ\text{N}, 105^\circ\text{W})$, the ROI sits nearly equidistant in longitude between GOES-16 East ($75.2^\circ\text{W}$, $|\Delta\lambda| \approx 29.8^\circ$) and GOES-18 West ($137.0^\circ\text{W}$ operational slot; ABI fixed-grid origin $137.2^\circ\text{W}$, $|\Delta\lambda| \approx 32.0^\circ$). Both spacecraft observe the ROI center at a **$\sim 34^\circ$ viewing zenith angle** ($\theta_v \approx 34^\circ$), yielding a matched slant-path factor **$\sec(\theta_v) \approx 1.21$** across atmospheric optical depth and instrument viewing/shielding geometry (fixed-grid scan angles $|x| \in [0.073, 0.104]\text{ rad}$).
- **Local solar midnight & SPE peak alignment:** Local solar midnight at $105^\circ\text{W}$ occurs at **`07:00 UTC`**, placing the `SZA > 90°` nightside window (~`01:00–13:00 UTC`, with deep astronomical darkness `SZA > 105°` across ~`02:00–12:00 UTC`) squarely across the May 11, 2024 `02:00–10:00 UTC` Ground Level Enhancement (GLE #74) and S2–S3 proton peak.

---

## 5. Event & Control Windows

All five analysis intervals span **24 hours (144 full-disk 10-minute ABI cadences)** in UTC, pairing Solar Proton Event (SPE) storms against both a strong **non-SPE X-class flare negative control** (testing prompt X-ray/EUV photons without energetic protons) and a **pre-storm solar-quiet baseline**:

| Key | UTC Start | UTC End | Space-Weather Context |
| :--- | :--- | :--- | :--- |
| **`event_1`** | `2024-05-10T18:00:00Z` | `2024-05-11T18:00:00Z` | **AR3664 May 2024 Superstorm & GLE #74 (`X5.8`):** Captures the sharp $\ge 100\text{ MeV}$ relativistic proton surge (`0.47 pfu` SGPS L2 peak at `06:19 UTC`) and $\ge 10\text{ MeV}$ storm (`79.6 pfu` at `09:13 UTC`). |
| **`event_2`** | `2024-05-14T12:00:00Z` | `2024-05-15T12:00:00Z` | **AR3664 Extreme `X8.7` Western-Limb Flare & Elevated SEP Tail:** Covers the Cycle-25 peak `X8.7` flare (`2024-05-14T16:51Z`) embedded in a `46.4 pfu` ($\ge 10\text{ MeV}$) elevated proton tail. |
| **`event_3`** | `2024-06-08T00:00:00Z` | `2024-06-09T00:00:00Z` | **AR3697 June 2024 High-Fluence Proton Storm (`M9.8`):** Driven by returning region AR3664/3697, reaching `665.1 pfu` ($\ge 10\text{ MeV}$) and `19.7 pfu` ($\ge 50\text{ MeV}$) in GOES-16 SGPS L2—the highest proton fluence of 2024. |
| **`control_flare`** | `2024-05-05T18:00:00Z` | `2024-05-06T18:00:00Z` | **AR3663 `X4.5` Non-SPE Negative Control:** Intense `X4.5` X-ray flare ($4.46 \times 10^{-4}\ \text{W m}^{-2}$ at `2024-05-06T06:35Z`, during ROI nightside) with flat galactic cosmic-ray proton background ($\le 0.75\text{ pfu}$ at $\ge 10\text{ MeV}$), isolating photon effects from proton hits. |
| **`baseline`** | `2024-05-01T18:00:00Z` | `2024-05-02T18:00:00Z` | **Pre-Storm Solar-Quiet Control:** Matched early-May solar declination, seasonal SST structure, and `18:00Z–18:00Z` diurnal phase prior to AR3664's eruptive sequence ($\le 0.86\text{ pfu}$ at $\ge 10\text{ MeV}$). |

---

## 6. Space-Weather Ground Truth & Statistical Controls

- **X-ray and energetic proton drivers (`src/ingestion/fetch_swpc_flux.py`):** 1-minute GOES-16 L2 `xrsf-l2-avg1m_science` (`xrsa_flux`, `xrsb_flux` gated on `xrsb_flag == 0`) and `sgps-l2-avg1m` proton fluxes. The SGPS `AvgIntProtonFlux` channel is **>500 MeV**, not >100 MeV. For each sensor independently, the code treats broad overlapping differential channels as samples at their geometric-mean energies, linearly interpolates flux in energy, integrates from 10/50/100 MeV through 500 MeV, holds the highest differential sample constant to 500 MeV, adds the measured >500 MeV integral channel, and then averages the sensor-level estimates. These are reconstructed estimates with an explicit high-energy extrapolation, not directly measured >10/>50/>100 integral channels.
- **Autocorrelation-aware inference (`src/analysis/stats.py`):** Because magnetospheric particle fluxes and 10-minute cloud/radiance series exhibit strong serial autocorrelation, naive *i.i.d.* *p*-values inflate significance. Associations and event-minus-baseline differences are evaluated with lag cross-correlation, moving block bootstrap confidence intervals, and circular time-shift permutation tests that preserve exact power spectra.

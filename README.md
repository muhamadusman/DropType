<div align="center">

# DropType

**Reading the blood group from a photo of a slide test**

![Python](https://img.shields.io/badge/Python-3.9%2B-3776ab?logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5.1-5c3ee8?logo=opencv&logoColor=white)
[![License: MIT](https://img.shields.io/badge/License-MIT-2ea44f)](LICENSE)

[Overview](#overview) · [Samples](#samples) · [Results](#results) · [Repository structure](#repository-structure) · [Getting started](#getting-started) · [Data](#data) · [Citation](#citation)

</div>

## Overview

In a slide test, one drop of blood is mixed with each reagent. The red cells clump where the matching antigen is present, and the pattern of clumped and smooth drops gives the ABO and Rh group. DropType reads that pattern from a color photo, with classical image processing only.

1. **Find the blood.** Subtract green from red, threshold, and clean up with a morphological opening.
2. **Separate the drops.** Count white pixels per column. The derivative of this histogram shows where each drop starts and ends.
3. **Judge each drop.** Measure the fine contrast inside the drop, called grain here. Clumped drops are grainy, smooth drops are not.
4. **Look up the group.** Anti-A, Anti-B and Anti-D give the blood group. An Anti-A,B drop, if there is one, serves as a check.

<p align="center">
  <img src="images/droptype_architecture.png" width="900" alt="Pipeline in six panels: photo of four drops, thresholded red minus green, white pixels per column cut into four drops, fine contrast in each drop, grain of 36.0, 1.5, 40.7 and 7.9 against a threshold of 2.8, and the reading clumped, smooth, clumped, clumped, which gives A+.">
</p>

This follows our C-CODE 2017 paper, now on public data. Steps 1 and 3 were changed: the paper uses the HSV value channel, and judges a drop by its white area and number of objects. [`METHOD.md`](METHOD.md) lists what was kept, what was changed and why.

> [!IMPORTANT]
> This is research code. It is not a medical device and must not be used to choose blood for a transfusion.

## Samples

An A+ slide. The Anti-D drop on the right is only finely clumped, so it looks solid after thresholding, but its grain gives it away:

<p align="center">
  <img src="results/figures/A_post_15_1.png" width="620" alt="Photo of four blood drops above its thresholded version. Anti-A, Anti-A,B and Anti-D are read as clumped and Anti-B as smooth, which gives A+.">
</p>

The one misread photo: a reflection on the smooth Anti-B drop is taken for clumping.

<p align="center">
  <img src="results/figures/A_post_18_2.png" width="620" alt="Photo of four pale blood drops above its thresholded version. The Anti-B drop has two bright reflections and is wrongly read as clumped, which gives AB+ instead of A+.">
</p>

More examples are in [`results/figures`](results/figures).

## Results

**Outside test.** 565 photos from another laboratory, never used to design or tune anything. All settings come from the first dataset. The range is the 95% confidence interval.

| Method | Blood group correct | Drops: sensitivity | Drops: specificity |
| --- | :---: | :---: | :---: |
| Paper's rule, published thresholds, drops cut out by hand | 89 / 565 = 0.16 (0.13–0.19) | 0.24 | 1.00 |
| Paper's rule, refitted thresholds, drops cut out by hand | 471 / 565 = 0.83 (0.80–0.86) | 0.97 | 0.91 |
| **DropType**, whole photo | **552 / 565 = 0.98** (0.96–0.99) | 0.99 | 0.99 |

The photos show a dark floor around the tile, which the paper's threshold takes for blood. The paper's rule was therefore given the drops from the hand-drawn boxes of the dataset. Without that help it reads at most 24 photos correctly.

**First dataset.** 99 photos of 28 slides, on which DropType was designed. Fitted thresholds were always tested on slides they had not seen.

| Method | Photos correct | Slides correct | Drops: sensitivity | Drops: specificity |
| --- | :---: | :---: | :---: | :---: |
| Paper's rule, published thresholds | 17 / 99 | 5 / 28 (0.08–0.36) | 0.37 | 0.96 |
| Paper's rule, refitted thresholds | 79 / 99 | 19 / 28 (0.49–0.82) | 0.88 | 0.91 |
| **DropType** | **98 / 99** | **28 / 28** (0.88–1.00) | 1.00 | 0.99 |

The paper reported 79 of 80 private photos correct (0.99).

**Known limits.**

- **Dark clots in the blue Anti-A drop.** Red minus green misses part of them. This caused 9 of the 13 errors of the outside test, eight of them A+ read as O+.
- **Very pale or gray drops** may not be found. This happened in 2 of the 565 photos.
- **Few photos of the rare groups.** The outside test has only 4 B− photos, all of one slide. Other slides were also photographed more than once, so the true uncertainty is larger than the ranges suggest.
- **Order of the reagents.** The program must be told the order of the drops from left to right.

## Repository structure

| Path | Contents |
| --- | --- |
| [`droptype.py`](droptype.py) | The image processing steps, the paper's rule and the grain measure |
| [`run_all.py`](run_all.py) | Scores all methods, and writes the tables and figures |
| [`test_mendeley.py`](test_mendeley.py) | Outside test with fixed settings |
| [`type_slide.py`](type_slide.py) | Reads your own slide photos |
| [`download_data.py`](download_data.py) | Downloads the public dataset |
| [`labels.csv`](labels.csv) | The 104 different photos, with slide number, reagent order and label corrections |
| [`METHOD.md`](METHOD.md) | Method, settings, checks and data problems |
| [`images`](images) | Pipeline figure (PNG and PDF) and the script that draws it |
| [`results`](results) | Sample figures and result tables |

## Getting started

### Install

```bash
git clone https://github.com/muhamadusman/DropType.git
cd DropType
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Reproduce the results

The first dataset is small (17 MB), and the run takes well under a minute on a laptop:

```bash
python download_data.py
python run_all.py
```

For the outside test, download the [Mendeley dataset](https://data.mendeley.com/datasets/8m548j9m76/2) (283 MB) in a browser and unpack it, including the two zip files inside:

```bash
cd data
unzip "Blood group slide image dataset.zip"
cd "Blood group slide image dataset"
unzip "Original Dataset.zip" -d "Original Dataset"
unzip labels.zip -d labels
cd ../..
python test_mendeley.py "data/Blood group slide image dataset"
```

Results are written to `results/` and replace the ones there.

### Read your own photos

Place the drops side by side on a plain white surface, avoid reflections, and give the reagents from left to right:

```bash
python type_slide.py slide.jpg --order A B D
```

| Option | Default | Description |
| --- | --- | --- |
| `--order` | `A B AB D` | Reagents from left to right. `AB` is the Anti-A,B drop and can be left out |
| `--grain` | `2.8` | Drops with at least this grain count as clumped |

## Data

The datasets are not included.

| Dataset | Contents | License |
| --- | --- | --- |
| [ABO-BTI](https://doi.org/10.5281/zenodo.16971046) | Slide tests from two hospitals in Annaba, Algeria, with Anti-A, Anti-B, Anti-A,B and Anti-D. 432 files, but only 104 different photos of 29 slides | CC BY 4.0 |
| [Blood group slide image dataset](https://doi.org/10.17632/8m548j9m76.2) | Outside test: 565 different photos with Anti-A, Anti-B and Anti-D, and a box around each drop | CC BY 4.0 |

## Citation

If you use this code in your research, please cite the paper and this repository:

```bibtex
@inproceedings{yamin2017blood,
  title     = {Image processing based detection \& classification of blood group using color images},
  author    = {Yamin, Abubakar and Imran, Faisal and Akbar, Usman and Tanvir, Syed Hassan},
  booktitle = {International Conference on Communication, Computing and Digital Systems (C-CODE)},
  pages     = {293--298},
  year      = {2017},
  doi       = {10.1109/C-CODE.2017.7918945}
}

@software{akbar2026droptype,
  title  = {DropType},
  author = {Akbar, Muhammad Usman},
  year   = {2026},
  url    = {https://github.com/muhamadusman/DropType}
}
```

## License

Released under the [MIT License](LICENSE). The sample photos come from ABO-BTI (CC BY 4.0); see [`results/LICENSE-ABO-BTI`](results/LICENSE-ABO-BTI).

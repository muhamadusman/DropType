# Method

Replication on public data of A. Yamin, F. Imran, U. Akbar and S. H. Tanvir, "Image processing based detection &
classification of blood group using color images", C-CODE 2017, pp. 293-298. Section numbers refer to the paper.

## 1. What the paper says, and where it is in the code

| Section | Content | Code |
|---|---|---|
| III-B, Algorithm 1 | Resizing | `load` |
| III-B1, Algorithm 1 | Complement of the photo, HSV, value channel | `value_channel` |
| III-B2 | Global threshold | `binarize` |
| III-B3, Algorithm 1 | Opening with a disk, removal of small objects | `binarize` |
| III-B4 | Vertical histogram, smoothing by dilation, first derivative | `histogram` |
| III-B5 | One crop per drop, between a rise and the next fall | `find_columns`, `process` |
| III-C, Algorithm 2 | White area and number of objects. Clumped if objects >= 5 and area < 13000 | `paper_rule` |
| Table III | Pattern of clumped drops to blood group | `blood_group` |
| IV | 80 private photos, 10 per group; 79 read correctly | ABO-BTI, `run_all.py` |

The last row of Table III lists 1-1-1 as "not valid", although the same pattern is AB+ two rows above. Algorithm 2
reads it as AB+, and so does this code.

## 2. What differs or was left open

| Point | Choice |
|---|---|
| Working size | Not given in the paper. 1280 px wide, the size of the ABO-BTI photos. In the value channel, smooth drops then cover about 13,000 to 72,000 px, against 19,000 to 49,000 in Table I |
| Threshold level | Not given. Otsu's method. The refitted version of the paper's rule may raise it by up to 40% |
| Opening, small objects | Disk of radius 1; objects under 10 px are removed |
| Smoothing of the histogram | Dilation over 31 columns, less if neighboring drops run into each other. Ranges under 40 columns are splashes |
| Number of drops | Four instead of three: ABO-BTI also has an Anti-A,B drop. It is not needed for the group and serves as a check |
| Channel | **Changed.** Red minus green instead of the value channel. Shadows, black borders and the blue and yellow reagents have little red minus green, so they do not end up in the binary image |
| Decision per drop | **Changed.** Grain instead of area and objects, see below |

**Grain.** The value channel is blurred with a Gaussian (sigma 4 px), and the absolute difference to the original
shows fine detail. Grain is the 75th percentile of this difference inside the drop. "Inside" is the convex hull of the
blood, shrunk by 8 px so that the rim does not count. A drop is clumped if its grain is at least 2.8.

**Why not area and objects.** Finely clumped drops merge into one solid object at a normal threshold. Large
clumped drops cover more than 13,000 px, and heavily clumped ones can form a few big clots instead of many pieces.

## 3. Data

ABO-BTI lists 54 photos for each of the eight groups. The files show much less than that:

| Group | Files | Different photos | Slides |
|---|:---:|:---:|:---:|
| O- | 54 | 11 | 4 |
| O+ | 54 | 31 | 8 |
| A- | 54 | 4 | 1 |
| A+ | 54 | 21 | 7 |
| B- | 54 | 7 | 2 |
| B+ | 54 | 17 | 6 |
| AB- | 54 | 6 | 2 |
| AB+ | 54 | 7 | 2 |
| **All** | **432** | **104** | **29** |

The counts use the folders of the dataset. Three slides have photos in two folders, so the last column adds up to 32.

- **Copies.** 328 files are byte-for-byte copies of another file. Each photo is used once.
- **Several photos of one slide.** Photos were grouped into slides by eye, from the outlines of the drops and the splashes. A random split would put the same slide into training and test. Published results on all 432 files should be read with this in mind.
- **Wrong label.** `O_post_14_1` to `O_post_14_3` show slides 17 and 18, which are also filed under A+. The Anti-A drop has clearly clumped, so they are scored as A+.
- **Two labels for one slide.** Slide 11 is filed under O- (`O_neg_15_*`) and O+ (`O_post_16_1`, `O_post_16_3`). The Anti-D drop is smooth in the first photos and slightly grainy in the others, which looks like a slow reaction. These five photos are not scored.
- **Reversed slides.** Slides are read as Anti-A, Anti-B, Anti-A,B, Anti-D from left to right. Six photos are the other way round. For two of them (`AB_neg_11_1`, `AB_neg_14_1`) the blue Anti-A drop and the other photos of the slide show it. For the other four (`O_post_12_*`, `B_post_11_2`) the order was inferred from the label, so their blood group is not an independent test.

This leaves 99 photos of 28 slides. All corrections are in `labels.csv`.

## 4. Scoring

- **Fitted thresholds** are tested on slides they have not seen: one slide is left out, the thresholds are fitted on the others, and the photos of the left-out slide are read. This is repeated for every slide.
- **Photos** are correct if the whole blood group is correct. A photo whose drops cannot be found counts as wrong, and so do all its drops.
- **Slides** are correct if more than half of their photos are. Ranges are 95% Wilson intervals over slides.
- **Sensitivity and specificity** are given per drop: clumped drops found, and smooth drops recognized. The paper gives them per photo, from a table in which each photo is counted once as a match and once as a mismatch, so they are not comparable.

`results/metrics.csv` also has the red channel together with the paper's rule. The channel alone does not help. The
gain comes from the grain.

## 5. Checks

- **Design on the same photos.** Channel, grain measure and percentile were chosen after looking at all photos. Only the threshold was fitted without the test slide. Section 6 has an outside test.
- **Margin.** Apart from the photo with the reflection, the largest grain of a smooth drop is 2.2 and the smallest of a clumped drop is 3.7.
- **Slide 11.** The photos filed under O- are read as O-, and the later ones as O+.

## 6. Outside test

[Blood group slide image dataset](https://doi.org/10.17632/8m548j9m76.2) (Koppuravuri and Mudigonda, Mendeley Data,
CC BY 4.0): 565 photos with Anti-A, Anti-B and Anti-D drops, the same three as in the paper. No two files are the same,
but some slides were photographed several times, and the dataset does not say which.

- **Nothing was changed** in `droptype.py` for this test. The grain threshold and the refitted thresholds of the paper's rule are those fitted on ABO-BTI.
- **Order.** The class of each labeled box gives the reagent. It is Anti-A, Anti-B, Anti-D from left to right in all photos.
- **Finding the drops.** 97% of the drops are found with an overlap (intersection over union) above 0.5 with the labeled box.
- **Paper's rule.** The complement turns the dark floor around the tile into "blood". For a fair comparison, everything outside the labeled boxes was painted in the color of the tile. `results/mendeley_summary.json` has the results with and without this help.

| Group | Photos | Read correctly | Errors |
|---|:---:|:---:|---|
| O- | 28 | 26 | 2 not read: the Anti-A drop is too gray |
| O+ | 163 | 161 | 2 read as A+: compact spot in a smooth Anti-A drop |
| A- | 25 | 25 | |
| A+ | 122 | 114 | 8 read as O+: dark clots in the blue Anti-A drop partly missed |
| B- | 4 | 4 | |
| B+ | 148 | 148 | |
| AB- | 22 | 22 | |
| AB+ | 53 | 52 | 1 read as B+: same as for A+ |

The errors were left as they are. Correcting them on these photos would turn the outside test into a tuning set.

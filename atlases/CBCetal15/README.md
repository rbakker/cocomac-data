# PHT00 (Calabrese et al. 2015) in NMT v2 sym

The atlas of Paxinos et al. (2000), CoCoMac map PHT00, as drawn by Calabrese et al. (2015) in their label volume of the
rhesus brain (CBCetal15), fitted to NMT v2 sym. This folder also holds the names of those labels, which the tools use
to relate PHT00 sites to labels.

## Files

| file | content |
|---|---|
| `PHT00_labels_in_NMTv2sym_left.nii.gz` | the label volume: NMT v2 sym grid (256 x 312 x 200, 0.25 mm), left hemisphere only, 0 outside; 241 labels, cortex and subcortex, with the values of the Calabrese et al. volume |
| `PHT00_labels.txt` | ITK-SNAP label table of these 241 values, `"<acronym>: <name>"` |
| `index2acr.json`, `acr2full.json`, `rgb2acr.json`, `acr2parent.json` | the Calabrese et al. labels: value to acronym, acronym to full name and to colour, and the hierarchy above the labels |
| `pht00_anchor_pairs.txt` | the anchor pairs of the fit: PHT00 labels (or unions) and the CHARM or SARM regions they should land on, with the history of the set |
| `qc.json` | the settings of the fit and its quality measures |

## How it was made

`tools/fit_label_volume.py`, with the settings in `qc.json`:

    python tools/fit_label_volume.py civm_rhesus_v1_labels.nii.gz NMT_v2.0_sym atlases/CBCetal15 --tag PHT00 \
        --names atlases/CBCetal15 --pairs atlases/CBCetal15/pht00_anchor_pairs.txt --cortex-labels 77,84-239 \
        --src-midline -0.075 --edges --max-ratio 1.5 --src-mri civm_rhesus_v1_b0.nii.gz --mri-weight 1 \
        --save-channels

Inputs from outside this repository: the label volume and the b0 MRI of Calabrese et al. 2015 (the file names are
those of their distribution), and the NMT v2 sym folder with its masks, segmentation and the CHARM and SARM volumes.

The source covers both hemispheres; the left half is used. Its values 77 and 84 to 239 are cortex, the others are
brain. An affine from the b0 against the NMT template (mutual information) places it; a SyN registration then matches
four kinds of maps:
- the tissue without CSF;
- the cortex;
- the inner edge of the ribbon;
- each anchor area,

all as capped signed distance maps, with the anchors together weighted 3 and the b0 against the template as an extra
channel. A pair is an anchor only if its volume ratio is within 1.5 of the cortex's: 53 of the 86 pairs, 20 of them
SARM.

The fit was run on 15 Dec 2026 with the predecessor of `fit_label_volume.py`. It had no fixed ANTs seed and sampled
a fifth of the voxels at random for the affine (the script now samples all, with `--seed 1`). A rerun with these
settings comes close to this volume but is not identical.

## Quality

- Dice with the NMT v2 sym brain mask 0.952, with its cortex mask 0.926.
- Median Dice of the 53 anchors: 0.687. Highest: putamen 0.94, caudate 0.90; lowest: Gu/G 0.37, AA 0.42, MST 0.43,
  V3D 0.45.
- No anchor's centre lies more than 4 mm from its target's.

`qc.json` has the Dice and centre distance of every anchor.

## Use in CoCoMac

- `tools/volume_relations.py` relates the PHT00 sites to CHARM and SARM regions by overlap (PDC_Relation V).
- `tools/make_atlas_papers.py` turns the anchor pairs into relations of the CHARM and SARM documents (PDC_Relation P).
- `tools/pht00_level5.py` and `tools/make_pht00ctx.py` read the labels for the PHT00ctx grouping.

`atlases/PHT00_label_names.csv` names the sites whose label is spelled differently. `atlases/volume_skip.csv` lists
the areas whose fitted volume is not used, because Paxinos et al. draw their borders differently from Saleem and
Logothetis: 44, TF, TFL, TFM, TFO, TH, Tho, PFCx, 31, 25, and 10 with 10D, 10M and 10V.

## Licence

<!-- to be filled in -->

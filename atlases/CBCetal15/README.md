# PHT00 (Calabrese et al. 2015) in NMT v2 sym

The atlas of Paxinos et al. (2000), CoCoMac map PHT00, as drawn by Calabrese et al. (2015) in their label volume of the
rhesus brain (CBCetal15), fitted to NMT v2 sym.

## Files

| file | content |
|---|---|
| `PHT00_labels_in_NMTv2sym_left.nii.gz` | the label volume: NMT v2 sym grid (256 x 312 x 200, 0.25 mm), left hemisphere only, 0 outside; 241 labels, cortex and subcortex, with the values of the Calabrese et al. volume |
| `PHT00_labels.txt` | ITK-SNAP label table of all 278 Calabrese et al. labels, `"<acronym>: <name>"`; the tools read the acronyms from it to relate PHT00 sites to labels |
| `pht00_anchor_pairs.txt` | the anchor pairs of the fit: PHT00 labels (or unions) and the CHARM or SARM regions they should land on, with the history of the set |
| `qc.json` | the settings of the fit and its quality measures |

## How it was made

`tools/fit_label_volume.py`, with the settings in `qc.json`:

    python tools/fit_label_volume.py civm_rhesus_v1_labels.nii.gz NMT_v2.0_sym atlases/CBCetal15 --tag PHT00 \
        --names civm_index2acr.json --pairs atlases/CBCetal15/pht00_anchor_pairs.txt --cortex-labels 77,84-239 \
        --src-midline -0.075 --edges --max-ratio 1.5 --src-mri civm_rhesus_v1_b0.nii.gz --mri-weight 1 \
        --save-channels

Inputs from outside this repository: the label volume and the b0 MRI of Calabrese et al. 2015, with the tables of
their labels beside them (`civm_index2acr.json`: value to acronym; `civm_acr2full.json`, `civm_rgb2acr.json`:
acronym to full name and to colour; `civm_acr2parent.json`: the hierarchy above the labels, for the region table),
and the NMT v2 sym folder with its masks, segmentation and the CHARM and SARM volumes.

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

The run used ANTs seed 1 and sampled every voxel in the affine, so a rerun with these settings should give the same
volume. (It replaced the fit of 15 Dec 2026, made with the predecessor of the script without a fixed seed: 99% of the
labelled voxels kept their label, and five volume relations changed at the 70% threshold.)

## Quality

- Dice with the NMT v2 sym brain mask 0.952, with its cortex mask 0.926.
- Median Dice of the 53 anchors: 0.686. Highest: putamen 0.94, caudate 0.90; lowest: Gu/G 0.36, AA 0.43, MST 0.43,
  V3D 0.45.
- No anchor's centre lies more than 4 mm from its target's.

`qc.json` has the Dice and centre distance of every anchor.

## Use in CoCoMac

- `tools/volume_relations.py` relates the PHT00 sites to CHARM and SARM regions by overlap (PDC_Relation V).
- `tools/make_atlas_papers.py` turns the anchor pairs into relations of the CHARM and SARM documents (PDC_Relation P).
- `tools/pht00_level5.py` and `tools/make_pht00ctx.py` read the labels for the PHT00ctx grouping;
  `tools/pht00ctx_volumes.py` makes the PHT00ctx volumes (`atlases/PHT00ctx/`) from this one.

`atlases/PHT00_label_names.csv` names the sites whose label is spelled differently. `atlases/volume_skip.csv` lists
the areas whose fitted volume is not used, because Paxinos et al. draw their borders differently from Saleem and
Logothetis: 44, TF, TFL, TFM, TFO, TH, Tho, PFCx, 31, 25, and 10 with 10D, 10M and 10V.

## Licence

<!-- to be filled in -->

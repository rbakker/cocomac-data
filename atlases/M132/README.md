# M132 in NMT v2 sym

The 91 cortical areas of the M132 map of Markov et al. (2014), CoCoMac map MERetal14, as a label volume in
NMT v2 sym.

## Files

| file | content |
|---|---|
| `M132_labels_in_NMTv2sym_left.nii.gz` | the label volume: NMT v2 sym grid (256 x 312 x 200, 0.25 mm), left hemisphere only, 0 outside the cortex; the values of the M132 volume |
| `M132_labels.txt` | ITK-SNAP label table, `"<acronym>: <name>"` in CoCoMac spelling |
| `m132_anchor_pairs.txt` | the anchor pairs of the fit: M132 areas (or unions) and the CHARM regions they should land on, with the reasons for the set |
| `qc.json` | the settings of the fit and its quality measures |

## How it was made

`tools/fit_label_volume.py`, with the settings in `qc.json`:

    python tools/fit_label_volume.py MERetal14.nii.gz NMT_v2.0_sym atlases/M132 --tag M132 \
        --names atlases/M132_labels.json --pairs atlases/M132/m132_anchor_pairs.txt --save-channels

Inputs from outside this repository: the M132 label volume `MERetal14.nii.gz` (Scalable Brain Atlas) and the NMT v2
sym folder with its masks and the CHARM and SARM volumes.

Every label is cortex. An affine fit of the cortex masks places the volume. A SyN registration then matches the
cortex and each anchor area, as capped signed distance maps, with the anchors together weighted 3 against 1 for the
cortex. A pair is an anchor only if its volume ratio is within 1.33 of the cortex's: 39 of the 67 pairs. The run used
ANTs seed 1 and sampled every voxel in the affine, so a rerun with these settings should give the same volume.

## Quality

- Dice with the NMT v2 sym cortex mask 0.908 (0.744 after the affine step alone).
- Median Dice of the 39 anchors: 0.77. Highest: F3/SMA 0.91, TEpd 0.89; lowest: FST 0.32, area 10 0.57.
- One anchor's centre lies more than 4 mm from its target's: FST (4.1 mm).

`qc.json` has the Dice of every anchor and, for every M132 area, the CHARM regions it lands on.

## Use in CoCoMac

- `tools/place_injection.py` reads the injected M132 area at a coordinate.
- `tools/volume_relations.py` relates the M132 sites to CHARM and SARM regions by overlap (PDC_Relation V).
- `tools/make_atlas_papers.py` turns the anchor pairs into relations of the CHARM document (PDC_Relation P).

## Licence

<!-- to be filled in -->

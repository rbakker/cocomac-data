# FV91 in NMT v2 sym

The cortical areas of Felleman and Van Essen (1991), CoCoMac map FV91, as label volume in NMT v2 sym. The map is
the FV91 parcellation that comes with the Yerkes19 surface atlas (`R.FV91.vol.nii.gz`, right hemisphere, 0.5 mm
cortical ribbon), fitted to the NMT v2 sym cortex with the CHARM areas as guide.

## Files

| file | content |
|---|---|
| `FV91_labels_in_NMTv2sym_left.nii.gz` | the label volume: NMT v2 sym grid (256 x 312 x 200, 0.25 mm), left hemisphere only, 0 outside the FV91 areas; 81 areas, values 182 to 263 |
| `FV91_labels.txt` | ITK-SNAP label table of these 81 values, `"<acronym>: <name>"` as in Yerkes19's FV91 table; the values are Yerkes19's |
| `fv91_anchor_pairs.txt` | the anchor pairs of the fit: FV91 areas (or unions) and the CHARM regions they should land on, with the evidence for each pair |
| `qc.json` | the settings of the fit and its quality measures |

## How it was made

`tools/fit_label_volume.py`, with the settings in `qc.json`:

    python tools/fit_label_volume.py R.FV91.vol.nii.gz NMT_v2.0_sym atlases/FV91 --tag FV91 \
        --names FV91_itksnap.txt --pairs atlases/FV91/fv91_anchor_pairs.txt \
        --init-warp YRK_to_NMTv2.0-sym_CompositeWarp.nii.gz --contacts none --check-every 0 --max-ratio 4

Inputs from outside this repository:

- `R.FV91.vol.nii.gz` and `FV91_itksnap.txt`: the FV91 volume of the Yerkes19 atlas and its label table;
- `YRK_to_NMTv2.0-sym_CompositeWarp.nii.gz`: the warp from Yerkes19 to NMT v2 sym, applied first;
- `NMT_v2.0_sym`: the NMT v2 sym template folder, with its cortex mask and the CHARM and SARM label volumes.

The source is first brought to NMT v2 sym with the composite warp and mirrored to the left hemisphere. An affine fit of
the cortex masks and a SyN registration then follow. The SyN registration works on distance maps of the cortex and of
the anchor areas, the anchors together weighted 3 against 1 for the cortex. Each anchor pairs an FV91 area, or a union of areas, with the
CHARM region it should land on. A pair is used only where the name or a stated CoCoMac relation and the overlap with
M132 on the Yerkes19 surface agree (see the header of `fv91_anchor_pairs.txt`).

The pairs file lists 18 pairs; the fit used 17. `FEF = CHARM area_8Ad+area_8Av` was left out by `--max-ratio 4`: the
CHARM target is a quarter of the size of FV91's FEF, after correction for the overall cortex volume ratio.

## Quality

- Dice of the fitted cortex with the NMT v2 sym cortex mask: 0.887 (0.764 after the affine step alone).
- Median Dice of the 17 anchor pairs: 0.641. Highest: CITd/TEpd 0.91, V1 0.84; lowest: MT 0.40, TH+TF 0.41.
- Pairs whose centres lie more than 4 mm apart after the fit: one, area 4 and M1 (5.7 mm).

`qc.json` has the Dice of every pair and, for every FV91 area, the CHARM regions it lands on.

## Use in CoCoMac

`tools/volume_relations.py` reads both files (`--fv91`, `--fv91-lut`) to relate the FV91 sites to CHARM and SARM
regions by overlap (PDC_Relation V; see "Relations derived from the atlas volumes" in the main README). The areas the
fit does not place reliably are excluded in `atlases/volume_skip.csv`: FST, MSTl and V4t, which are shifted along
the STS fundus; VIP, which lands in LIPv; PO, MDP, PIP and FEF, which are scattered; and 35, 36, TH, Ri, STPa, STPp and
46.

## Licence

Free to use and redistribute, on condition that you cite the sources below and this repository (CoCoMac, https://github.com/rbakker/cocomac-data). For non-academic use, check the terms of the original sources.

- Felleman DJ, Van Essen DC (1991) Distributed hierarchical processing in the primate cerebral cortex. Cereb Cortex 1:1-47. doi:10.1093/cercor/1.1.1 (the FV91 areas)
- Van Essen DC, Glasser MF, Dierker DL, Harwell J (2012) Cortical parcellations of the macaque monkey analyzed on surface-based atlases. Cereb Cortex 22:2227-2240. doi:10.1093/cercor/bhr290 (FV91 on the atlas surface)
- Donahue CJ, Sotiropoulos SN, Jbabdi S, et al. (2016) Using diffusion tractography to predict cortical connection strength and distance: a quantitative comparison with tracers in the monkey. J Neurosci 36:6758-6770. doi:10.1523/JNEUROSCI.0493-16.2016 (the Yerkes19 atlas; original source: BALSA, https://balsa.wustl.edu/reference/976nz)
- Jung B, Taylor PA, Seidlitz J, et al. (2021) A comprehensive macaque fMRI pipeline and hierarchical atlas. NeuroImage 235:117997. doi:10.1016/j.neuroimage.2021.117997 (NMT v2, CHARM)
- Seidlitz J, Sponheim C, Glen D, et al. (2018) A population MRI brain template and analysis tools for the macaque. NeuroImage 170:121-131. doi:10.1016/j.neuroimage.2017.04.063 (NMT)

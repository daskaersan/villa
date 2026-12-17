"""Bars for the two extra controls (frozen in roadmaps/r4/PREREG.md before any new model was scored).

shifted_label: the host's stroke mask is rolled by half a window (3 fixed shifts, AUC averaged), so it no longer lies on
  the pasted strokes. A model that reads the strokes should lose its ink-over-sham advantage there.
  OK if  ink beats sham (shifted) in fewer hosts than the E2 bar  AND  shifted gap <= max(0.01, 0.5 x true gap).
reversed_stack: the ink and sham stacks are fed with the layer order flipped. A model that reads thin ink ON the written
  face should lose most of its ink-over-sham advantage.  OK if  reversed gap <= 0.5 x forward gap.
  This bar is only applied if it held on the calibration case (ink_canonical_2um, the 2026-12-13 known-good result);
  REV_FAIR records that calibration. If it did not hold there, the reversed control is reported as descriptive only,
  because a bar the reference model itself cannot meet is an unfair test (project lesson, read1451 2026-12-06).
Both controls are judged only when the main verdict is PASS (otherwise there is no ink advantage to lose)."""
import numpy as np

REV_FACTOR, SL_FACTOR, SL_FLOOR = 0.5, 0.5, 0.01
REV_FAIR = None          # set from the calibration run (see PREREG.md); None = not calibrated yet -> descriptive only
CONTROL_BARS = dict(shifted_label=f'shifted ink>sham count < E2 bar AND shifted gap <= max({SL_FLOOR}, {SL_FACTOR} x true gap)',
                    reversed_stack=f'reversed gap <= {REV_FACTOR} x forward gap (applied only if the calibration case met it)')


def judge_controls(summary, ctl):
    passed = summary['E1'] and summary['E2']; g = summary['gap']; out = {}
    if 'shifted_label' in ctl:
        c = dict(ctl['shifted_label']); ok = c['ink_gt_sham'] < summary['E2_bar'] and c['gap'] <= max(SL_FLOOR, SL_FACTOR * g)
        c['result'] = ('OK' if ok else 'FAIL') if passed else 'not judged (main verdict not PASS)'
        c['summary'] = f"labels moved off the strokes: ink > sham {c['ink_gt_sham']}/{c['n']}, gap {c['gap']:+.3f} (true gap {g:+.3f})"
        out['shifted_label'] = c
    if 'reversed_stack' in ctl:
        c = dict(ctl['reversed_stack']); ok = c['gap'] <= REV_FACTOR * g
        if not passed: c['result'] = 'not judged (main verdict not PASS)'
        elif REV_FAIR is not True: c['result'] = f"descriptive only (calibration: {'bar not met by the reference model' if REV_FAIR is False else 'not calibrated'}); would be {'OK' if ok else 'FAIL'}"
        else: c['result'] = 'OK' if ok else 'FAIL'
        c['summary'] = f"layer order flipped: ink > sham {c['ink_gt_sham']}/{c['n']}, gap {c['gap']:+.3f} vs forward {g:+.3f}"
        out['reversed_stack'] = c
    return out

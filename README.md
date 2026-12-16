# Alias Counterexample Lab

A bounded, offline experiment for uniform sampling of integer-frequency, zero-phase cosines. Compare picking clocks for largest least common multiple (LCM) with picking clocks for the longest consecutively identifiable frequency prefix.

**Try it:** extract the source package and open [lab/index.html](lab/index.html). It works locally without Python or internet. Change the total sample-rate ceiling and select a strategy to inspect the exact first pair of frequencies with identical folded residues. Download the plan or its comparison results from the page. [中文快速开始](QUICKSTART.zh-CN.md) · [Release notes](RELEASE_NOTES.md).

## What the experiment establishes

With two different rates from 2 to 7 samples/s and a combined rate ceiling of 12, maximizing LCM picks 5 and 7; 1 and 6 Hz share signature (1,1), so only 0–5 Hz form a collision-free initial prefix. The exact prefix objective picks 4 and 7; its initial prefix is 0–8 Hz, yet both plans still have 18 unordered colliding pairs in 0–24 Hz. Their actual rates sum to 12 and 11; the **ceiling**, not actual rates, is shared. At ceiling 11 both selected plans cost exactly 11 samples/s. At ceiling 5 neither objective improves the prefix because only one plan is legal.

A hypothesis, its search space, fixed tie breaks and a common number of evaluated signature cells can be reproduced and audited. This is not superiority over exhaustive search: the prefix strategy is itself exhaustive over the sets visited; global claims require a complete finite search. The public holdout is disclosed and only checks a no-gain case; it is not independent blinding. Work units are not elapsed time, hardware cost or total computational cost.

## Run offline

Use Python 3.12 or 3.13 and the standard library. Run in the unpacked source directory. Replace paths with **new destinations outside the checkout**; keep real work and evidence out of files being prepared for upload.

```text
python -B -m eureka_sampling probe 24 5 7
python -B examples/build_lab.py ../EurekaDemo
python -B -m eureka_sampling verify ../EurekaDemo/development
python -B -m eureka_sampling replay ../EurekaDemo/development ../EurekaReplay
python -B -m unittest discover -s tests -v
```

The demo rebuilds from the shipped original synthetic plan, calling real lock, search, validation, probe and signature commands. For local installation as one Python archive, see the [Chinese quick start](QUICKSTART.zh-CN.md). No published registry package, real signal measurements, deployment or new theorem is claimed. The format does not recover arbitrary-phase, noisy or nonintegral signals. Distributed under the [MIT License](LICENSE).

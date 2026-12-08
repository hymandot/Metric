# Metric technical paper

## Abstract

Metric measures planar geometry in source-image coordinates. A two-point similarity supplies scale for approximately front-facing photographs. A four-point homography rectifies perspective using a rectangular reference of known size. The application stores the reference and annotation vertices in the oriented image and transforms them to millimeters for measurement.

Exact correspondences in one controlled synthetic case recover a 30 × 20 mm interior rectangle with relative errors under 8 × 10⁻¹⁴% across its lengths, perimeter, and area. In that same setup, uniformly jittering all reference coordinates within ±5 pixels yields a 95th-percentile absolute area error of 1.1441%. These figures describe numerical recovery and one simulated placement-error model. Camera validation requires physical targets and independent measurements.

## Coordinate model

The source raster uses oriented image coordinates with x increasing rightward and y increasing downward. The center of its top-left pixel is (0, 0). Session paths and fingerprints identify the source image before decoding. The decoder applies the recorded EXIF orientation, including reflections. The oriented raster dimensions define the coordinate system for all saved vertices.

A plane point is represented in homogeneous coordinates by p = (x, y, 1)ᵀ. A nonsingular 3 × 3 matrix H acts by p′ ∼ Hp. The scale of a homogeneous vector is arbitrary. Divide its first two components by the third to recover Euclidean coordinates. A zero denominator marks the projective horizon. Very small or wrongly signed denominators make the mapped coordinates unstable or place them across the reference’s projective branch, so Metric rejects those measurements.

A single homography describes an ideal pinhole projection between a fixed physical plane and its image. It preserves incidence and straight lines. Distances, angles, and areas are computed after mapping to the reference plane because they change under general projective transformations.

## Calibration

### Two-point scale

Let d be the source-image vector joining the two reference endpoints, and let L be the known length in millimeters. The transform subtracts the first endpoint, rotates d onto the positive x-axis, and applies the isotropic scale L / ‖d‖. A separate y-axis scale would require additional information. This model works when the plane’s image scale is approximately uniform across the measurement region, such as a flat target photographed straight on.

### Four-point homography

The four image points are ordered clockwise starting at the upper-left of the intended front-facing rectangle. They correspond to (0, 0), (W, 0), (W, H), and (0, H) in millimeters. The code checks consistent winding, strict convexity, minimum two-pixel edges, and near-collinearity. Several cyclic orderings can meet those geometric checks. Identifying which physical side is the width remains part of point placement.

For one correspondence (x, y) → (u, v), the direct linear transform contributes these rows to the system Ah = 0, where h contains the nine entries of H in row order.

```text
[x  y  1  0  0  0  −ux  −uy  −u]
[0  0  0  x  y  1  −vx  −vy  −v]
```

Both point sets are independently centered and scaled to mean radial distance √2 before building the eight-row system. A double-precision singular value decomposition extracts the right null-space vector. The implementation then undoes the two normalizations, chooses the projective sign valid in the reference region, computes the inverse, and checks reprojection in both directions. The normalized solve rejects a ratio below 10⁻⁷ between the smallest and largest non-null singular values. Reprojection error must be below the greater of 10⁻⁹ coordinate units or 10⁻⁸ times coordinate extent. Exact corner fit is a consistency check with four correspondences. Independent points are necessary to test physical accuracy.

A gradient check samples the four corners, four edge midpoints, and center. It uses the two singular values of the local 2 × 2 Jacobian to estimate directional stretching and uses their geometric mean to estimate local scale. If maximum anisotropy or the range ratio of local scales exceeds 6, Metric reports sensitivity to point placement. A ratio above 500 invalidates the solve. These thresholds are numerical and usability heuristics. The validity of the camera model and physical reference still depends on the photograph.

### Raster and viewport transforms

The oriented image, preview raster, rectified raster, and viewport have separate coordinate transforms. A scaled preview maps source pixel centers consistently with its resampled raster dimensions. The rectified raster is generated with OpenCV’s perspective warp, using the reference plane’s width-to-height ratio and cropping at the four calibrated corners. Resampling serves display and export.

Metric inverts the viewport and raster mappings to store an image-space point from a mouse action. It then applies the geometric calibration separately. Zoom, pan, display resizing, and rectification can change the pixels observed on screen without changing saved coordinates. The headless GUI regression round-trips the same points across both views, three window sizes, and camera changes with absolute agreement within 10⁻¹⁰ pixels and compares the resulting length. A separate raster regression renders an analytically transformed image and verifies four projected color targets in the corrected raster.

## Euclidean measurements and error propagation

After calibration, line length is the Euclidean norm of the endpoint difference. Polyline length sums successive norms. Polygon perimeter includes the closing edge. Polygon area uses the absolute shoelace sum divided by two. Vertices are translated and rescaled for the area and segment-intersection computations. The implementation rejects self-intersection, touching nonadjacent sides, and doubled-back segments. Angle is the interior angle between the two vertex-to-arm vectors and is computed with atan2 of the absolute scalar cross product and the dot product. This yields 0–180 degrees.

Millimeters are the canonical length unit. If a display unit is s millimeters, displayed lengths divide by s and areas divide by s². Angles remain in degrees. Four-point measurements that extend beyond the calibrated rectangle remain visible and are flagged as extrapolations. Coordinates along or beyond the invalid side of the horizon are rejected.

For a small source-point error Δp, the mapped planar error is approximately J(p)Δp at fixed H, where

```text
J(p) = [H₁:₂,₁:₂ − (u, v)ᵀ H₃,₁:₂] / (H₃ · p)
```

Errors in the corner correspondences change H itself, which can move all measured vertices in correlated ways. Errors in the supplied reference size also propagate. Under uniform scale, a fractional scale error ε multiplies length by 1 + ε and area by (1 + ε)², so relative area error is approximately 2ε for small ε. Two-point scale inherits uncertainty from the known physical length and from both clicked endpoints. A short apparent reference gives a fixed pixel error a larger relative effect.

## Reproducible experiments

Run the following from the repository root with the pinned development environment.

```sh
python -m pytest
python -m scripts.validate --trials 2000 --json build-results/synthetic-validation.json
python -m scripts.benchmark --runs 5 --json build-results/benchmark.json
```

### Exact 100 × 60 mm rectangle

The synthetic source maps a 100 × 60 mm rectangle to (299, 208), (1083, 135), (1191, 736), and (346, 847) pixels. An independent OpenCV transform projects the interior corners (35, 20), (65, 20), (65, 40), and (35, 40) mm. The tested solver obtains its own homography using the outer correspondences and measures the independently projected inner points. The automated test requires relative length and area errors below 0.1%.

| Quantity | Expected | Measured | Absolute relative error |
| --- | ---: | ---: | ---: |
| Width | 30 mm | 30.000000000000007 mm | 2.37 × 10⁻¹⁴% |
| Height | 20 mm | 20.000000000000007 mm | 3.55 × 10⁻¹⁴% |
| Perimeter | 100 mm | 100.00000000000004 mm | 4.26 × 10⁻¹⁴% |
| Area | 600 mm² | 600.0000000000005 mm² | 7.58 × 10⁻¹⁴% |
| Angle | 90° | 90° | 0% |

A separate experiment reprojects 300 ideal grid points into each of three controlled projective transformations. The worst round-trip planar errors were 5.86 × 10⁻¹⁴, 1.01 × 10⁻¹³, and 1.12 × 10⁻¹³ mm. The strongest case triggered the perspective warning. The regression suite also covers a large coordinate offset, malformed calibrations and sessions, image orientation, PNG and CSV export, and the headless application workflow. [Scientific validation data](results/synthetic-validation.json)

### Simulated reference placement errors

For each amplitude, 2,000 trial calibrations perturb the eight corner coordinate components independently with a uniform distribution from −a to +a pixels. The same seeded draws are scaled to each amplitude. Feature vertices and physical reference size are held exact. The table shows median and 95th-percentile absolute relative error. All 6,000 solves were accepted.

| Amplitude | Width median / p95 | Height median / p95 | Perimeter median / p95 | Area median / p95 | Angle median / p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| ±1 px | 0.0541% / 0.1462% | 0.0692% / 0.1872% | 0.0388% / 0.1108% | 0.0805% / 0.2294% | 0.0653% / 0.1789% |
| ±2 px | 0.1081% / 0.2930% | 0.1385% / 0.3739% | 0.0776% / 0.2218% | 0.1610% / 0.4579% | 0.1308% / 0.3576% |
| ±5 px | 0.2704% / 0.7313% | 0.3451% / 0.9313% | 0.1939% / 0.5516% | 0.4031% / 1.1441% | 0.3279% / 0.8923% |

The largest observed area error at ±5 pixels was 1.9606%. The jitter study is conditional on this reference footprint, camera transform, and feature placement. Feature clicks, lens effects, uncertainty in the physical dimensions, and smaller references remain outside this experiment. [Full distributions and seed](results/synthetic-validation.json)

### Processing time and memory

The measurements below are from five fresh Python processes per workload on a hosted Linux system. The host used Linux x86-64, Python 3.12.14, Qt’s offscreen plugin, and an AMD EPYC 9V74 CPU with a two-CPU cgroup quota and an 8 GiB cgroup memory limit. OpenCV and BLAS were configured for one worker thread. Timing uses a monotonic wall clock. Startup starts at worker entry before GUI and numerical imports and ends after the first sample window render. The separate parent timer includes subprocess creation, interpreter startup, and shutdown. Memory is the Linux process high-water resident set (VmHWM) after exec. The 32 MP fixture is an 8,000 × 4,000 uncompressed RGB TIFF. The raw report includes every run.

| Workload | Median time | Median peak RSS |
| --- | ---: | ---: |
| Sample window to first frame | 0.266 s | 131.6 MiB |
| Sample subprocess start to exit | 0.335 s | 131.6 MiB |
| Sample import and calibration | 0.017 s | 144.0 MiB across the sample workload |
| Sample rectification and repaint | 0.014 s | Same sample run |
| Sample annotated PNG export | 0.288 s | Same sample run |
| 32 MP TIFF import | 0.523 s | 370.7 MiB across the large-image workload |
| 32 MP perspective preview and repaint | 0.032 s | Same large-image run |
| 32 MP rectified PNG export | 1.053 s | Same large-image run |

The highest observed large-image process peak was 370.8 MiB. The import, preview, export, and annotation limits bound raster and session allocations. Codec behavior and operating-system background load affect total RAM use. Cloud data supports the lightweight design goal. Performance on 4 GB Windows hardware awaits direct measurement. The repository includes native Windows CI for the test suite, benchmark, and portable package. That job has not run in this Cloud environment. [Cloud benchmark data](results/cloud-benchmark.json)

## Real-world limitations

Metric supports measurements on a single physical plane. Thickness, curved features, tilted objects, and a reference laid on another surface violate the model. Radial and tangential lens distortion, rolling shutter, severe blur, and image processing can shift observed features even if the calibration matches all four clicked corners. Depth estimation and camera optics calibration are outside the scope of the planar model. Strong perspective, cropping, and extrapolation can increase both calibration and placement error.

For physical validation, use a measured planar target that covers the region of interest and independent features that were not used for calibration. Repeat photographs and point placement across relevant distances, viewpoints, and cameras. Compare to instrument measurements, report uncertainty for the entire procedure, and retain the source and reference dimensions. The precision shown in the interface and CSV represents the calculation and display format. Estimate physical uncertainty through independent testing.

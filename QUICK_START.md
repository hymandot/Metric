# Metric quick start

Launch **Metric.exe** from the extracted portable Windows folder, or run `python -m metric` from the source directory in the configured environment. The bundled bench opens calibrated. Choose **Sample Project** at any time to restore that example.

## Import and calibrate

1. Use **Open Image** or drop a PNG, JPEG, BMP, or TIFF anywhere on the window.
2. Click **Calibrate**. For an oblique photo, use **Four-point planar**. Mark the reference corners in this order, beginning where the physical width and height meet in the upper-left of the intended front-facing view.

   | Click | Corner |
   | --- | --- |
   | 1 | Upper-left |
   | 2 | Upper-right |
   | 3 | Lower-right |
   | 4 | Lower-left |

3. Set the **Display unit**, enter the physical reference width and height, and click **Apply Calibration**. Use **Rectified** to check the shape. Rectified view covers the reference crop.
4. For an approximately front-facing photo, choose **Two-point scale**, click the endpoints of a known length, enter that length, and apply.

Pick a reference around your feature when practical. Keep both on the same flat surface. To correct a draft point, press Backspace, right-click, or use **Reset**. The previously applied calibration stays active until you apply the new one.

## Capture and edit measurements

| Tool | How to place it |
| --- | --- |
| Line | Click its two endpoints. |
| Polyline | Click successive points and press Enter or double-click to finish. |
| Angle | Click the first arm, the vertex, then the second arm. |
| Polygon | Click around the boundary and press Enter or double-click. Metric closes the polygon and reports its area and perimeter. |

Switch to **Select** and drag a vertex to refine its position. Click a result to select the corresponding annotation. Use the Inspector’s edit button to rename it or enter precise source pixel coordinates. Use its trash button or Delete to remove it. Measurements extending beyond the calibrated rectangle in four-point mode are flagged.

## Save and share

Use **Save Session** to keep an editable record. Copy the original image with the session file when moving them. Use **Export** for a CSV table or a PNG annotated in the current view. An original-view PNG can show measurements extending beyond the reference border. A rectified PNG crops to the reference.

## Shortcuts

| Shortcut | Action |
| --- | --- |
| Ctrl+O / Ctrl+Shift+O | Open image / open session |
| Ctrl+S / Ctrl+Shift+S | Save / save a copy |
| Ctrl+Z / Ctrl+Shift+Z or Ctrl+Y | Undo / redo |
| V / H / C | Select / pan / calibrate with the canvas focused |
| L / P / A / G | Line / polyline / angle / polygon with the canvas focused |
| Scroll / F | Zoom at the pointer / fit with the canvas focused |
| Space+drag / middle-button drag | Pan |
| Enter / Escape / Backspace | Finish / cancel / remove last draft point with the canvas focused |
| Delete | Delete the selected annotation |
| F1 | Help and shortcuts |
